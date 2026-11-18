from django.db import models


class EmailSimulado(models.Model):
    """E-mail 'enviado' pela loja de demonstração. Nada sai de verdade."""

    para = models.EmailField()
    assunto = models.CharField(max_length=200)
    corpo = models.TextField()
    criado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-criado", "-id"]
        verbose_name = "e-mail simulado"
        verbose_name_plural = "e-mails simulados"

    def __str__(self):
        return f"{self.assunto} -> {self.para}"
