from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.ratelimit import excedeu

from .ilustracoes import gerar_svg
from .models import Avaliacao, Categoria, Colecao, Produto

ORDENS = {
    "relevancia": ("Relevância", ["-destaque", "-criado"]),
    "menor": ("Menor preço", ["preco_ord", "nome"]),
    "maior": ("Maior preço", ["-preco_ord", "nome"]),
    "novos": ("Lançamentos", ["-criado"]),
    "nota": ("Melhor avaliados", ["-nota_media", "-qtd_avaliacoes"]),
    "nome": ("Nome (A–Z)", ["nome"]),
}


def home(request):
    base = Produto.objects.ativos().com_metricas().select_related("categoria")
    ctx = {
        "colecoes": Colecao.objects.filter(ativa=True)[:3],
        "destaques": base.filter(destaque=True)[:8],
        "novos": base.filter(novo=True)[:4],
        "promocoes": base.filter(preco_promocional__isnull=False)[:4],
        "categorias": Categoria.objects.annotate(n=Count("produtos", filter=Q(produtos__ativo=True))),
        "avaliacoes": Avaliacao.objects.filter(status="aprovada", nota__gte=4).select_related("produto")[:3],
        "titulo_pagina": "Trilha & Co. | Roupas e equipamentos para o dia a dia ao ar livre",
        "meta_descricao": "Loja de demonstração: roupas, calçados e acessórios outdoor. Nenhuma compra é real.",
    }
    return render(request, "loja/home.html", ctx)


def _listar(request, base, titulo, extra=None):
    from django.db.models import Case, DecimalField, F, When

    qs = base.ativos().com_metricas().select_related("categoria").annotate(
        preco_ord=Case(When(preco_promocional__isnull=False, then=F("preco_promocional")),
                       default=F("preco"), output_field=DecimalField())
    )
    g = request.GET
    q = g.get("q", "").strip()
    if q:
        qs = qs.filter(Q(nome__icontains=q) | Q(resumo__icontains=q) | Q(descricao__icontains=q)
                       | Q(categoria__nome__icontains=q))
    cat = g.get("categoria", "")
    if cat:
        qs = qs.filter(categoria__slug=cat)
    for chave, op in (("preco_min", "gte"), ("preco_max", "lte")):
        v = g.get(chave, "").replace(",", ".").strip()
        try:
            if v:
                qs = qs.filter(**{f"preco_ord__{op}": v})
        except Exception:
            pass
    disp = g.get("disp", "")
    if disp == "1":
        qs = qs.filter(estoque_total__gt=0)
    if g.get("promo") == "1":
        qs = qs.filter(preco_promocional__isnull=False)
    ordem = g.get("ordem", "relevancia")
    if ordem not in ORDENS:
        ordem = "relevancia"
    qs = qs.order_by(*ORDENS[ordem][1])
    page = Paginator(qs, 12).get_page(g.get("pagina"))
    ctx = {
        "page": page, "q": q, "ordem": ordem, "ordens": [(k, v[0]) for k, v in ORDENS.items()],
        "categorias": Categoria.objects.all(), "cat_sel": cat, "disp": disp,
        "preco_min": g.get("preco_min", ""), "preco_max": g.get("preco_max", ""),
        "promo": g.get("promo", ""), "titulo": titulo,
        "titulo_pagina": f"{titulo} | Trilha & Co.",
    }
    ctx.update(extra or {})
    return render(request, "loja/lista.html", ctx)


def lista(request):
    titulo = f"Busca por “{request.GET['q'].strip()}”" if request.GET.get("q", "").strip() else "Todos os produtos"
    return _listar(request, Produto.objects, titulo)


def categoria(request, slug):
    cat = get_object_or_404(Categoria, slug=slug)
    r = _listar(request, Produto.objects.filter(categoria=cat), cat.nome,
                {"categoria_atual": cat, "meta_descricao": cat.descricao})
    return r


def colecao(request, slug):
    col = get_object_or_404(Colecao, slug=slug, ativa=True)
    return _listar(request, Produto.objects.filter(colecoes=col), col.nome,
                   {"colecao_atual": col, "meta_descricao": col.subtitulo})


