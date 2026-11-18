"""Pagamento SIMULADO. Nenhuma operadora, nenhum dinheiro, nenhum dado real."""
import hashlib
import random
import re
from dataclasses import dataclass

# número de teste -> (aprovado, mensagem)
CARTOES_TESTE = {
    "4242424242424242": (True, "Pagamento aprovado."),
    "5555555555554444": (True, "Pagamento aprovado."),
    "4000000000000002": (False, "Cartão recusado pelo emissor (teste)."),
    "4000000000009995": (False, "Saldo insuficiente (teste)."),
    "4000000000000069": (False, "Cartão expirado (teste)."),
}


@dataclass
class ResultadoCartao:
    aprovado: bool
    mensagem: str
    final: str = ""


def processar_cartao(numero, validade="", cvv="", nome=""):
    n = re.sub(r"\D", "", numero or "")
    if len(n) < 13 or len(n) > 19:
        return ResultadoCartao(False, "Número de cartão inválido.")
    if not re.fullmatch(r"\d{2}/\d{2}", (validade or "").strip()):
        return ResultadoCartao(False, "Informe a validade no formato MM/AA.")
    mes = int(validade[:2])
    if not 1 <= mes <= 12:
        return ResultadoCartao(False, "Mês de validade inválido.")
    if not re.fullmatch(r"\d{3,4}", (cvv or "").strip()):
        return ResultadoCartao(False, "CVV inválido.")
    if not (nome or "").strip():
        return ResultadoCartao(False, "Informe o nome impresso no cartão.")
    if n in CARTOES_TESTE:
        ok, msg = CARTOES_TESTE[n]
        return ResultadoCartao(ok, msg, n[-4:])
    return ResultadoCartao(False, "Este não é um cartão de teste. Use um dos números listados na página.", n[-4:])


def codigo_pix(numero):
    """Código 'copia e cola' de exemplo (NÃO funciona em nenhum banco)."""
    return (f"00020126DEMO-SIMULADO-NAO-PAGAR0014BR.GOV.BCB.PIX0136{numero.lower()}-demo"
            f"5204000053039865802BR5909TRILHA-CO6009SAO-PAULO62070503***6304TEST")


def linha_boleto(numero):
    h = hashlib.sha256(numero.encode()).hexdigest()
    d = "".join(str(int(c, 16) % 10) for c in h[:47])
    return f"{d[0:5]}.{d[5:10]} {d[10:15]}.{d[15:21]} {d[21:26]}.{d[26:32]} {d[32]} {d[33:47]}"


def qr_exemplo_svg(semente, lado=29):
    """Desenha um padrão parecido com QR (finder patterns + módulos pseudoaleatórios).
    É apenas ilustrativo: não codifica dado algum e não é legível por leitores."""
    rng = random.Random(semente)
    m = [[rng.random() < 0.5 for _ in range(lado)] for _ in range(lado)]

    def finder(x0, y0):
        for y in range(-1, 8):
            for x in range(-1, 8):
                xx, yy = x0 + x, y0 + y
                if 0 <= xx < lado and 0 <= yy < lado:
                    borda = x in (0, 6) or y in (0, 6)
                    centro = 2 <= x <= 4 and 2 <= y <= 4
                    m[yy][xx] = (0 <= x <= 6 and 0 <= y <= 6) and (borda or centro)

    finder(0, 0)
    finder(lado - 7, 0)
    finder(0, lado - 7)
    q = 2
    t = (lado + 2 * q)
    rects = "".join(
        f'<rect x="{x+q}" y="{y+q}" width="1" height="1"/>'
        for y in range(lado) for x in range(lado) if m[y][x]
    )
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {t} {t}" role="img" '
            f'aria-label="QR de exemplo, não funcional" shape-rendering="crispEdges">'
            f'<rect width="{t}" height="{t}" fill="#fff"/><g fill="#111">{rects}</g></svg>')
