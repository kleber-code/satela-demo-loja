from django.urls import path

from . import views

app_name = "vendas"
urlpatterns = [
    path("carrinho/", views.ver_carrinho, name="carrinho"),
    path("carrinho/adicionar/", views.adicionar, name="adicionar"),
    path("carrinho/atualizar/", views.atualizar, name="atualizar"),
    path("carrinho/remover/", views.remover, name="remover"),
    path("carrinho/cupom/", views.cupom, name="cupom"),
    path("carrinho/frete/", views.frete_carrinho, name="frete_carrinho"),
    path("frete/calcular/", views.frete_json, name="frete_json"),
    path("checkout/", views.checkout_dados, name="checkout"),
    path("checkout/entrega/", views.checkout_entrega, name="checkout_entrega"),
    path("checkout/pagamento/", views.checkout_pagamento, name="checkout_pagamento"),
    path("pedido/<str:numero>/", views.pedido, name="pedido"),
    path("pedido/<str:numero>/simular-pagamento/", views.simular_pagamento, name="simular_pagamento"),
    path("pedido/<str:numero>/cancelar/", views.cancelar_cliente, name="cancelar"),
    path("pedido/<str:numero>/pix.svg", views.qr_pix, name="qr_pix"),
    path("rastreio/", views.rastreio, name="rastreio"),
]
