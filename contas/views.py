from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.ratelimit import excedeu, zerar
from core.utils import lembrar_email
from vendas.models import Pedido

from .forms import CadastroForm, EnderecoModelForm, LoginForm
from .models import Endereco

User = get_user_model()


def _destino(request, padrao="contas:resumo"):
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    if nxt and url_has_allowed_host_and_scheme(nxt, {request.get_host()}, request.is_secure()):
        return nxt
    return padrao


def entrar(request):
    if request.user.is_authenticated:
        return redirect(_destino(request))
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        if excedeu(request, "login", 8, 300, extra=email):
            messages.error(request, "Muitas tentativas de login. Aguarde alguns minutos e tente de novo.")
        else:
            user = authenticate(request, username=email, password=form.cleaned_data["senha"])
            if user:
                zerar(request, "login", extra=email)
                login(request, user)
                return redirect(_destino(request, "painel:dashboard" if user.is_staff else "contas:resumo"))
            messages.error(request, "E-mail ou senha incorretos.")
    return render(request, "contas/login.html", {"form": form, "next": request.GET.get("next", ""),
                                                 "titulo_pagina": "Entrar | Trilha & Co.", "noindex": True})


def cadastro(request):
    form = CadastroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        u = User.objects.create_user(username=d["email"], email=d["email"], password=d["senha"], first_name=d["nome"])
        login(request, u)
        lembrar_email(request, u.email)
        from django.core.mail import send_mail
        send_mail("Bem-vindo(a) à Trilha & Co.", f"Olá, {u.first_name}! Sua conta de demonstração foi criada.\n\n-- loja de demonstração: nenhuma compra é real", None, [u.email], fail_silently=True)
        messages.success(request, "Conta criada! Bem-vindo(a).")
        return redirect("contas:resumo")
    return render(request, "contas/cadastro.html", {"form": form, "titulo_pagina": "Criar conta | Trilha & Co.", "noindex": True})


@require_POST
def sair(request):
    logout(request)
    messages.info(request, "Você saiu da conta.")
    return redirect("catalogo:home")


@login_required
def resumo(request):
    pedidos = request.user.pedidos.prefetch_related("itens")[:3]
    return render(request, "contas/resumo.html", {
        "pedidos": pedidos, "n_enderecos": request.user.enderecos.count(),
        "n_pedidos": request.user.pedidos.count(), "titulo_pagina": "Minha conta | Trilha & Co.", "noindex": True})


@login_required
def pedidos(request):
    return render(request, "contas/pedidos.html", {
        "pedidos": request.user.pedidos.prefetch_related("itens"), "titulo_pagina": "Meus pedidos | Trilha & Co.", "noindex": True})


@login_required
def enderecos(request):
    return render(request, "contas/enderecos.html", {
        "enderecos": request.user.enderecos.all(), "titulo_pagina": "Meus endereços | Trilha & Co.", "noindex": True})


@login_required
def endereco_form(request, pk=None):
    obj = get_object_or_404(Endereco, pk=pk, usuario=request.user) if pk else None
    form = EnderecoModelForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        e = form.save(commit=False)
        e.usuario = request.user
        if not request.user.enderecos.exists():
            e.padrao = True
        e.save()
        messages.success(request, "Endereço salvo.")
        return redirect("contas:enderecos")
    return render(request, "contas/endereco_form.html", {"form": form, "obj": obj, "titulo_pagina": "Endereço | Trilha & Co.", "noindex": True})


@login_required
@require_POST
def endereco_excluir(request, pk):
    get_object_or_404(Endereco, pk=pk, usuario=request.user).delete()
    messages.info(request, "Endereço removido.")
    return redirect("contas:enderecos")
