"""Frete SIMULADO por CEP. Tabela fictícia por região (1º dígito do CEP)."""
import re
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings

# dígito -> (região, base econômico, prazo econômico, base expresso, prazo expresso)
REGIOES = {
    "0": ("Sudeste (Grande SP)", "14.90", 3, "24.90", 1),
    "1": ("Sudeste (interior SP)", "16.90", 4, "27.90", 2),
    "2": ("Sudeste (RJ/ES)", "19.90", 5, "32.90", 2),
    "3": ("Sudeste (MG)", "19.90", 5, "32.90", 2),
    "4": ("Nordeste (BA/SE)", "27.90", 8, "44.90", 4),
    "5": ("Nordeste", "29.90", 9, "47.90", 5),
    "6": ("Norte/Nordeste", "34.90", 11, "54.90", 6),
    "7": ("Centro-Oeste", "26.90", 8, "42.90", 4),
    "8": ("Sul (PR/SC)", "21.90", 6, "35.90", 3),
    "9": ("Sul (RS)", "23.90", 7, "38.90", 3),
}
POR_ITEM_EXTRA = Decimal("2.50")


@dataclass
class OpcaoFrete:
    codigo: str
    nome: str
    valor: Decimal
    prazo: int
    regiao: str
    gratis_por_valor: bool = False


def limpar_cep(cep):
    return re.sub(r"\D", "", cep or "")


def cep_valido(cep):
    c = limpar_cep(cep)
    return len(c) == 8 and c != "00000000"


def calcular(cep, subtotal, quantidade):
    """Lista de opções de frete; ValueError se o CEP for inválido."""
    c = limpar_cep(cep)
    if not cep_valido(c):
        raise ValueError("Informe um CEP válido com 8 números.")
    regiao, b_eco, p_eco, b_exp, p_exp = REGIOES[c[0]]
    extra = POR_ITEM_EXTRA * max(quantidade - 1, 0)
    eco = Decimal(b_eco) + extra
    exp = Decimal(b_exp) + extra
    gratis = Decimal(subtotal) >= Decimal(settings.FRETE_GRATIS_ACIMA) and Decimal(subtotal) > 0
    opcoes = [
        OpcaoFrete("economico", "Econômico", Decimal("0.00") if gratis else eco, p_eco, regiao, gratis),
        OpcaoFrete("expresso", "Expresso", exp, p_exp, regiao),
    ]
    return opcoes


def opcao_por_codigo(cep, subtotal, quantidade, codigo):
    for o in calcular(cep, subtotal, quantidade):
        if o.codigo == codigo:
            return o
    raise ValueError("Opção de frete inválida.")
