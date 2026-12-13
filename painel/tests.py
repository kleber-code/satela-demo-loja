from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from catalogo.models import Avaliacao
from core.testutils import CARTAO_OK, DADOS_CLIENTE, ENDERECO, criar_produto
from vendas import servicos
from vendas.models import Cupom, Pedido

User = get_user_model()

URLS = ["painel:dashboard", "painel:relatorios", "painel:produtos", "painel:produto_novo", "painel:estoque",
        "painel:pedidos", "painel:cupons", "painel:cupom_novo", "painel:avaliacoes"]


class PermissoesPainelTests(TestCase):
    def setUp(self):
        self.cliente = User.objects.create_user("c@exemplo.test", "c@exemplo.test", "senha-forte-123")
        self.staff = User.objects.create_user("s@exemplo.test", "s@exemplo.test", "senha-forte-123", is_staff=True)
        self.p, self.vs = criar_produto(estoque=5)
        self.pedido = servicos.criar_pedido(itens=[(self.vs[0].id, 1)], cliente=DADOS_CLIENTE, endereco=ENDERECO,
                                            frete_codigo="economico", metodo="cartao", cartao=CARTAO_OK)

    def test_visitante_entra_direto(self):
        self.assertEqual(self.client.get("/", follow=True).redirect_chain, [])
        r = self.client.get("/painel/pedidos/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["user"].username, "gerente.demo")
        self.assertFalse(r.context["user"].is_superuser)

    def test_visitante_abre_a_conta_como_cliente_demo_e_depois_o_painel(self):
        r = self.client.get("/conta/pedidos/")
        self.assertEqual(r.context["user"].username, "cliente.demo@exemplo.test")
        self.assertEqual(self.client.get("/painel/").status_code, 200)

    @override_settings(DEMO_MODE=False)
    def test_anonimo_vai_para_login(self):
        for n in URLS:
            r = self.client.get(reverse(n))
            self.assertEqual(r.status_code, 302, n)
            self.assertIn(reverse("contas:entrar"), r["Location"])

    def test_cliente_comum_recebe_403(self):
        self.client.force_login(self.cliente)
        for n in URLS:
            self.assertEqual(self.client.get(reverse(n)).status_code, 403, n)

    def test_acoes_post_bloqueadas_para_cliente(self):
        self.client.force_login(self.cliente)
        r = self.client.post(reverse("painel:pedido_acao", args=[self.pedido.numero]), {"acao": "cancelar"})
        self.assertEqual(r.status_code, 403)
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.status, Pedido.PAGO)
        self.assertEqual(self.client.post(reverse("painel:estoque_salvar", args=[self.vs[0].id]), {"estoque": 999}).status_code, 403)
        self.vs[0].refresh_from_db()
        self.assertEqual(self.vs[0].estoque, 4)

    def test_equipe_acessa_tudo(self):
        self.client.force_login(self.staff)
        for n in URLS:
            self.assertEqual(self.client.get(reverse(n)).status_code, 200, n)
        self.assertEqual(self.client.get(reverse("painel:pedido", args=[self.pedido.numero])).status_code, 200)
        self.assertEqual(self.client.get(reverse("painel:produto_editar", args=[self.p.pk])).status_code, 200)

    def test_equipe_cancela_e_devolve_estoque(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("painel:pedido_acao", args=[self.pedido.numero]), {"acao": "cancelar", "motivo": "teste"})
        self.pedido.refresh_from_db()
        self.vs[0].refresh_from_db()
        self.assertEqual(self.pedido.status, Pedido.CANCELADO)
        self.assertEqual(self.vs[0].estoque, 5)

    def test_equipe_muda_status(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("painel:pedido_acao", args=[self.pedido.numero]), {"acao": "status", "status": "enviado"})
        self.pedido.refresh_from_db()
        self.assertEqual(self.pedido.status, Pedido.ENVIADO)

    def test_equipe_edita_estoque_e_modera_avaliacao(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("painel:estoque_salvar", args=[self.vs[0].id]), {"estoque": 12})
        self.vs[0].refresh_from_db()
        self.assertEqual(self.vs[0].estoque, 12)
        a = Avaliacao.objects.create(produto=self.p, nome="X", nota=5, titulo="t", texto="txt")
        self.client.post(reverse("painel:avaliacao_acao", args=[a.pk]), {"acao": "aprovar"})
        a.refresh_from_db()
        self.assertEqual(a.status, "aprovada")

    def test_equipe_cria_cupom(self):
        self.client.force_login(self.staff)
        r = self.client.post(reverse("painel:cupom_novo"), {"codigo": "novo15", "tipo": "percentual", "valor": "15", "minimo": "0", "ativo": "on"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Cupom.objects.get(codigo="NOVO15").valor, Decimal("15"))

    def test_cliente_nao_acessa_pedido_alheio_na_conta(self):
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse("vendas:pedido", args=[self.pedido.numero])).status_code, 404)

    def test_relatorios_calculam_ticket_medio(self):
        from painel.views import metricas
        m = metricas(7)
        self.assertEqual(m["n"], 1)
        self.assertEqual(m["ticket"], self.pedido.total)
        servicos.cancelar_pedido(self.pedido)
        self.assertEqual(metricas(7)["n"], 0)

    def test_produto_novo_com_variacoes(self):
        self.client.force_login(self.staff)
        r = self.client.post(reverse("painel:produto_novo"), {
            "nome": "Boné Teste", "categoria": self.p.categoria_id, "preco": "59.90", "forma": "bone", "cor_base": "#1b7a55", "ativo": "on",
            "variacoes-TOTAL_FORMS": "1", "variacoes-INITIAL_FORMS": "0", "variacoes-MIN_NUM_FORMS": "0", "variacoes-MAX_NUM_FORMS": "1000",
            "variacoes-0-sku": "BONE-1", "variacoes-0-cor": "Preto", "variacoes-0-cor_hex": "#000000", "variacoes-0-tamanho": "",
            "variacoes-0-estoque": "7", "variacoes-0-ativa": "on"})
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)
        from catalogo.models import Variacao
        self.assertEqual(Variacao.objects.get(sku="BONE-1").estoque, 7)
