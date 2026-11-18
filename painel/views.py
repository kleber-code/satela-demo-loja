from datetime import timedelta
from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from catalogo.models import Avaliacao, Produto, Variacao
from core.templatetags.loja_tags import formatar_brl
from vendas import servicos
from vendas.models import D0, Cupom, ItemPedido, Pedido

from . import graficos
from .forms import CupomForm, ProdutoForm, VariacaoFormSet


def equipe_required(view):
    @wraps(view)
    def inner(request, *a, **kw):
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path(), "contas:entrar")
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *a, **kw)
    return inner


def _validos():
    return Pedido.objects.exclude(status=Pedido.CANCELADO)


def metricas(dias):
    ini = timezone.now() - timedelta(days=dias)
    qs = _validos().filter(criado__gte=ini)
    agg = qs.aggregate(receita=Sum("total"), n=Count("id"))
    receita, n = agg["receita"] or D0, agg["n"] or 0
    ticket = (receita / n).quantize(Decimal("0.01")) if n else D0
    # vendas por dia (preenche dias sem venda)
    por_dia = {r["d"]: r for r in qs.annotate(d=TruncDate("criado")).values("d").annotate(v=Sum("total"), n=Count("id"))}
    hoje = timezone.localdate()
    pontos = []
    for i in range(dias - 1, -1, -1):
        d = hoje - timedelta(days=i)
        pontos.append((d.strftime("%d/%m"), por_dia.get(d, {}).get("v") or D0))
    mais = (ItemPedido.objects.filter(pedido__in=qs).values("produto_nome")
            .annotate(q=Sum("quantidade"), r=Sum(F("preco_unit") * F("quantidade"))).order_by("-q")[:8])
    return {
        "receita": receita, "n": n, "ticket": ticket, "pontos": pontos, "dias": dias,
        "grafico": graficos.barras([(r, float(v)) for r, v in pontos], formato=lambda x: f"R$ {x:,.0f}".replace(",", ".")),
        "mais_vendidos": graficos.hbarras([(m["produto_nome"], m["q"], formatar_brl(m["r"])) for m in mais]),
        "itens_vendidos": ItemPedido.objects.filter(pedido__in=qs).aggregate(q=Sum("quantidade"))["q"] or 0,
        "qs": qs,
    }


@equipe_required
def dashboard(request):
    m = metricas(14)
    baixo = Variacao.objects.filter(ativa=True, estoque__lte=3, produto__ativo=True).select_related("produto").order_by("estoque")
    ctx = {
        "m": m, "ultimos": Pedido.objects.prefetch_related("itens")[:6],
        "aguardando": Pedido.objects.filter(status=Pedido.AGUARDANDO).count(),
        "a_enviar": Pedido.objects.filter(status__in=[Pedido.PAGO, Pedido.SEPARANDO]).count(),
        "aval_pend": Avaliacao.objects.filter(status="pendente").count(),
        "baixo": baixo[:6], "n_baixo": baixo.count(), "secao": "dashboard", "titulo_pagina": "Painel | Trilha & Co.",
    }
    return render(request, "painel/dashboard.html", ctx)


@equipe_required
def relatorios(request):
    try:
        dias = int(request.GET.get("dias", 30))
    except ValueError:
        dias = 30
    dias = dias if dias in (7, 14, 30, 60, 90) else 30
    m = metricas(dias)
    qs = m["qs"]
    por_cat = (ItemPedido.objects.filter(pedido__in=qs, variacao__isnull=False)
               .values("variacao__produto__categoria__nome").annotate(r=Sum(F("preco_unit") * F("quantidade"))).order_by("-r"))
    por_metodo = qs.values("metodo").annotate(n=Count("id"), r=Sum("total")).order_by("-r")
    nomes_metodo = dict(Pedido.METODOS)
    todos = Pedido.objects.filter(criado__gte=timezone.now() - timedelta(days=dias))
    status = todos.values("status").annotate(n=Count("id"))
    nomes_status = dict(Pedido.STATUS)
    ctx = {
        "m": m, "dias": dias, "opcoes_dias": (7, 14, 30, 60, 90), "secao": "relatorios",
        "por_cat": graficos.hbarras([(r["variacao__produto__categoria__nome"] or "—", r["r"], formatar_brl(r["r"])) for r in por_cat]),
        "por_metodo": graficos.hbarras([(nomes_metodo[r["metodo"]], r["n"], formatar_brl(r["r"])) for r in por_metodo]),
        "por_status": graficos.hbarras([(nomes_status[r["status"]], r["n"], "") for r in status]),
        "descontos": qs.aggregate(d=Sum("desconto"))["d"] or D0,
        "fretes": qs.aggregate(f=Sum("frete_valor"))["f"] or D0,
        "cancelados": todos.filter(status=Pedido.CANCELADO).count(),
        "titulo_pagina": "Relatórios | Painel",
    }
    return render(request, "painel/relatorios.html", ctx)


