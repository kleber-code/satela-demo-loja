from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Avg, Count, Q, Sum
from django.urls import reverse
from django.utils.text import slugify

FORMAS = [
    ("camiseta", "Camiseta"), ("moletom", "Moletom / jaqueta"), ("calca", "Calça / bermuda"),
    ("tenis", "Tênis"), ("mochila", "Mochila / bolsa"), ("bone", "Boné"),
    ("garrafa", "Garrafa / caneca"), ("relogio", "Relógio"),
]


def validar_imagem(arquivo):
    if arquivo.size > settings.UPLOAD_IMAGEM_MAX_BYTES:
        raise ValidationError("A imagem deve ter no máximo 2 MB.")


def slug_unico(modelo, base, pk=None):
    base = slugify(base)[:80] or "item"
    slug, n = base, 2
    while modelo.objects.filter(slug=slug).exclude(pk=pk).exists():
        slug = f"{base}-{n}"
        n += 1
    return slug


class Categoria(models.Model):
    nome = models.CharField(max_length=80)
    slug = models.SlugField(unique=True, blank=True)
    descricao = models.CharField(max_length=200, blank=True)
    forma = models.CharField(max_length=20, choices=FORMAS, default="camiseta")
    ordem = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordem", "nome"]

    def __str__(self):
        return self.nome

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = slug_unico(Categoria, self.nome, self.pk)
        super().save(*a, **kw)

    def get_absolute_url(self):
        return reverse("catalogo:categoria", args=[self.slug])


class Colecao(models.Model):
    nome = models.CharField(max_length=80)
    slug = models.SlugField(unique=True, blank=True)
    subtitulo = models.CharField(max_length=160, blank=True)
    cor_a = models.CharField(max_length=7, default="#1b7a55")
    cor_b = models.CharField(max_length=7, default="#0f3d2b")
    ativa = models.BooleanField(default=True)
    ordem = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["ordem", "nome"]
        verbose_name = "coleção"
        verbose_name_plural = "coleções"

    def __str__(self):
        return self.nome

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = slug_unico(Colecao, self.nome, self.pk)
        super().save(*a, **kw)

    def get_absolute_url(self):
        return reverse("catalogo:colecao", args=[self.slug])


class ProdutoQuerySet(models.QuerySet):
    def ativos(self):
        return self.filter(ativo=True)

    def com_metricas(self):
        return self.annotate(
            estoque_total=Sum("variacoes__estoque", filter=Q(variacoes__ativa=True), default=0),
            nota_media=Avg("avaliacoes__nota", filter=Q(avaliacoes__status="aprovada")),
            qtd_avaliacoes=Count("avaliacoes", filter=Q(avaliacoes__status="aprovada"), distinct=True),
        )


class Produto(models.Model):
    nome = models.CharField(max_length=120)
    slug = models.SlugField(unique=True, blank=True, max_length=100)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="produtos")
    colecoes = models.ManyToManyField(Colecao, blank=True, related_name="produtos")
    resumo = models.CharField(max_length=200, blank=True)
    descricao = models.TextField(blank=True)
    preco = models.DecimalField("preço", max_digits=10, decimal_places=2)
    preco_promocional = models.DecimalField("preço promocional", max_digits=10, decimal_places=2, null=True, blank=True)
    forma = models.CharField("ilustração", max_length=20, choices=FORMAS, default="camiseta")
    cor_base = models.CharField("cor da ilustração", max_length=7, default="#1b7a55")
    imagem = models.ImageField("imagem (opcional)", upload_to="produtos/", blank=True, validators=[validar_imagem])
    ativo = models.BooleanField(default=True)
    destaque = models.BooleanField("destaque na home", default=False)
    novo = models.BooleanField("lançamento", default=False)
    criado = models.DateTimeField(auto_now_add=True)

    objects = ProdutoQuerySet.as_manager()

    class Meta:
        ordering = ["-criado", "nome"]

    def __str__(self):
        return self.nome

    def clean(self):
        if self.preco_promocional is not None and self.preco is not None and self.preco_promocional >= self.preco:
            raise ValidationError({"preco_promocional": "O preço promocional deve ser menor que o preço."})

    def save(self, *a, **kw):
        if not self.slug:
            self.slug = slug_unico(Produto, self.nome, self.pk)
        super().save(*a, **kw)

    def get_absolute_url(self):
        return reverse("catalogo:produto", args=[self.slug])

    @property
    def preco_final(self):
        return self.preco_promocional if self.preco_promocional else self.preco

    @property
    def em_promocao(self):
        return bool(self.preco_promocional) and self.preco_promocional < self.preco

    @property
    def desconto_pct(self):
        if not self.em_promocao:
            return 0
        return int(((self.preco - self.preco_promocional) / self.preco * 100).quantize(Decimal("1")))

    @property
    def parcela(self):
        return (self.preco_final / 6).quantize(Decimal("0.01"))

    def url_imagem(self, idx=0, cor=None):
        if self.imagem and idx == 0 and not cor:
            return self.imagem.url
        base = reverse("catalogo:imagem", args=[self.slug])
        q = f"?i={idx}"
        if cor:
            q += f"&c={cor.lstrip('#')}"
        return base + q

    @property
    def imagem_principal(self):
        return self.url_imagem(0)

    def galeria(self):
        return [self.url_imagem(i) for i in range(4)]


class Variacao(models.Model):
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, related_name="variacoes")
    sku = models.CharField(max_length=40, unique=True)
    tamanho = models.CharField(max_length=12, blank=True)
    cor = models.CharField(max_length=40, blank=True)
    cor_hex = models.CharField(max_length=7, blank=True, default="#888888")
    estoque = models.PositiveIntegerField(default=0)
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ["cor", "id"]
        unique_together = [("produto", "tamanho", "cor")]
        verbose_name = "variação"
        verbose_name_plural = "variações"

    def __str__(self):
        return f"{self.produto.nome} - {self.descricao}"

    @property
    def descricao(self):
        partes = [p for p in (self.cor, self.tamanho) if p]
        return " / ".join(partes) or "Único"

    @property
    def disponivel(self):
        return self.ativa and self.estoque > 0

    @property
    def estoque_baixo(self):
        return 0 < self.estoque <= 3


class Avaliacao(models.Model):
    STATUS = [("pendente", "Pendente"), ("aprovada", "Aprovada"), ("rejeitada", "Rejeitada")]
    produto = models.ForeignKey(Produto, on_delete=models.CASCADE, related_name="avaliacoes")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    nome = models.CharField(max_length=60)
    nota = models.PositiveSmallIntegerField(choices=[(i, f"{i} estrelas") for i in range(1, 6)])
    titulo = models.CharField(max_length=80)
    texto = models.TextField(max_length=1000)
    status = models.CharField(max_length=10, choices=STATUS, default="pendente")
    criado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado"]
        verbose_name = "avaliação"
        verbose_name_plural = "avaliações"

    def __str__(self):
        return f"{self.produto} - {self.nota}★"
