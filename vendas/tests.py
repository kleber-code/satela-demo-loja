import threading
from decimal import Decimal

from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from catalogo.models import Variacao
from core.models import EmailSimulado
from core.testutils import CARTAO_OK, DADOS_CLIENTE, ENDERECO, criar_produto

from . import frete, pagamentos, servicos
from .models import Cupom, Pedido


class CarrinhoTests(TestCase):
    def setUp(self):
        cache.clear()
        self.p, self.vs = criar_produto(estoque=3)
        self.v = self.vs[0]

    def add(self, qtd=1):
        return self.client.post(reverse("vendas:adicionar"), {"variacao": self.v.id, "quantidade": qtd})

    def test_adicionar_e_total(self):
        self.add(2)
        r = self.client.get(reverse("vendas:carrinho"))
        self.assertContains(r, "R$ 200,00")
        self.assertEqual(self.client.session["carrinho"], {str(self.v.id): 2})

    def test_limita_ao_estoque(self):
        self.add(10)
        self.assertEqual(self.client.session["carrinho"][str(self.v.id)], 3)

    def test_atualizar_e_remover(self):
        self.add(2)
        self.client.post(reverse("vendas:atualizar"), {f"q_{self.v.id}": 1})
        self.assertEqual(self.client.session["carrinho"][str(self.v.id)], 1)
        self.client.post(reverse("vendas:remover"), {"variacao": self.v.id})
        self.assertEqual(self.client.session["carrinho"], {})

    def test_variacao_invalida(self):
        r = self.client.post(reverse("vendas:adicionar"), {"variacao": "x"})
        self.assertEqual(r.status_code, 302)
        self.assertNotIn("carrinho", self.client.session)

    def test_preco_promocional_no_carrinho(self):
        p, vs = criar_produto("Promo", "100.00", promo="80.00")
        self.client.post(reverse("vendas:adicionar"), {"variacao": vs[0].id, "quantidade": 1})
        self.assertContains(self.client.get(reverse("vendas:carrinho")), "R$ 80,00")


class CupomTests(TestCase):
    def setUp(self):
        cache.clear()
        self.p, self.vs = criar_produto(preco="200.00", estoque=9)
        self.client.post(reverse("vendas:adicionar"), {"variacao": self.vs[0].id, "quantidade": 1})

    def aplicar(self, codigo):
        return self.client.post(reverse("vendas:cupom"), {"codigo": codigo}, follow=True)

    def test_percentual(self):
        Cupom.objects.create(codigo="TESTE10", tipo="percentual", valor=Decimal("10"))
        r = self.aplicar("teste10")
        self.assertContains(r, "− R$ 20,00")

    def test_fixo_com_minimo(self):
        Cupom.objects.create(codigo="FIXO50", tipo="fixo", valor=Decimal("50"), minimo=Decimal("300"))
        self.assertContains(self.aplicar("FIXO50"), "Pedido mínimo")
        self.assertEqual(self.client.session.get("cupom"), None)

    def test_expirado_inativo_e_esgotado(self):
        Cupom.objects.create(codigo="VELHO", valor=10, fim=timezone.now() - timezone.timedelta(days=1))
        Cupom.objects.create(codigo="OFF", valor=10, ativo=False)
        Cupom.objects.create(codigo="UNICO", valor=10, limite_usos=1, usos=1)
        self.assertContains(self.aplicar("VELHO"), "expirou")
        self.assertContains(self.aplicar("OFF"), "não está ativo")
        self.assertContains(self.aplicar("UNICO"), "limite de usos")
        self.assertContains(self.aplicar("NAOEXISTE"), "não encontrado")

    def test_frete_gratis_cupom(self):
        Cupom.objects.create(codigo="FG", tipo="frete")
        self.aplicar("FG")
        self.client.post(reverse("vendas:frete_carrinho"), {"cep": "69000-000"})
        self.assertContains(self.client.get(reverse("vendas:carrinho")), "Grátis")

    def test_rate_limit_cupom(self):
        for _ in range(10):
            self.aplicar("X")
        self.assertContains(self.aplicar("X"), "Muitas tentativas")

    def test_uso_incrementa_no_pedido(self):
        c = Cupom.objects.create(codigo="USO", valor=10, limite_usos=5)
        servicos.criar_pedido(itens=[(self.vs[0].id, 1)], cliente=DADOS_CLIENTE, endereco=ENDERECO, frete_codigo="economico",
                              cupom_codigo="USO", metodo="cartao", cartao=CARTAO_OK)
        c.refresh_from_db()
        self.assertEqual(c.usos, 1)


