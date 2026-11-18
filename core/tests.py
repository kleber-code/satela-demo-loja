from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from catalogo.models import Avaliacao, Produto
from core.testutils import criar_produto

User = get_user_model()


class SaudeEDemoTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_saude_sem_login(self):
        r = self.client.get("/saude/")
        self.assertEqual((r.status_code, r.content), (200, b"ok"))

    def test_robots_e_sitemap(self):
        criar_produto("Camiseta SEO")
        self.assertContains(self.client.get("/robots.txt"), "Sitemap:")
        r = self.client.get("/sitemap.xml")
        self.assertContains(r, "/produto/camiseta-seo/")

    def test_faixa_demo_aparece(self):
        self.assertContains(self.client.get("/"), "nenhuma compra é real")

    def test_atalhos_demo(self):
        r = self.client.post(reverse("demo_cliente"))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(User.objects.get(username="cliente.demo@exemplo.test").is_staff)
        self.client.logout()
        self.client.post(reverse("demo_painel"))
        u = User.objects.get(username="gerente.demo")
        self.assertTrue(u.is_staff and not u.is_superuser)
        self.assertEqual(self.client.get(reverse("painel:dashboard")).status_code, 200)

    @override_settings(DEMO_MODE=False)
    def test_atalhos_desligados_fora_do_demo(self):
        self.assertEqual(self.client.post(reverse("demo_cliente")).status_code, 404)
        self.assertEqual(self.client.post(reverse("demo_painel")).status_code, 404)
        self.assertNotContains(self.client.get("/"), "Entrar como cliente demo")

    def test_login_rate_limit(self):
        User.objects.create_user("a@exemplo.test", "a@exemplo.test", "senha-forte-123")
        for _ in range(8):
            self.client.post(reverse("contas:entrar"), {"email": "a@exemplo.test", "senha": "errada"})
        r = self.client.post(reverse("contas:entrar"), {"email": "a@exemplo.test", "senha": "senha-forte-123"})
        self.assertContains(r, "Muitas tentativas")

    def test_login_ok_e_next_seguro(self):
        User.objects.create_user("a@exemplo.test", "a@exemplo.test", "senha-forte-123")
        r = self.client.post(reverse("contas:entrar"), {"email": "a@exemplo.test", "senha": "senha-forte-123", "next": "https://evil.example/"})
        self.assertRedirects(r, reverse("contas:resumo"))

    def test_csrf_ativo(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(c.post(reverse("vendas:adicionar"), {"variacao": 1}).status_code, 403)

    @override_settings(EMAIL_BACKEND="core.email_backend.DemoEmailBackend")
    def test_cadastro_e_conta(self):
        r = self.client.post(reverse("contas:cadastro"), {"nome": "Ana", "email": "ana@exemplo.test", "senha": "uma-senha-boa-123"})
        self.assertRedirects(r, reverse("contas:resumo"))
        self.assertEqual(self.client.get(reverse("contas:pedidos")).status_code, 200)
        r = self.client.post(reverse("contas:endereco_novo"), {
            "apelido": "Casa", "destinatario": "Ana", "cep": "01310-100", "logradouro": "Rua X", "numero": "1",
            "bairro": "Centro", "cidade": "São Paulo", "uf": "sp"})
        self.assertRedirects(r, reverse("contas:enderecos"))
        self.assertContains(self.client.get(reverse("contas:enderecos")), "01310-100")
        self.assertContains(self.client.get(reverse("emails")), "Bem-vindo")


class SeedTests(TestCase):
    def test_seed_idempotente_e_reset(self):
        call_command("seed_demo", verbosity=0)
        n = (Produto.objects.count(), Avaliacao.objects.count())
        from vendas.models import Pedido
        pedidos = Pedido.objects.count()
        self.assertGreaterEqual(n[0], 40)
        call_command("seed_demo", verbosity=0)
        call_command("seed_demo", "--se-vazio", verbosity=0)
        self.assertEqual((Produto.objects.count(), Avaliacao.objects.count(), Pedido.objects.count()), (*n, pedidos))
        call_command("seed_demo", "--reset", verbosity=0)
        self.assertEqual(Produto.objects.count(), n[0])

    @override_settings(DEMO_ADMIN_PASSWORD="")
    def test_sem_senha_nao_cria_superusuario(self):
        call_command("seed_demo", verbosity=0)
        self.assertFalse(User.objects.filter(is_superuser=True).exists())

    @override_settings(DEMO_ADMIN_PASSWORD="uma-senha-de-teste-123")
    def test_com_senha_cria_superusuario(self):
        call_command("seed_demo", verbosity=0)
        u = User.objects.get(username="admin")
        self.assertTrue(u.is_superuser and u.check_password("uma-senha-de-teste-123"))
