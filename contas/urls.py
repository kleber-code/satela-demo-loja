from django.urls import path

from . import views

app_name = "contas"
urlpatterns = [
    path("", views.resumo, name="resumo"),
    path("entrar/", views.entrar, name="entrar"),
    path("cadastro/", views.cadastro, name="cadastro"),
    path("sair/", views.sair, name="sair"),
    path("pedidos/", views.pedidos, name="pedidos"),
    path("enderecos/", views.enderecos, name="enderecos"),
    path("enderecos/novo/", views.endereco_form, name="endereco_novo"),
    path("enderecos/<int:pk>/", views.endereco_form, name="endereco_editar"),
    path("enderecos/<int:pk>/excluir/", views.endereco_excluir, name="endereco_excluir"),
]
