from django.contrib import admin

from .models import Cupom, Pedido

admin.site.register([Cupom, Pedido])
