from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Categoria, Colecao, Produto


class EstaticoSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.8

    def items(self):
        return ["catalogo:home", "catalogo:lista"]

    def location(self, item):
        return reverse(item)


class ProdutoSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.9

    def items(self):
        return Produto.objects.ativos()


class CategoriaSitemap(Sitemap):
    priority = 0.6

    def items(self):
        return Categoria.objects.all()


class ColecaoSitemap(Sitemap):
    priority = 0.6

    def items(self):
        return Colecao.objects.filter(ativa=True)
