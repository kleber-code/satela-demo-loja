from dataclasses import dataclass, field
from decimal import Decimal

from django.core.exceptions import ValidationError

from catalogo.models import Variacao

from .models import D0, Cupom

MAX_POR_ITEM = 10


@dataclass
class Linha:
    variacao: Variacao
    quantidade: int
    aviso: str = ""

    @property
    def produto(self):
        return self.variacao.produto

    @property
    def preco_unit(self):
        return self.variacao.produto.preco_final

    @property
    def subtotal(self):
        return self.preco_unit * self.quantidade


@dataclass
class Totais:
    subtotal: Decimal = D0
    desconto: Decimal = D0
    frete: Decimal = D0
    frete_gratis_cupom: bool = False
    cupom: Cupom = None
    total: Decimal = D0
    erro_cupom: str = ""


class Carrinho:
    """Carrinho guardado na sessão: {id_variacao: quantidade}."""

    def __init__(self, request):
        self.session = request.session
        self.dados = self.session.get("carrinho", {})

    def _salvar(self):
        self.session["carrinho"] = self.dados
        self.session.modified = True

    @property
    def quantidade(self):
        return sum(self.dados.values()) if self.dados else 0

    def adicionar(self, variacao, qtd=1):
        k = str(variacao.id)
        atual = self.dados.get(k, 0)
        novo = min(atual + qtd, MAX_POR_ITEM, variacao.estoque)
        if novo <= 0:
            raise ValidationError("Sem estoque para esta variação.")
        self.dados[k] = novo
        self._salvar()
        return novo - atual

    def definir(self, variacao_id, qtd):
        k = str(variacao_id)
        if qtd <= 0:
            self.dados.pop(k, None)
        elif k in self.dados:
            self.dados[k] = min(qtd, MAX_POR_ITEM)
        self._salvar()

    def remover(self, variacao_id):
        self.dados.pop(str(variacao_id), None)
        self._salvar()

    def limpar(self):
        for k in ("carrinho", "cupom", "frete", "checkout"):
            self.session.pop(k, None)
        self.dados = {}
        self.session.modified = True

    def linhas(self):
        if not self.dados:
            return []
        ids = [int(k) for k in self.dados]
        vs = {v.id: v for v in Variacao.objects.filter(id__in=ids).select_related("produto")}
        linhas = []
        for k, q in self.dados.items():
            v = vs.get(int(k))
            if not v or not v.ativa or not v.produto.ativo:
                continue
            aviso = ""
            if v.estoque <= 0:
                aviso = "Esgotado: remova este item para continuar."
            elif q > v.estoque:
                aviso = f"Só há {v.estoque} em estoque."
            linhas.append(Linha(v, q, aviso))
        return linhas

    @property
    def tem_problema(self):
        return any(l.aviso for l in self.linhas())

    def subtotal(self, linhas=None):
        return sum((l.subtotal for l in (linhas if linhas is not None else self.linhas())), D0)

    # cupom ---------------------------------------------------------------
    @property
    def codigo_cupom(self):
        return self.session.get("cupom", "")

    def aplicar_cupom(self, codigo):
        codigo = (codigo or "").strip().upper()
        try:
            cupom = Cupom.objects.get(codigo=codigo)
        except Cupom.DoesNotExist:
            raise ValidationError("Cupom não encontrado.")
        cupom.validar(self.subtotal())
        self.session["cupom"] = cupom.codigo
        return cupom

    def remover_cupom(self):
        self.session.pop("cupom", None)

    def totais(self, frete=D0, linhas=None):
        linhas = linhas if linhas is not None else self.linhas()
        t = Totais(subtotal=self.subtotal(linhas))
        cod = self.codigo_cupom
        if cod:
            try:
                cupom = Cupom.objects.get(codigo=cod)
                cupom.validar(t.subtotal)
                t.cupom = cupom
                t.desconto, t.frete_gratis_cupom = cupom.calcular(t.subtotal)
            except (Cupom.DoesNotExist, ValidationError) as e:
                t.erro_cupom = e.messages[0] if hasattr(e, "messages") else "Cupom inválido."
                self.remover_cupom()
        t.frete = D0 if t.frete_gratis_cupom else frete
        t.total = max(t.subtotal - t.desconto + t.frete, D0)
        return t
