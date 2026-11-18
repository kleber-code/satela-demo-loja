from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from catalogo.models import Variacao
from contas.models import Endereco
from core.ratelimit import excedeu
from core.utils import lembrar_email

from . import frete as frete_mod
from . import pagamentos, servicos
from .carrinho import Carrinho
from .forms import DadosForm, EntregaForm, PagamentoForm
from .models import D0, Pedido

# ---------------------------------------------------------------- carrinho


def _frete_sessao(request, carrinho, linhas, subtotal):
    cep = request.session.get("frete", {}).get("cep")
    if not cep or not linhas:
        return None, []
    try:
        ops = frete_mod.calcular(cep, subtotal, sum(l.quantidade for l in linhas))
    except ValueError:
        return None, []
    return cep, ops


def ver_carrinho(request):
    c = Carrinho(request)
    linhas = c.linhas()
    subtotal = c.subtotal(linhas)
    cep, opcoes = _frete_sessao(request, c, linhas, subtotal)
    t = c.totais(opcoes[0].valor if opcoes else D0, linhas)
    faltam = None
    from django.conf import settings
    from decimal import Decimal
    limite = Decimal(settings.FRETE_GRATIS_ACIMA)
    if 0 < subtotal < limite:
        faltam = limite - subtotal
    return render(request, "carrinho/carrinho.html", {
        "linhas": linhas, "t": t, "cep": cep, "opcoes": opcoes, "faltam_frete": faltam,
        "limite_frete": limite, "titulo_pagina": "Seu carrinho | Trilha & Co.", "noindex": True,
    })