def _schema(request, p, estoque, agg):
    import json

    from django.utils.safestring import mark_safe
    d = {
        "@context": "https://schema.org", "@type": "Product", "name": p.nome,
        "image": [request.build_absolute_uri(u) for u in p.galeria()],
        "description": (p.resumo or p.descricao)[:300], "sku": f"TC-{p.pk}",
        "brand": {"@type": "Brand", "name": "Trilha & Co."},
        "category": p.categoria.nome,
        "offers": {
            "@type": "Offer", "priceCurrency": "BRL", "price": str(p.preco_final),
            "url": request.build_absolute_uri(p.get_absolute_url()),
            "availability": "https://schema.org/InStock" if estoque > 0 else "https://schema.org/OutOfStock",
        },
    }
    if agg["n"]:
        d["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": round(agg["media"], 1), "reviewCount": agg["n"]}
    return mark_safe(json.dumps(d, ensure_ascii=False).replace("<", "\\u003c"))


def produto(request, slug):
    p = get_object_or_404(Produto.objects.select_related("categoria"), slug=slug, ativo=True)
    variacoes = list(p.variacoes.filter(ativa=True))
    cores = []
    vistos = set()
    for v in variacoes:
        if v.cor not in vistos:
            vistos.add(v.cor)
            cores.append({"nome": v.cor, "hex": v.cor_hex})
    tamanhos = []
    for v in variacoes:
        if v.tamanho and v.tamanho not in tamanhos:
            tamanhos.append(v.tamanho)
    estoque_total = sum(v.estoque for v in variacoes)
    aprovadas = p.avaliacoes.filter(status="aprovada")
    agg = aprovadas.aggregate(media=Avg("nota"), n=Count("id"))
    dist = {i: aprovadas.filter(nota=i).count() for i in range(5, 0, -1)}
    relacionados = (Produto.objects.ativos().com_metricas().filter(categoria=p.categoria)
                    .exclude(pk=p.pk).select_related("categoria")[:4])
    relacionados = list(relacionados)
    if len(relacionados) < 4:
        relacionados = list(Produto.objects.ativos().com_metricas().exclude(pk=p.pk).select_related("categoria")[:4])
    ctx = {
        "p": p, "variacoes": variacoes, "cores": cores, "tamanhos": tamanhos,
        "estoque_total": estoque_total, "avaliacoes": aprovadas[:12], "media": agg["media"] or 0,
        "qtd_aval": agg["n"], "dist": dist, "relacionados": relacionados,
        "titulo_pagina": f"{p.nome} | Trilha & Co.",
        "meta_descricao": (p.resumo or p.descricao)[:155],
        "og_imagem": p.url_imagem(0),
        "schema_json": _schema(request, p, estoque_total, agg),
        "variacoes_json": [
            {"id": v.id, "cor": v.cor, "tamanho": v.tamanho, "estoque": v.estoque, "hex": v.cor_hex}
            for v in variacoes
        ],
    }
    return render(request, "loja/produto.html", ctx)


@require_POST
def avaliar(request, slug):
    p = get_object_or_404(Produto, slug=slug, ativo=True)
    if excedeu(request, "aval", 5, 600):
        messages.error(request, "Muitas avaliações em pouco tempo. Tente novamente em alguns minutos.")
        return redirect(p)
    try:
        nota = int(request.POST.get("nota", ""))
    except ValueError:
        nota = 0
    titulo = request.POST.get("titulo", "").strip()[:80]
    texto = request.POST.get("texto", "").strip()[:1000]
    nome = request.POST.get("nome", "").strip()[:60]
    if request.user.is_authenticated and not nome:
        nome = request.user.first_name or "Cliente"
    if not (1 <= nota <= 5) or not titulo or not texto or not nome:
        messages.error(request, "Preencha nome, nota, título e comentário.")
        return redirect(p.get_absolute_url() + "#avaliacoes")
    Avaliacao.objects.create(
        produto=p, nome=nome, nota=nota, titulo=titulo, texto=texto,
        usuario=request.user if request.user.is_authenticated else None,
    )
    messages.success(request, "Obrigado! Sua avaliação foi enviada e aparece após moderação.")
    return redirect(p.get_absolute_url() + "#avaliacoes")


def imagem(request, slug):
    p = Produto.objects.filter(slug=slug).values("nome", "forma", "cor_base").first()
    if not p:
        raise Http404
    try:
        idx = max(0, min(3, int(request.GET.get("i", 0))))
    except ValueError:
        idx = 0
    cor = request.GET.get("c") or p["cor_base"]
    resp = HttpResponse(gerar_svg(p["forma"], cor, idx, p["nome"]), content_type="image/svg+xml")
    resp["Cache-Control"] = "public, max-age=86400"
    return resp
