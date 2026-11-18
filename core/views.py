from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import EmailSimulado

BACKEND = "django.contrib.auth.backends.ModelBackend"
EMAIL_CLIENTE_DEMO = "cliente.demo@exemplo.test"
USUARIO_GERENTE_DEMO = "gerente.demo"


def saude(request):
    return HttpResponse("ok", content_type="text/plain")


def robots(request):
    host = request.build_absolute_uri("/")[:-1]
    txt = (
        "User-agent: *\nAllow: /\nDisallow: /painel/\nDisallow: /carrinho/\n"
        "Disallow: /checkout/\nDisallow: /conta/\nDisallow: /pedido/\nDisallow: /demo/\n"
        f"Sitemap: {host}/sitemap.xml\n"
    )
    return HttpResponse(txt, content_type="text/plain")


def obter_cliente_demo():
    from contas.models import Endereco

    User = get_user_model()
    u, criado = User.objects.get_or_create(
        username=EMAIL_CLIENTE_DEMO,
        defaults={"email": EMAIL_CLIENTE_DEMO, "first_name": "Marina", "last_name": "Souza (demo)"},
    )
    if criado:
        u.set_unusable_password()
        u.save()
    if not u.enderecos.exists():
        Endereco.objects.create(
            usuario=u, apelido="Casa", destinatario="Marina Souza", cep="01310100",
            logradouro="Avenida Exemplo", numero="100", bairro="Centro", cidade="São Paulo",
            uf="SP", padrao=True,
        )
    return u


def obter_gerente_demo():
    User = get_user_model()
    u, criado = User.objects.get_or_create(
        username=USUARIO_GERENTE_DEMO,
        defaults={"email": "gerente.demo@exemplo.test", "first_name": "Gerente", "last_name": "Demo", "is_staff": True},
    )
    if criado or not u.is_staff:
        u.is_staff = True
        u.set_unusable_password()
        u.save()
    return u


@require_POST
def entrar_cliente_demo(request):
    if not settings.DEMO_MODE:
        raise Http404
    login(request, obter_cliente_demo(), backend=BACKEND)
    return redirect("contas:resumo")


@require_POST
def entrar_painel_demo(request):
    if not settings.DEMO_MODE:
        raise Http404
    login(request, obter_gerente_demo(), backend=BACKEND)
    return redirect("painel:dashboard")


def caixa_emails(request):
    """Mostra e-mails da sessão/usuário; equipe vê tudo."""
    visiveis = set(request.session.get("emails_demo", []))
    if request.user.is_authenticated and request.user.email:
        visiveis.add(request.user.email.lower())
    if request.user.is_staff:
        qs = EmailSimulado.objects.all()
    else:
        qs = EmailSimulado.objects.filter(para__in=visiveis) if visiveis else EmailSimulado.objects.none()
    emails = list(qs[:40])
    return render(request, "core/emails.html", {"emails": emails, "todos": request.user.is_staff})


def erro_404(request, exception):
    return render(request, "404.html", status=404)


def erro_500(request):
    return render(request, "500.html", status=500)
