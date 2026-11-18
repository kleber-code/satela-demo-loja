from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from .models import Endereco

User = get_user_model()


class CadastroForm(forms.Form):
    nome = forms.CharField(label="Nome", max_length=60)
    email = forms.EmailField(label="E-mail")
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput, min_length=8)

    def clean_email(self):
        e = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(username=e).exists():
            raise forms.ValidationError("Já existe uma conta com este e-mail.")
        return e

    def clean(self):
        d = super().clean()
        if d.get("senha"):
            try:
                validate_password(d["senha"])
            except forms.ValidationError as e:
                self.add_error("senha", e)
        return d


class LoginForm(forms.Form):
    email = forms.EmailField(label="E-mail")
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput)


class EnderecoModelForm(forms.ModelForm):
    cep = forms.CharField(label="CEP", max_length=9)

    class Meta:
        model = Endereco
        fields = ["apelido", "destinatario", "cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf", "padrao"]

    def clean_cep(self):
        from vendas.frete import cep_valido, limpar_cep
        c = limpar_cep(self.cleaned_data["cep"])
        if not cep_valido(c):
            raise forms.ValidationError("CEP inválido: use 8 números.")
        return c

    def clean_uf(self):
        return self.cleaned_data["uf"].strip().upper()[:2]