# ----------------------------------------------------------------- produtos


@equipe_required
def produtos(request):
    q = request.GET.get("q", "").strip()
    qs = Produto.objects.com_metricas().select_related("categoria").order_by("nome")
    if q:
        qs = qs.filter(Q(nome__icontains=q) | Q(variacoes__sku__icontains=q)).distinct()
    if request.GET.get("filtro") == "inativos":
        qs = qs.filter(ativo=False)
    page = Paginator(qs, 15).get_page(request.GET.get("pagina"))
    return render(request, "painel/produtos.html", {"page": page, "q": q, "secao": "produtos", "titulo_pagina": "Produtos | Painel"})


@equipe_required
def produto_form(request, pk=None):
    obj = get_object_or_404(Produto, pk=pk) if pk else None
    form = ProdutoForm(request.POST or None, request.FILES or None, instance=obj)
    fs = VariacaoFormSet(request.POST or None, instance=obj)
    if request.method == "POST":
        if form.is_valid():
            p = form.save(commit=False)
            fs = VariacaoFormSet(request.POST, instance=p)
            if fs.is_valid():
                p.save()
                form.save_m2m()
                fs.instance = p
                fs.save()
                messages.success(request, "Produto salvo.")
                return redirect("painel:produto_editar", pk=p.pk)
    return render(request, "painel/produto_form.html", {
        "form": form, "fs": fs, "obj": obj, "secao": "produtos", "titulo_pagina": "Produto | Painel"})


@equipe_required
@require_POST
def produto_excluir(request, pk):
    p = get_object_or_404(Produto, pk=pk)
    nome = p.nome
    p.delete()
    messages.info(request, f"“{nome}” excluído.")
    return redirect("painel:produtos")


@equipe_required
def estoque(request):
    qs = Variacao.objects.select_related("produto").order_by("produto__nome", "cor", "tamanho")
    f = request.GET.get("filtro", "")
    q = request.GET.get("q", "").strip()
    if f == "baixo":
        qs = qs.filter(estoque__gt=0, estoque__lte=3)
    elif f == "zerado":
        qs = qs.filter(estoque=0)
    if q:
        qs = qs.filter(Q(produto__nome__icontains=q) | Q(sku__icontains=q))
    page = Paginator(qs, 25).get_page(request.GET.get("pagina"))
    return render(request, "painel/estoque.html", {"page": page, "filtro": f, "q": q, "secao": "estoque", "titulo_pagina": "Estoque | Painel"})


@equipe_required
@require_POST
def estoque_salvar(request, pk):
    v = get_object_or_404(Variacao, pk=pk)
    try:
        novo = int(request.POST.get("estoque", ""))
        if novo < 0:
            raise ValueError
    except ValueError:
        messages.error(request, "Informe uma quantidade válida (0 ou mais).")
    else:
        v.estoque = novo
        v.save(update_fields=["estoque"])
        messages.success(request, f"Estoque de {v} atualizado para {novo}.")
    return redirect(request.POST.get("voltar") or "painel:estoque")


# ------------------------------------------------------------------ pedidos