@require_POST
def adicionar(request):
    try:
        v = Variacao.objects.select_related("produto").get(pk=int(request.POST.get("variacao", "")), ativa=True, produto__ativo=True)
        qtd = max(1, min(int(request.POST.get("quantidade", "1") or 1), 10))
    except (ValueError, Variacao.DoesNotExist):
        messages.error(request, "Escolha tamanho e cor antes de adicionar ao carrinho.")
        return redirect(request.META.get("HTTP_REFERER") or "catalogo:lista")
    try:
        add = Carrinho(request).adicionar(v, qtd)
        if add < qtd:
            messages.warning(request, f"Adicionamos {add}: é o máximo disponível para esta variação.")
        else:
            messages.success(request, f"{v.produto.nome} ({v.descricao}) foi para o carrinho.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
        return redirect(v.produto)
    if request.POST.get("comprar_agora"):
        return redirect("vendas:carrinho")
    return redirect(v.produto)


@require_POST
def atualizar(request):
    c = Carrinho(request)
    for k, val in request.POST.items():
        if k.startswith("q_"):
            try:
                c.definir(int(k[2:]), int(val))
            except ValueError:
                pass
    messages.success(request, "Carrinho atualizado.")
    return redirect("vendas:carrinho")


@require_POST
def remover(request):
    try:
        Carrinho(request).remover(int(request.POST.get("variacao", "0")))
    except ValueError:
        pass
    return redirect("vendas:carrinho")


@require_POST
def cupom(request):
    c = Carrinho(request)
    if request.POST.get("remover"):
        c.remover_cupom()
        messages.info(request, "Cupom removido.")
        return redirect("vendas:carrinho")
    if excedeu(request, "cupom", 10, 300):
        messages.error(request, "Muitas tentativas de cupom. Aguarde alguns minutos.")
        return redirect("vendas:carrinho")
    try:
        cp = c.aplicar_cupom(request.POST.get("codigo", ""))
        messages.success(request, f"Cupom {cp.codigo} aplicado: {cp.resumo}.")
    except ValidationError as e:
        messages.error(request, e.messages[0])
    return redirect("vendas:carrinho")


@require_POST
def frete_carrinho(request):
    cep = frete_mod.limpar_cep(request.POST.get("cep", ""))
    if not frete_mod.cep_valido(cep):
        messages.error(request, "CEP inválido: informe 8 números.")
    else:
        request.session["frete"] = {"cep": cep}
    return redirect("vendas:carrinho")


@require_GET
def frete_json(request):
    """Simulação de frete (usada na página do produto e no checkout)."""
    cep = frete_mod.limpar_cep(request.GET.get("cep", ""))
    try:
        sub = request.GET.get("subtotal") or "0"
        from decimal import Decimal, InvalidOperation
        try:
            subtotal = Decimal(sub)
        except InvalidOperation:
            subtotal = Decimal("0")
        c = Carrinho(request)
        if request.GET.get("carrinho") == "1":
            linhas = c.linhas()
            subtotal, qtd = c.subtotal(linhas), sum(l.quantidade for l in linhas) or 1
        else:
            qtd = 1
        ops = frete_mod.calcular(cep, subtotal, qtd)
    except ValueError as e:
        return JsonResponse({"erro": str(e)}, status=400)
    from core.templatetags.loja_tags import formatar_brl
    return JsonResponse({"regiao": ops[0].regiao, "simulado": True, "opcoes": [
        {"codigo": o.codigo, "nome": o.nome, "valor": str(o.valor), "valor_fmt": "Grátis" if o.valor == 0 else formatar_brl(o.valor),
         "prazo": o.prazo} for o in ops]})


# ---------------------------------------------------------------- checkout


def _checkout_base(request):
    c = Carrinho(request)
    linhas = c.linhas()
    return c, linhas


def _resumo(request, c, linhas, frete_codigo=None):
    sub = c.subtotal(linhas)
    st = request.session.get("checkout", {})
    valor, nome, prazo = D0, "", 0
    cod = frete_codigo or st.get("frete")
    end = st.get("endereco")
    if cod and end:
        try:
            o = frete_mod.opcao_por_codigo(end["cep"], sub, sum(l.quantidade for l in linhas), cod)
            valor, nome, prazo = o.valor, o.nome, o.prazo
        except ValueError:
            pass
    t = c.totais(valor, linhas)
    return {"linhas": linhas, "t": t, "frete_nome": nome, "frete_prazo": prazo, "tem_frete": bool(nome)}


def _guarda(request, etapa):
    """Garante carrinho válido e etapas anteriores. Devolve redirect ou None."""
    c, linhas = _checkout_base(request)
    if not linhas:
        messages.info(request, "Seu carrinho está vazio.")
        return redirect("vendas:carrinho")
    if any(l.aviso for l in linhas):
        messages.error(request, "Ajuste os itens do carrinho antes de continuar.")
        return redirect("vendas:carrinho")
    st = request.session.get("checkout", {})
    if etapa >= 2 and "cliente" not in st:
        return redirect("vendas:checkout")
    if etapa >= 3 and "endereco" not in st:
        return redirect("vendas:checkout_entrega")
    return None


def checkout_dados(request):
    if r := _guarda(request, 1):
        return r
    c, linhas = _checkout_base(request)
    st = request.session.get("checkout", {})
    ini = st.get("cliente") or {}
    if not ini and request.user.is_authenticated:
        ini = {"nome": request.user.get_full_name(), "email": request.user.email}
    form = DadosForm(request.POST or None, initial=ini)
    if request.method == "POST" and form.is_valid():
        st["cliente"] = form.cleaned_data
        request.session["checkout"] = st
        return redirect("vendas:checkout_entrega")
    ctx = {"etapa": 1, "form": form, **_resumo(request, c, linhas), "titulo_pagina": "Checkout: seus dados", "noindex": True}
    return render(request, "checkout/dados.html", ctx)


def checkout_entrega(request):
    if r := _guarda(request, 2):
        return r
    c, linhas = _checkout_base(request)
    st = request.session.get("checkout", {})
    ini = dict(st.get("endereco") or {})
    ini["frete"] = st.get("frete", "economico")
    enderecos = list(request.user.enderecos.all()) if request.user.is_authenticated else []
    sel = request.GET.get("endereco")
    if sel and sel.isdigit():
        e = next((x for x in enderecos if x.id == int(sel)), None)
        if e:
            ini.update(destinatario=e.destinatario, cep=e.cep, logradouro=e.logradouro, numero=e.numero,
                       complemento=e.complemento, bairro=e.bairro, cidade=e.cidade, uf=e.uf)
    elif not ini.get("cep"):
        pad = next((x for x in enderecos if x.padrao), enderecos[0] if enderecos else None)
        if pad:
            ini.update(destinatario=pad.destinatario, cep=pad.cep, logradouro=pad.logradouro, numero=pad.numero,
                       complemento=pad.complemento, bairro=pad.bairro, cidade=pad.cidade, uf=pad.uf)
        elif request.session.get("frete", {}).get("cep"):
            ini["cep"] = request.session["frete"]["cep"]
        if not ini.get("destinatario"):
            ini["destinatario"] = st["cliente"]["nome"]
    form = EntregaForm(request.POST or None, initial=ini)
    if request.method == "POST" and form.is_valid():
        d = dict(form.cleaned_data)
        frete = d.pop("frete")
        salvar = d.pop("salvar")
        st["endereco"], st["frete"] = d, frete
        request.session["checkout"] = st
        if salvar and request.user.is_authenticated:
            Endereco.objects.get_or_create(usuario=request.user, cep=d["cep"], numero=d["numero"], logradouro=d["logradouro"],
                                           defaults=dict(apelido="Entrega", destinatario=d["destinatario"], complemento=d["complemento"],
                                                         bairro=d["bairro"], cidade=d["cidade"], uf=d["uf"]))
        return redirect("vendas:checkout_pagamento")
    cep_atual = frete_mod.limpar_cep(form["cep"].value() or "")
    opcoes = []
    if frete_mod.cep_valido(cep_atual):
        opcoes = frete_mod.calcular(cep_atual, c.subtotal(linhas), sum(l.quantidade for l in linhas))
    ctx = {"etapa": 2, "form": form, "enderecos": enderecos, "opcoes": opcoes,
           **_resumo(request, c, linhas), "titulo_pagina": "Checkout: entrega", "noindex": True}
    return render(request, "checkout/entrega.html", ctx)


def checkout_pagamento(request):
    if r := _guarda(request, 3):
        return r
    c, linhas = _checkout_base(request)
    st = request.session["checkout"]
    form = PagamentoForm(request.POST or None, initial={"metodo": "cartao"})
    erro = ""
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if excedeu(request, "pagto", 15, 300):
            erro = "Muitas tentativas de pagamento. Aguarde alguns minutos."
        else:
            try:
                pedido = servicos.criar_pedido(
                    itens=[(l.variacao.id, l.quantidade) for l in linhas],
                    cliente=st["cliente"], endereco=st["endereco"], frete_codigo=st["frete"],
                    cupom_codigo=c.codigo_cupom, metodo=d["metodo"],
                    cartao={"numero": d["cartao_numero"], "validade": d["cartao_validade"], "cvv": d["cartao_cvv"], "nome": d["cartao_nome"]},
                    usuario=request.user if request.user.is_authenticated else None,
                    base_url=f"{request.scheme}://{request.get_host()}",
                )
            except servicos.PagamentoRecusado as e:
                erro = f"Pagamento recusado: {e} Nenhuma cobrança foi feita (é uma simulação)."
            except servicos.EstoqueInsuficiente as e:
                for p in e.problemas:
                    messages.error(request, p)
                return redirect("vendas:carrinho")
            except ValidationError as e:
                messages.error(request, e.messages[0])
                return redirect("vendas:carrinho")
            except ValueError as e:
                messages.error(request, str(e))
                return redirect("vendas:checkout_entrega")
            else:
                lembrar_email(request, pedido.email)
                nums = request.session.get("pedidos", [])
                request.session["pedidos"] = (nums + [pedido.numero])[-10:]
                c.limpar()
                return redirect("vendas:pedido", numero=pedido.numero)
    ctx = {"etapa": 3, "form": form, "erro": erro, **_resumo(request, c, linhas),
           "titulo_pagina": "Checkout: pagamento", "noindex": True,
           "cartoes": [("4242 4242 4242 4242", "Aprovado (Visa)"), ("5555 5555 5555 4444", "Aprovado (Mastercard)"),
                       ("4000 0000 0000 0002", "Recusado pelo emissor"), ("4000 0000 0000 9995", "Saldo insuficiente"),
                       ("4000 0000 0000 0069", "Cartão expirado")]}
    return render(request, "checkout/pagamento.html", ctx)


# ---------------------------------------------------------------- pedidos


def pode_ver(request, pedido):
    u = request.user
    if u.is_authenticated and (u.is_staff or pedido.usuario_id == u.id):
        return True
    return pedido.numero in request.session.get("pedidos", [])


def _pedido_ou_404(request, numero):
    p = get_object_or_404(Pedido.objects.prefetch_related("itens", "eventos"), numero=numero)
    if not pode_ver(request, p):
        raise Http404
    return p


def pedido(request, numero):
    p = _pedido_ou_404(request, numero)
    return render(request, "pedidos/confirmacao.html", {
        "p": p, "linha": p.linha_do_tempo(), "titulo_pagina": f"Pedido {p.numero} | Trilha & Co.", "noindex": True})


@require_POST
def simular_pagamento(request, numero):
    p = _pedido_ou_404(request, numero)
    if p.metodo in ("pix", "boleto"):
        try:
            servicos.confirmar_pagamento(p, "Pix recebido (simulado)." if p.metodo == "pix" else "Boleto compensado (simulado).")
            messages.success(request, "Pagamento simulado confirmado!")
        except ValidationError as e:
            messages.error(request, e.messages[0])
    return redirect("vendas:pedido", numero=numero)


@require_POST
def cancelar_cliente(request, numero):
    p = _pedido_ou_404(request, numero)
    if p.status != Pedido.AGUARDANDO:
        messages.error(request, "Só é possível cancelar pedidos que ainda aguardam pagamento.")
    else:
        try:
            servicos.cancelar_pedido(p, "Cancelado a pedido do cliente.")
            messages.success(request, "Pedido cancelado e estoque devolvido.")
        except ValidationError as e:
            messages.error(request, e.messages[0])
    return redirect("vendas:pedido", numero=numero)


def qr_pix(request, numero):
    p = _pedido_ou_404(request, numero)
    return HttpResponse(pagamentos.qr_exemplo_svg(p.numero), content_type="image/svg+xml")


def rastreio(request):
    p = None
    if request.method == "POST":
        if excedeu(request, "rastreio", 10, 300):
            messages.error(request, "Muitas consultas. Aguarde alguns minutos.")
        else:
            num = request.POST.get("numero", "").strip().upper()
            email = request.POST.get("email", "").strip().lower()
            p = Pedido.objects.filter(numero=num, email__iexact=email).prefetch_related("itens", "eventos").first()
            if not p:
                messages.error(request, "Não encontramos um pedido com esse número e e-mail.")
    return render(request, "pedidos/rastreio.html", {
        "p": p, "linha": p.linha_do_tempo() if p else None, "titulo_pagina": "Acompanhar pedido | Trilha & Co.", "noindex": True})