class FreteTests(TestCase):
    def test_cep_invalido(self):
        for c in ("123", "00000000", "abc"):
            with self.assertRaises(ValueError):
                frete.calcular(c, Decimal("100"), 1)

    def test_regioes_diferentes(self):
        sp = frete.calcular("01310-100", Decimal("100"), 1)[0]
        norte = frete.calcular("69000000", Decimal("100"), 1)[0]
        self.assertLess(sp.valor, norte.valor)
        self.assertLess(sp.prazo, norte.prazo)

    def test_gratis_acima_do_limite(self):
        self.assertEqual(frete.calcular("01310100", Decimal("299.00"), 1)[0].valor, Decimal("0.00"))
        self.assertGreater(frete.calcular("01310100", Decimal("298.99"), 1)[0].valor, 0)

    def test_expresso_mais_caro_e_mais_rapido(self):
        eco, exp = frete.calcular("30140000", Decimal("100"), 3)
        self.assertGreater(exp.valor, eco.valor)
        self.assertLess(exp.prazo, eco.prazo)

    def test_endpoint_json(self):
        r = self.client.get(reverse("vendas:frete_json"), {"cep": "01310100", "subtotal": "50"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["simulado"])
        self.assertEqual(len(r.json()["opcoes"]), 2)
        self.assertEqual(self.client.get(reverse("vendas:frete_json"), {"cep": "1"}).status_code, 400)


class PagamentoTests(TestCase):
    def test_cartoes_de_teste(self):
        ok = pagamentos.processar_cartao("4242424242424242", "12/30", "123", "A")
        self.assertTrue(ok.aprovado)
        for n in ("4000000000000002", "4000000000009995", "4000000000000069", "1111111111111111"):
            self.assertFalse(pagamentos.processar_cartao(n, "12/30", "123", "A").aprovado)

    def test_validacoes(self):
        self.assertFalse(pagamentos.processar_cartao("4242424242424242", "13/30", "123", "A").aprovado)
        self.assertFalse(pagamentos.processar_cartao("4242424242424242", "12/30", "1", "A").aprovado)
        self.assertFalse(pagamentos.processar_cartao("4242424242424242", "12/30", "123", "").aprovado)

    def test_pix_e_boleto_deterministicos(self):
        self.assertEqual(pagamentos.codigo_pix("TC-1"), pagamentos.codigo_pix("TC-1"))
        self.assertIn("<svg", pagamentos.qr_exemplo_svg("TC-1"))
        self.assertTrue(pagamentos.linha_boleto("TC-1"))


@override_settings(EMAIL_BACKEND="core.email_backend.DemoEmailBackend")
class CheckoutFluxoTests(TestCase):
    """Percorre o checkout real pelas views."""

    def setUp(self):
        cache.clear()
        self.p, self.vs = criar_produto(preco="150.00", estoque=4)
        self.v = self.vs[0]
        self.client.post(reverse("vendas:adicionar"), {"variacao": self.v.id, "quantidade": 2})

    def etapas(self, metodo="cartao", numero="4242424242424242"):
        c = self.client
        c.post(reverse("vendas:checkout"), DADOS_CLIENTE)
        c.post(reverse("vendas:checkout_entrega"), {**{k: v for k, v in ENDERECO.items()}, "frete": "economico"})
        return c.post(reverse("vendas:checkout_pagamento"), {
            "metodo": metodo, "cartao_numero": numero, "cartao_nome": "TESTE", "cartao_validade": "12/30", "cartao_cvv": "123"})

    def test_aprovado(self):
        r = self.etapas()
        p = Pedido.objects.get()
        self.assertRedirects(r, reverse("vendas:pedido", args=[p.numero]))
        self.assertEqual(p.status, Pedido.PAGO)
        self.assertEqual(p.subtotal, Decimal("300.00"))
        self.assertEqual(p.frete_valor, Decimal("0.00"))  # acima de R$ 299
        self.v.refresh_from_db()
        self.assertEqual(self.v.estoque, 2)
        self.assertEqual(self.client.session.get("carrinho"), None)
        self.assertEqual(self.client.get(reverse("vendas:pedido", args=[p.numero])).status_code, 200)
        self.assertTrue(EmailSimulado.objects.filter(para="cliente@exemplo.test").exists())

    def test_recusado_nao_cria_pedido_nem_baixa_estoque(self):
        r = self.etapas(numero="4000000000000002")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Pagamento recusado")
        self.assertEqual(Pedido.objects.count(), 0)
        self.v.refresh_from_db()
        self.assertEqual(self.v.estoque, 4)
        self.assertEqual(self.client.session["carrinho"], {str(self.v.id): 2})

    def test_pix_fica_aguardando_e_simula(self):
        self.etapas(metodo="pix", numero="")
        p = Pedido.objects.get()
        self.assertEqual(p.status, Pedido.AGUARDANDO)
        self.assertTrue(p.pix_codigo)
        self.assertEqual(self.client.get(reverse("vendas:qr_pix", args=[p.numero])).status_code, 200)
        self.client.post(reverse("vendas:simular_pagamento", args=[p.numero]))
        p.refresh_from_db()
        self.assertEqual(p.status, Pedido.PAGO)

    def test_boleto(self):
        self.etapas(metodo="boleto", numero="")
        p = Pedido.objects.get()
        self.assertTrue(p.boleto_linha)
        self.assertEqual(p.status, Pedido.AGUARDANDO)

    def test_etapas_exigem_ordem(self):
        c = Client()
        self.assertRedirects(c.get(reverse("vendas:checkout")), reverse("vendas:carrinho"))
        self.assertRedirects(self.client.get(reverse("vendas:checkout_pagamento")), reverse("vendas:checkout"))

    def test_pedido_de_outra_sessao_da_404(self):
        self.etapas()
        p = Pedido.objects.get()
        self.assertEqual(Client().get(reverse("vendas:pedido", args=[p.numero])).status_code, 404)

    def test_cliente_cancela_pedido_aguardando(self):
        self.etapas(metodo="pix", numero="")
        p = Pedido.objects.get()
        self.client.post(reverse("vendas:cancelar", args=[p.numero]))
        p.refresh_from_db()
        self.v.refresh_from_db()
        self.assertEqual(p.status, Pedido.CANCELADO)
        self.assertEqual(self.v.estoque, 4)

    def test_rastreio_exige_email(self):
        self.etapas()
        p = Pedido.objects.get()
        r = Client().post(reverse("vendas:rastreio"), {"numero": p.numero, "email": "outro@exemplo.test"})
        self.assertContains(r, "Não encontramos")
        r = Client().post(reverse("vendas:rastreio"), {"numero": p.numero, "email": "CLIENTE@exemplo.test"})
        self.assertContains(r, p.numero)


class EstoqueTests(TestCase):
    def setUp(self):
        cache.clear()
        self.p, self.vs = criar_produto(estoque=3)
        self.v = self.vs[0]

    def pedido(self, qtd, **kw):
        return servicos.criar_pedido(itens=[(self.v.id, qtd)], cliente=DADOS_CLIENTE, endereco=ENDERECO,
                                     frete_codigo="economico", metodo="cartao", cartao=CARTAO_OK, **kw)

    def test_nao_vende_mais_que_o_estoque(self):
        self.pedido(3)
        with self.assertRaises(servicos.EstoqueInsuficiente):
            self.pedido(1)
        self.v.refresh_from_db()
        self.assertEqual(self.v.estoque, 0)

    def test_pedido_maior_que_estoque_falha_sem_efeito(self):
        with self.assertRaises(servicos.EstoqueInsuficiente):
            self.pedido(4)
        self.assertEqual(Pedido.objects.count(), 0)
        self.v.refresh_from_db()
        self.assertEqual(self.v.estoque, 3)

    def test_reserva_atomica_com_varios_itens(self):
        _, outras = criar_produto("Outro", estoque=1)
        with self.assertRaises(servicos.EstoqueInsuficiente):
            servicos.criar_pedido(itens=[(self.v.id, 2), (outras[0].id, 5)], cliente=DADOS_CLIENTE, endereco=ENDERECO,
                                  frete_codigo="economico", metodo="cartao", cartao=CARTAO_OK)
        self.v.refresh_from_db()
        self.assertEqual(self.v.estoque, 3)  # nada ficou reservado pela metade

    def test_variacao_inativa_nao_vende(self):
        Variacao.objects.filter(pk=self.v.pk).update(ativa=False)
        with self.assertRaises(servicos.EstoqueInsuficiente):
            self.pedido(1)

    def test_carrinho_sinaliza_item_que_acabou(self):
        self.client.post(reverse("vendas:adicionar"), {"variacao": self.v.id, "quantidade": 2})
        Variacao.objects.filter(pk=self.v.pk).update(estoque=1)
        r = self.client.get(reverse("vendas:carrinho"))
        self.assertContains(r, "Só há 1 em estoque")
        r = self.client.get(reverse("vendas:checkout"))
        self.assertRedirects(r, reverse("vendas:carrinho"))

    def test_checkout_final_com_estoque_acabando_volta_ao_carrinho(self):
        c = self.client
        c.post(reverse("vendas:adicionar"), {"variacao": self.v.id, "quantidade": 2})
        c.post(reverse("vendas:checkout"), DADOS_CLIENTE)
        c.post(reverse("vendas:checkout_entrega"), {**ENDERECO, "frete": "economico"})
        Variacao.objects.filter(pk=self.v.pk).update(estoque=1)  # outro cliente comprou antes
        r = c.post(reverse("vendas:checkout_pagamento"), {"metodo": "pix"})
        self.assertRedirects(r, reverse("vendas:carrinho"))
        self.assertEqual(Pedido.objects.count(), 0)


class ConcorrenciaTests(TransactionTestCase):
    """Em PostgreSQL usa select_for_update de verdade; em SQLite só roda a versão sequencial."""

    def setUp(self):
        self.p, self.vs = criar_produto(estoque=3)
        self.v = self.vs[0]

    @skipUnlessDBFeature("has_select_for_update")
    def test_threads_nao_vendem_alem_do_estoque(self):
        resultados = []

        def comprar():
            try:
                servicos.criar_pedido(itens=[(self.v.id, 1)], cliente=DADOS_CLIENTE, endereco=ENDERECO,
                                      frete_codigo="economico", metodo="cartao", cartao=CARTAO_OK)
                resultados.append("ok")
            except servicos.EstoqueInsuficiente:
                resultados.append("falta")
            finally:
                connection.close()

        ts = [threading.Thread(target=comprar) for _ in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.v.refresh_from_db()
        self.assertEqual(resultados.count("ok"), 3)
        self.assertEqual(self.v.estoque, 0)
        self.assertEqual(Pedido.objects.count(), 3)

    def test_sequencial_esgota_e_recusa(self):
        for _ in range(3):
            servicos.criar_pedido(itens=[(self.v.id, 1)], cliente=DADOS_CLIENTE, endereco=ENDERECO,
                                  frete_codigo="economico", metodo="cartao", cartao=CARTAO_OK)
        with self.assertRaises(servicos.EstoqueInsuficiente):
            servicos.criar_pedido(itens=[(self.v.id, 1)], cliente=DADOS_CLIENTE, endereco=ENDERECO,
                                  frete_codigo="economico", metodo="cartao", cartao=CARTAO_OK)
        self.v.refresh_from_db()
        self.assertEqual(self.v.estoque, 0)

    def test_usa_select_for_update_na_reserva(self):
        from django.db import transaction
        from django.test.utils import CaptureQueriesContext
        with transaction.atomic(), CaptureQueriesContext(connection) as q:
            servicos.reservar_estoque([(self.v.id, 1)])
        if connection.features.has_select_for_update:
            self.assertTrue(any("FOR UPDATE" in x["sql"] for x in q.captured_queries))


@override_settings(EMAIL_BACKEND="core.email_backend.DemoEmailBackend")
class CancelamentoTests(TestCase):
    def setUp(self):
        cache.clear()
        self.p, self.vs = criar_produto(estoque=5)
        self.v = self.vs[0]
        self.c = Cupom.objects.create(codigo="C10", valor=10, limite_usos=3)

    def novo(self, metodo="cartao"):
        return servicos.criar_pedido(itens=[(self.v.id, 2)], cliente=DADOS_CLIENTE, endereco=ENDERECO, frete_codigo="economico",
                                     cupom_codigo="C10", metodo=metodo, cartao=CARTAO_OK)

    def test_cancelar_devolve_estoque_e_cupom_uma_vez(self):
        p = self.novo()
        self.v.refresh_from_db(); self.c.refresh_from_db()
        self.assertEqual((self.v.estoque, self.c.usos), (3, 1))
        servicos.cancelar_pedido(p, "teste")
        self.v.refresh_from_db(); self.c.refresh_from_db(); p.refresh_from_db()
        self.assertEqual((self.v.estoque, self.c.usos), (5, 0))
        self.assertEqual(p.status, Pedido.CANCELADO)
        self.assertTrue(p.estoque_devolvido)
        with self.assertRaises(ValidationError):
            servicos.cancelar_pedido(p)
        self.v.refresh_from_db()
        self.assertEqual(self.v.estoque, 5)  # não devolve duas vezes

    def test_nao_cancela_enviado(self):
        p = self.novo()
        servicos.mudar_status(p, Pedido.SEPARANDO)
        servicos.mudar_status(p, Pedido.ENVIADO)
        with self.assertRaises(ValidationError):
            servicos.cancelar_pedido(p)

    def test_status_so_avanca(self):
        p = self.novo()
        servicos.mudar_status(p, Pedido.ENVIADO)
        with self.assertRaises(ValidationError):
            servicos.mudar_status(p, Pedido.PAGO)

    def test_timeline_do_cancelado(self):
        p = self.novo()
        servicos.cancelar_pedido(p)
        p.refresh_from_db()
        estados = [e["estado"] for e in p.linha_do_tempo()]
        self.assertEqual(estados[-1], "cancelado")

    def test_emails_de_status(self):
        p = self.novo()
        servicos.mudar_status(p, Pedido.ENVIADO)
        assuntos = list(EmailSimulado.objects.values_list("assunto", flat=True))
        self.assertTrue(any("Enviado" in a for a in assuntos))