@equipe_required
def pedidos(request):
    qs = Pedido.objects.prefetch_related("itens")
    st = request.GET.get("status", "")
    q = request.GET.get("q", "").strip()
    if st in dict(Pedido.STATUS):
        qs = qs.filter(status=st)
    if q:
        qs = qs.filter(Q(numero__icontains=q) | Q(nome__icontains=q) | Q(email__icontains=q))
    page = Paginator(qs, 15).get_page(request.GET.get("pagina"))
    contagem = {r["status"]: r["n"] for r in Pedido.objects.values("status").annotate(n=Count("id"))}
    return render(request, "painel/pedidos.html", {
        "page": page, "st": st, "q": q, "status_lista": Pedido.STATUS, "contagem": contagem,
        "secao": "pedidos", "titulo_pagina": "Pedidos | Painel"})


@equipe_required
def pedido_detalhe(request, numero):
    p = get_object_or_404(Pedido.objects.prefetch_related("itens", "eventos"), numero=numero)
    idx = Pedido.FLUXO.index(p.status) if p.status in Pedido.FLUXO else -1
    proximos = [(s, n) for s, n in Pedido.STATUS if s in Pedido.FLUXO and Pedido.FLUXO.index(s) > idx] if idx >= 0 else []
    return render(request, "painel/pedido.html", {
        "p": p, "linha": p.linha_do_tempo(), "proximos": proximos, "secao": "pedidos", "titulo_pagina": f"Pedido {p.numero} | Painel"})


@equipe_required
@require_POST
def pedido_acao(request, numero):
    p = get_object_or_404(Pedido, numero=numero)
    acao = request.POST.get("acao")
    try:
        if acao == "cancelar":
            servicos.cancelar_pedido(p, request.POST.get("motivo", "").strip()[:150] or "Cancelado pela loja.")
            messages.success(request, "Pedido cancelado e estoque devolvido.")
        elif acao == "status":
            servicos.mudar_status(p, request.POST.get("status", ""), "Atualizado pela loja.")
            messages.success(request, "Status atualizado e e-mail simulado enviado ao cliente.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    return redirect("painel:pedido", numero=numero)


# ------------------------------------------------------------------- cupons


@equipe_required
def cupons(request):
    return render(request, "painel/cupons.html", {"cupons": Cupom.objects.all(), "agora": timezone.now(), "secao": "cupons", "titulo_pagina": "Cupons | Painel"})


@equipe_required
def cupom_form(request, pk=None):
    obj = get_object_or_404(Cupom, pk=pk) if pk else None
    form = CupomForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Cupom salvo.")
        return redirect("painel:cupons")
    return render(request, "painel/cupom_form.html", {"form": form, "obj": obj, "secao": "cupons", "titulo_pagina": "Cupom | Painel"})


@equipe_required
@require_POST
def cupom_alternar(request, pk):
    c = get_object_or_404(Cupom, pk=pk)
    c.ativo = not c.ativo
    c.save(update_fields=["ativo"])
    return redirect("painel:cupons")


# --------------------------------------------------------------- avaliações


@equipe_required
def avaliacoes(request):
    st = request.GET.get("status", "pendente")
    qs = Avaliacao.objects.select_related("produto")
    if st in dict(Avaliacao.STATUS):
        qs = qs.filter(status=st)
    page = Paginator(qs, 15).get_page(request.GET.get("pagina"))
    contagem = {r["status"]: r["n"] for r in Avaliacao.objects.values("status").annotate(n=Count("id"))}
    return render(request, "painel/avaliacoes.html", {
        "page": page, "st": st, "status_lista": Avaliacao.STATUS, "contagem": contagem,
        "secao": "avaliacoes", "titulo_pagina": "Avaliações | Painel"})


@equipe_required
@require_POST
def avaliacao_acao(request, pk):
    a = get_object_or_404(Avaliacao, pk=pk)
    acao = request.POST.get("acao")
    if acao == "aprovar":
        a.status = "aprovada"
        a.save(update_fields=["status"])
    elif acao == "rejeitar":
        a.status = "rejeitada"
        a.save(update_fields=["status"])
    elif acao == "excluir":
        a.delete()
    return redirect(request.POST.get("voltar") or "painel:avaliacoes")
