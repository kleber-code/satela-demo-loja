from django.conf import settings
from django.contrib.auth import login

from .views import BACKEND, EMAIL_CLIENTE_DEMO, obter_cliente_demo, obter_gerente_demo

CONTA_LIVRES = ("/conta/entrar/", "/conta/cadastro/", "/conta/sair/")


class EntradaDemoMiddleware:
    """Na demonstração, o painel abre como gerente demo e a conta como cliente demo, sem tela de login."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.DEMO_MODE and request.method in ("GET", "HEAD"):
            user, path = request.user, request.path
            if path.startswith("/painel/"):
                # o cliente demo também passa ao painel; clientes cadastrados continuam com 403
                if not user.is_authenticated or user.get_username() == EMAIL_CLIENTE_DEMO:
                    self._entrar(request, obter_gerente_demo())
            elif path.startswith("/conta/") and not path.startswith(CONTA_LIVRES) and not user.is_authenticated:
                self._entrar(request, obter_cliente_demo())
        return self.get_response(request)

    def _entrar(self, request, user):
        # trocar de usuário esvazia a sessão: preserva o carrinho e afins
        guardado = {k: v for k, v in request.session.items() if not k.startswith("_auth")}
        login(request, user, backend=BACKEND)
        request.session.update(guardado)
