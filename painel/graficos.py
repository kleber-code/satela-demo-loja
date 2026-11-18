"""Gráficos em SVG/CSS feitos à mão (sem bibliotecas)."""
from decimal import Decimal


def _nice_max(v):
    v = float(v)
    if v <= 0:
        return 1.0
    import math
    mag = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * mag:
            return m * mag
    return 10 * mag


def barras(pontos, largura=640, altura=240, formato=None):
    """pontos = [(rotulo, valor)]. Devolve geometria pronta para o template."""
    esq, dir_, topo, base = 54, 8, 12, 30
    area_w, area_h = largura - esq - dir_, altura - topo - base
    maximo = _nice_max(max([float(v) for _, v in pontos] + [0]))
    n = max(len(pontos), 1)
    passo = area_w / n
    w = max(min(passo * 0.64, 36), 3)
    barras_ = []
    for i, (rot, v) in enumerate(pontos):
        h = area_h * float(v) / maximo
        barras_.append({
            "x": round(esq + i * passo + (passo - w) / 2, 1), "y": round(topo + area_h - h, 1),
            "w": round(w, 1), "h": round(h, 1), "rotulo": rot, "valor": v,
            "mostrar_rotulo": i % max(1, n // 8) == 0 or i == n - 1,
            "cx": round(esq + i * passo + passo / 2, 1),
        })
    grade = []
    for k in range(5):
        val = maximo * k / 4
        y = topo + area_h - area_h * k / 4
        grade.append({"y": round(y, 1), "rotulo": (formato(val) if formato else f"{val:g}")})
    return {"largura": largura, "altura": altura, "barras": barras_, "grade": grade, "esq": esq,
            "dir": largura - dir_, "y_rot": altura - 10}


def hbarras(itens):
    """itens = [(rotulo, valor, extra)] -> adiciona 'pct' (0-100) relativo ao maior."""
    mx = max([float(v) for _, v, _ in itens] + [0]) or 1
    return [{"rotulo": r, "valor": v, "extra": e, "pct": round(float(v) / mx * 100, 1)} for r, v, e in itens]
