from django.conf import settings
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.static import serve

from catalogo.sitemaps import CategoriaSitemap, ColecaoSitemap, EstaticoSitemap, ProdutoSitemap
from core import views as core

SITEMAPS = {"estatico": EstaticoSitemap, "produtos": ProdutoSitemap, "categorias": CategoriaSitemap, "colecoes": ColecaoSitemap}

urlpatterns = [
    path("saude/", core.saude, name="saude"),
    path("robots.txt", core.robots, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": SITEMAPS}, name="sitemap"),
    path("demo/emails/", core.caixa_emails, name="emails"),
    path("demo/entrar-cliente/", core.entrar_cliente_demo, name="demo_cliente"),
    path("demo/entrar-painel/", core.entrar_painel_demo, name="demo_painel"),
    path("conta/", include("contas.urls")),
    path("painel/", include("painel.urls")),
    path("admin/", admin.site.urls),
    path("media/<path:path>", serve, {"document_root": settings.MEDIA_ROOT}),
    path("", include("vendas.urls")),
    path("", include("catalogo.urls")),
]

handler404 = "core.views.erro_404"
handler500 = "core.views.erro_500"
