from django.conf import settings
from django.db import models


class Endereco(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enderecos")
    apelido = models.CharField(max_length=40, default="Casa")
    destinatario = models.CharField(max_length=100)
    cep = models.CharField(max_length=8)
    logradouro = models.CharField(max_length=150)
    numero = models.CharField(max_length=10)
    complemento = models.CharField(max_length=60, blank=True)
    bairro = models.CharField(max_length=80)
    cidade = models.CharField(max_length=80)
    uf = models.CharField(max_length=2)
    padrao = models.BooleanField("endereço padrão", default=False)

    class Meta:
        ordering = ["-padrao", "id"]

    def __str__(self):
        return f"{self.apelido}: {self.logradouro}, {self.numero}"

    @property
    def cep_formatado(self):
        return f"{self.cep[:5]}-{self.cep[5:]}" if len(self.cep) == 8 else self.cep

    def save(self, *a, **kw):
        super().save(*a, **kw)
        if self.padrao:
            Endereco.objects.filter(usuario=self.usuario).exclude(pk=self.pk).update(padrao=False)
