"""Ilustrações de produto geradas por código (SVG). Sem imagens de terceiros."""
import re
from html import escape

HEX = re.compile(r"^[0-9a-fA-F]{6}$")


def _rgb(h):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def misturar(h, alvo, t):
    """Mistura a cor h com alvo (r,g,b) na proporção t (0..1)."""
    r, g, b = _rgb(h)
    return "#%02x%02x%02x" % tuple(round(c + (a - c) * t) for c, a in zip((r, g, b), alvo))


def claro(h, t=0.3):
    return misturar(h, (255, 255, 255), t)


def escuro(h, t=0.25):
    return misturar(h, (0, 0, 0), t)


def _forma(forma, c):
    d, l = escuro(c, 0.22), claro(c, 0.22)
    if forma == "camiseta":
        return (
            f'<path d="M60 40 L82 32 Q100 50 118 32 L140 40 L170 74 L148 92 L136 80 L136 164 L64 164 L64 80 L52 92 L30 74 Z" fill="{c}"/>'
            f'<path d="M82 32 Q100 50 118 32 Q100 42 82 32Z" fill="{d}"/>'
            f'<path d="M64 80 L64 164 L74 164 L74 84Z" fill="{d}" opacity=".25"/>'
            f'<circle cx="112" cy="70" r="7" fill="{l}"/><path d="M108 74 l4 -8 l4 8z" fill="{d}"/>'
        )
    if forma == "moletom":
        return (
            f'<path d="M64 46 L136 46 L174 84 L174 152 L152 152 L146 104 L142 170 L58 170 L54 104 L48 152 L26 152 L26 84 Z" fill="{c}"/>'
            f'<path d="M72 40 Q100 -2 128 40 Q100 60 72 40Z" fill="{d}"/>'
            f'<path d="M84 44 Q100 22 116 44 Q100 54 84 44Z" fill="{escuro(c,0.5)}"/>'
            f'<path d="M92 52 v22 M108 52 v22" stroke="{l}" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M72 124 H128 L134 150 H66Z" fill="{d}" opacity=".55"/>'
            f'<rect x="58" y="158" width="84" height="12" fill="{d}"/>'
        )
    if forma == "calca":
        return (
            f'<path d="M64 26 H136 L148 174 H112 L100 82 L88 174 H52 Z" fill="{c}"/>'
            f'<rect x="64" y="26" width="72" height="14" fill="{d}"/>'
            f'<path d="M100 40 V82" stroke="{d}" stroke-width="2"/>'
            f'<path d="M72 56 q12 8 20 0" stroke="{d}" stroke-width="2" fill="none"/>'
            f'<path d="M52 160 H88 M112 160 H148" stroke="{d}" stroke-width="3"/>'
        )
    if forma == "tenis":
        return (
            f'<path d="M24 142 V108 Q24 98 34 96 L64 90 Q80 80 88 66 L112 84 Q132 110 162 118 Q184 124 184 142 Z" fill="{c}"/>'
            f'<path d="M24 142 H184 V154 Q184 160 176 160 H32 Q24 160 24 152Z" fill="#f2f0ea"/>'
            f'<path d="M24 142 H184" stroke="{d}" stroke-width="3"/>'
            f'<path d="M90 70 l14 -6 M98 80 l14 -6 M106 90 l14 -6" stroke="{l}" stroke-width="4" stroke-linecap="round"/>'
            f'<path d="M40 130 Q90 112 150 134" stroke="{l}" stroke-width="5" fill="none" stroke-linecap="round"/>'
        )
    if forma == "mochila":
        return (
            f'<path d="M78 40 Q78 20 100 20 Q122 20 122 40" fill="none" stroke="{d}" stroke-width="7" stroke-linecap="round"/>'
            f'<rect x="56" y="38" width="88" height="130" rx="30" fill="{c}"/>'
            f'<rect x="68" y="104" width="64" height="48" rx="12" fill="{d}"/>'
            f'<path d="M72 118 H128" stroke="{l}" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M72 72 H128" stroke="{d}" stroke-width="3" stroke-linecap="round" stroke-dasharray="2 6"/>'
            f'<rect x="92" y="126" width="16" height="8" rx="3" fill="{l}"/>'
        )
    if forma == "bone":
        return (
            f'<path d="M36 124 Q36 52 100 52 Q164 52 164 124 Z" fill="{c}"/>'
            f'<path d="M100 52 V124 M68 62 Q64 90 66 124 M132 62 Q136 90 134 124" stroke="{d}" stroke-width="2" fill="none"/>'
            f'<path d="M28 124 Q100 106 190 132 Q170 152 100 144 Q48 140 28 124Z" fill="{d}"/>'
            f'<circle cx="100" cy="52" r="5" fill="{l}"/>'
            f'<rect x="88" y="82" width="24" height="16" rx="4" fill="{l}"/>'
        )
    if forma == "garrafa":
        return (
            f'<rect x="82" y="22" width="36" height="20" rx="6" fill="{d}"/>'
            f'<path d="M86 42 H114 V54 Q132 62 132 80 V160 Q132 172 120 172 H80 Q68 172 68 160 V80 Q68 62 86 54Z" fill="{c}"/>'
            f'<rect x="68" y="96" width="64" height="30" fill="{d}" opacity=".5"/>'
            f'<path d="M78 70 V150" stroke="{l}" stroke-width="5" stroke-linecap="round" opacity=".6"/>'
        )
    # relogio
    return (
        f'<rect x="82" y="14" width="36" height="172" rx="10" fill="{d}"/>'
        f'<circle cx="100" cy="100" r="44" fill="{c}"/>'
        f'<circle cx="100" cy="100" r="34" fill="#f6f4ee"/>'
        f'<path d="M100 100 V76 M100 100 L118 108" stroke="#222" stroke-width="4" stroke-linecap="round"/>'
        f'<circle cx="100" cy="100" r="4" fill="{c}"/>'
        f'<path d="M100 70 v4 M100 126 v4 M70 100 h4 M126 100 h4" stroke="#555" stroke-width="2"/>'
    )


