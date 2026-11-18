from decimal import ROUND_HALF_UP, Decimal

from django import template

register = template.Library()


def formatar_brl(valor):
    try:
        v = Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        return ""
    inteiro, dec = f"{abs(v):.2f}".split(".")
    partes = []
    while len(inteiro) > 3:
        partes.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    partes.insert(0, inteiro)
    sinal = "-" if v < 0 else ""
    return f"{sinal}R$ {'.'.join(partes)},{dec}"


@register.filter
def brl(valor):
    return formatar_brl(valor)


@register.filter
def pct(valor):
    return f"{valor}%"


@register.filter
def vezes(a, b):
    return a * b


@register.filter
def estrelas(nota):
    """'★★★★☆' para uma nota (float/int)."""
    n = int(round(float(nota or 0)))
    return "★" * n + "☆" * (5 - n)


@register.filter
def get_item(d, k):
    return d.get(k)


@register.simple_tag(takes_context=True)
def url_com(context, **kw):
    """Querystring atual com alterações (usado na paginação/filtros)."""
    q = context["request"].GET.copy()
    for k, v in kw.items():
        if v in (None, ""):
            q.pop(k, None)
        else:
            q[k] = v
    return "?" + q.urlencode() if q else "?"


@register.filter
def primeiro_nome(nome):
    return (nome or "").split(" ")[0]
