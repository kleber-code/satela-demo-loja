"""Rate limit simples baseado em cache (por processo; suficiente para a demo)."""
from django.core.cache import cache


def ip_do_cliente(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        return xff.split(",")[-1].strip()
    return request.META.get("REMOTE_ADDR", "?")


def excedeu(request, escopo, maximo, janela=300, extra=""):
    """Conta uma tentativa; devolve True quando passou do limite."""
    chave = f"rl:{escopo}:{ip_do_cliente(request)}:{extra}"
    cache.add(chave, 0, janela)
    try:
        n = cache.incr(chave)
    except ValueError:
        cache.set(chave, 1, janela)
        n = 1
    return n > maximo


def zerar(request, escopo, extra=""):
    cache.delete(f"rl:{escopo}:{ip_do_cliente(request)}:{extra}")
