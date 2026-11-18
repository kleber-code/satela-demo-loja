from django.urls import path

from . import views

app_name = "painel"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("relatorios/", views.relatorios, name="relatorios"),
    path("produtos/", views.produtos, name="produtos"),
    path("produtos/novo/", views.produto_form, name="produto_novo"),
    path("produtos/<int:pk>/", views.produto_form, name="produto_editar"),
    path("produtos/<int:pk>/excluir/", views.produto_excluir, name="produto_excluir"),
    path("estoque/", views.estoque, name="estoque"),
    path("estoque/<int:pk>/", views.estoque_salvar, name="estoque_salvar"),
    path("pedidos/", views.pedidos, name="pedidos"),
    path("pedidos/<str:numero>/", views.pedido_detalhe, name="pedido"),
    path("pedidos/<str:numero>/acao/", views.pedido_acao, name="pedido_acao"),
    path("cupons/", views.cupons, name="cupons"),
    path("cupons/novo/", views.cupom_form, name="cupom_novo"),
    path("cupons/<int:pk>/", views.cupom_form, name="cupom_editar"),
    path("cupons/<int:pk>/alternar/", views.cupom_alternar, name="cupom_alternar"),
    path("avaliacoes/", views.avaliacoes, name="avaliacoes"),
    path("avaliacoes/<int:pk>/", views.avaliacao_acao, name="avaliacao_acao"),
]
