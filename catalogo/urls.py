from django.urls import path

from . import views

app_name = "catalogo"
urlpatterns = [
    path("", views.home, name="home"),
    path("loja/", views.lista, name="lista"),
    path("categoria/<slug:slug>/", views.categoria, name="categoria"),
    path("colecao/<slug:slug>/", views.colecao, name="colecao"),
    path("produto/<slug:slug>/", views.produto, name="produto"),
    path("produto/<slug:slug>/avaliar/", views.avaliar, name="avaliar"),
    path("img/p/<slug:slug>.svg", views.imagem, name="imagem"),
]