def gerar_svg(forma, cor, idx=0, nome=""):
    cor = "#" + cor.lstrip("#") if HEX.match(cor.lstrip("#")) else "#1b7a55"
    bg1, bg2 = claro(cor, 0.88), claro(cor, 0.7)
    fig = _forma(forma, cor)
    gid = f"g{idx}"
    defs = f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient></defs>'
    if idx == 0:
        corpo = (
            f'<rect width="200" height="200" fill="url(#{gid})"/>'
            f'<ellipse cx="100" cy="178" rx="62" ry="7" fill="#000" opacity=".12"/>'
            f'<g transform="translate(100 98) scale(.9) translate(-100 -98)">{fig}</g>'
        )
    elif idx == 1:
        corpo = (
            f'<rect width="200" height="200" fill="{claro(cor, 0.82)}"/>'
            f'<g transform="translate(100 100) scale(1.75) translate(-100 -92)">{fig}</g>'
        )
    elif idx == 2:
        pts = "".join(f'<circle cx="{x}" cy="{y}" r="1.6"/>' for x in range(10, 200, 20) for y in range(10, 200, 20))
        corpo = (
            f'<rect width="200" height="200" fill="{escuro(cor, 0.55)}"/>'
            f'<g fill="#fff" opacity=".12">{pts}</g>'
            f'<circle cx="100" cy="100" r="68" fill="{escuro(cor, 0.3)}"/>'
            f'<g transform="translate(100 100) scale(.72) translate(-100 -100)">{fig}</g>'
        )
    else:
        corpo = (
            f'<rect width="200" height="200" fill="#f4f1ea"/>'
            f'<circle cx="100" cy="104" r="78" fill="{claro(cor, 0.6)}"/>'
            f'<g transform="rotate(-8 100 100) translate(100 100) scale(.8) translate(-100 -100)">{fig}</g>'
            f'<rect x="0" y="176" width="200" height="24" fill="{escuro(cor, 0.4)}"/>'
            f'<text x="100" y="192" text-anchor="middle" font-family="Georgia,serif" font-size="9" letter-spacing="3" fill="#fff">TRILHA &amp; CO.</text>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" role="img" aria-label="{escape(nome or forma)}">'
        f'<title>{escape(nome or forma)}</title>{defs}{corpo}</svg>'
    )
