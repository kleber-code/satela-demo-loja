from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from catalogo.models import Avaliacao
from core.testutils import criar_produto


class VitrineTests(TestCase):
    def setUp(self):
        cache.clear()
        self.a, self.va = criar_produto("Alfa Barato", "50.00", estoque=3)
        self.b, self.vb = criar_produto("Beta Caro", "300.00", estoque=0)
        self.c, self.vc = criar_produto("Gama Promo", "200.00", promo="120.00", estoque=2)

    def nomes(self, **q):
        r = self.client.get(reverse("catalogo:lista"), q)
        return [p.nome for p in r.context["page"]]

    def test_busca_filtros_e_ordem(self):
        self.assertEqual(len(self.nomes()), 3)
        self.assertEqual(self.nomes(q="beta"), ["Beta Caro"])
        self.assertEqual(self.nomes(disp="1", ordem="menor"), ["Alfa Barato", "Gama Promo"])
        self.assertEqual(self.nomes(preco_min="100", preco_max="250"), ["Gama Promo"])  # usa o preço promocional
        self.assertEqual(self.nomes(ordem="maior")[0], "Beta Caro")
        self.assertEqual(self.nomes(promo="1"), ["Gama Promo"])

    def test_entrada_invalida_nao_quebra(self):
        r = self.client.get(reverse("catalogo:lista"), {"preco_min": "abc", "ordem": "xx", "pagina": "999"})
        self.assertEqual(r.status_code, 200)

    def test_pagina_de_produto_e_schema(self):
        Avaliacao.objects.create(produto=self.a, nome="X", nota=4, titulo="Bom", texto="ok", status="aprovada")
        Avaliacao.objects.create(produto=self.a, nome="Y", nota=1, titulo="Pendente", texto="nao", status="pendente")
        r = self.client.get(self.a.get_absolute_url())
        self.assertContains(r, 'application/ld+json')
        self.assertContains(r, '"@type": "Product"')
        self.assertContains(r, '"priceCurrency": "BRL"')
        self.assertContains(r, "Bom")
        self.assertNotContains(r, "Pendente")
        self.assertContains(r, "<title>Alfa Barato")
        self.assertEqual(self.client.get(self.b.get_absolute_url()).status_code, 200)
        self.assertContains(self.client.get(self.b.get_absolute_url()), "esgotado")

    def test_avaliacao_vai_para_moderacao(self):
        r = self.client.post(reverse("catalogo:avaliar", args=[self.a.slug]), {"nome": "Z", "nota": 5, "titulo": "T", "texto": "Texto"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Avaliacao.objects.get().status, "pendente")

    def test_imagem_svg(self):
        r = self.client.get(reverse("catalogo:imagem", args=[self.a.slug]), {"i": 2, "c": "b5573a"})
        self.assertEqual(r["Content-Type"], "image/svg+xml")
        self.assertIn(b"<svg", r.content)
        self.assertEqual(self.client.get(reverse("catalogo:imagem", args=["nao-existe"])).status_code, 404)

    def test_preco_e_formatacao_brl(self):
        from core.templatetags.loja_tags import formatar_brl
        self.assertEqual(formatar_brl(Decimal("1234.5")), "R$ 1.234,50")
        self.assertEqual(self.c.desconto_pct, 40)
        self.assertEqual(self.c.preco_final, Decimal("120.00"))
