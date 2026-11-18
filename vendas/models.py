import secrets
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

D0 = Decimal("0.00")


class Cupom(models.Model):
    TIPOS = [("percentual", "Percentual (%)"), ("fixo", "Valor fixo (R$)"), ("frete", "Frete grátis")]
    codigo = models.CharField(max_length=30, unique=True)
    descricao = models.CharField(max_length=120, blank=True)
    tipo = models.CharField(max_length=12, choices=TIPOS, default="percentual")
    valor = models.DecimalField(max_digits=8, decimal_places=2, default=D0, help_text="% ou R$ (ignorado no frete grátis)")
    minimo = models.DecimalField("pedido mínimo", max_digits=8, decimal_places=2, default=D0)
    inicio = models.DateTimeField(null=True, blank=True)
    fim = models.DateTimeField(null=True, blank=True)
    limite_usos = models.PositiveIntegerField(null=True, blank=True)
    usos = models.PositiveIntegerField(default=0)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.codigo

    def save(self, *a, **kw):
        self.codigo = self.codigo.strip().upper()
        super().save(*a, **kw)

    def validar(self, subtotal, agora=None):
        agora = agora or timezone.now()
        if not self.ativo:
            raise ValidationError("Este cupom não está ativo.")
        if self.inicio and agora < self.inicio:
            raise ValidationError("Este cupom ainda não começou a valer.")
        if self.fim and agora > self.fim:
            raise ValidationError("Este cupom expirou.")
        if self.limite_usos is not None and self.usos >= self.limite_usos:
            raise ValidationError("Este cupom atingiu o limite de usos.")
        if subtotal < self.minimo:
            from core.templatetags.loja_tags import formatar_brl
            raise ValidationError(f"Pedido mínimo de {formatar_brl(self.minimo)} para este cupom.")

    def calcular(self, subtotal):
        """Devolve (desconto, frete_gratis)."""
        if self.tipo == "percentual":
            d = (subtotal * self.valor / 100).quantize(Decimal("0.01"))
            return min(d, subtotal), False
        if self.tipo == "fixo":
            return min(self.valor, subtotal), False
        return D0, True

    @property
    def resumo(self):
        if self.tipo == "percentual":
            return f"{self.valor.normalize():f}% de desconto"
        if self.tipo == "fixo":
            from core.templatetags.loja_tags import formatar_brl
            return f"{formatar_brl(self.valor)} de desconto"
        return "Frete grátis"


def gerar_numero():
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "TC-" + "".join(secrets.choice(alfabeto) for _ in range(7))


class Pedido(models.Model):
    AGUARDANDO, PAGO, SEPARANDO, ENVIADO, ENTREGUE, CANCELADO = (
        "aguardando", "pago", "separando", "enviado", "entregue", "cancelado")
    STATUS = [
        (AGUARDANDO, "Aguardando pagamento"), (PAGO, "Pagamento confirmado"), (SEPARANDO, "Em separação"),
        (ENVIADO, "Enviado"), (ENTREGUE, "Entregue"), (CANCELADO, "Cancelado"),
    ]
    FLUXO = [AGUARDANDO, PAGO, SEPARANDO, ENVIADO, ENTREGUE]
    METODOS = [("cartao", "Cartão de crédito (simulado)"), ("pix", "Pix (simulado)"), ("boleto", "Boleto (simulado)")]

    numero = models.CharField(max_length=12, unique=True, default=gerar_numero)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="pedidos")
    nome = models.CharField(max_length=100)
    email = models.EmailField()
    telefone = models.CharField(max_length=20, blank=True)
    # endereço (cópia no momento da compra)
    destinatario = models.CharField(max_length=100)
    cep = models.CharField(max_length=8)
    logradouro = models.CharField(max_length=150)
    numero_end = models.CharField(max_length=10)
    complemento = models.CharField(max_length=60, blank=True)
    bairro = models.CharField(max_length=80)
    cidade = models.CharField(max_length=80)
    uf = models.CharField(max_length=2)

    frete_nome = models.CharField(max_length=40, blank=True)
    frete_prazo = models.PositiveSmallIntegerField(default=0)
    frete_valor = models.DecimalField(max_digits=10, decimal_places=2, default=D0)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=D0)
    desconto = models.DecimalField(max_digits=10, decimal_places=2, default=D0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=D0)
    cupom = models.ForeignKey(Cupom, null=True, blank=True, on_delete=models.SET_NULL)
    cupom_codigo = models.CharField(max_length=30, blank=True)

    metodo = models.CharField(max_length=10, choices=METODOS)
    cartao_final = models.CharField(max_length=4, blank=True)
    pix_codigo = models.TextField(blank=True)
    boleto_linha = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default=AGUARDANDO)
    estoque_devolvido = models.BooleanField(default=False)
    demo_seed = models.BooleanField(default=False)
    criado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-criado", "-id"]

    def __str__(self):
        return self.numero

    @property
    def cep_formatado(self):
        return f"{self.cep[:5]}-{self.cep[5:]}"

    @property
    def cancelavel(self):
        return self.status in (self.AGUARDANDO, self.PAGO, self.SEPARANDO)

    @property
    def qtd_itens(self):
        return sum(i.quantidade for i in self.itens.all())

    def linha_do_tempo(self):
        """Etapas do fluxo com estado (feito/atual/pendente) + data quando houver."""
        eventos = {}
        for e in self.eventos.all():
            eventos.setdefault(e.status, e)
        if self.status == self.CANCELADO:
            etapas = [self.AGUARDANDO] + [s for s in self.FLUXO[1:] if s in eventos] + [self.CANCELADO]
            etapas = list(dict.fromkeys(etapas))
            idx_atual = len(etapas) - 1
        else:
            etapas = self.FLUXO
            idx_atual = etapas.index(self.status)
        nomes = dict(self.STATUS)
        saida = []
        for i, s in enumerate(etapas):
            ev = eventos.get(s)
            saida.append({
                "status": s, "nome": nomes[s], "data": ev.criado if ev else None,
                "texto": ev.descricao if ev else "",
                "estado": ("cancelado" if s == self.CANCELADO else "atual" if i == idx_atual else "feito" if i < idx_atual else "pendente"),
            })
        return saida


class ItemPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="itens")
    variacao = models.ForeignKey("catalogo.Variacao", null=True, on_delete=models.SET_NULL, related_name="+")
    produto_nome = models.CharField(max_length=120)
    produto_slug = models.CharField(max_length=100, blank=True)
    variacao_desc = models.CharField(max_length=80, blank=True)
    cor_hex = models.CharField(max_length=7, blank=True)
    preco_unit = models.DecimalField(max_digits=10, decimal_places=2)
    quantidade = models.PositiveIntegerField()

    @property
    def subtotal(self):
        return self.preco_unit * self.quantidade

    def url_imagem(self):
        from django.urls import reverse
        q = f"?i=0&c={self.cor_hex.lstrip('#')}" if self.cor_hex else ""
        return reverse("catalogo:imagem", args=[self.produto_slug]) + q if self.produto_slug else ""


class EventoPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="eventos")
    status = models.CharField(max_length=12, choices=Pedido.STATUS)
    descricao = models.CharField(max_length=200, blank=True)
    criado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["criado", "id"]
