from django.contrib import admin

from .models import Avaliacao, Categoria, Colecao, Produto, Variacao

admin.site.register([Categoria, Colecao, Produto, Variacao, Avaliacao])
