from django.core.mail.backends.base import BaseEmailBackend

from .models import EmailSimulado


class DemoEmailBackend(BaseEmailBackend):
    """Grava as mensagens no banco, para a página 'caixa de e-mails da demo'."""

    def send_messages(self, email_messages):
        n = 0
        for m in email_messages:
            for destino in m.to:
                EmailSimulado.objects.create(para=destino, assunto=m.subject[:200], corpo=m.body)
                n += 1
        return n
