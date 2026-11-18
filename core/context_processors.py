from django.conf import settings


def loja(request):
    from catalogo.models import Categoria

    from vendas.carrinho import Carrinho

    return {
        "LOJA_NOME": settings.LOJA_NOME,
        "DEMO_MODE": settings.DEMO_MODE,
        "nav_categorias": Categoria.objects.all()[:8],
        "carrinho_qtd": Carrinho(request).quantidade,
    }
