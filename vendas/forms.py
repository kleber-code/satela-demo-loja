import re

from django import forms

from . import frete as frete_mod

UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()


class DadosForm(forms.Form):
    nome = forms.CharField(label="Nome completo", max_length=100)
    email = forms.EmailField(label="E-mail")
    telefone = forms.CharField(label="Telefone (opcional)", max_length=20, required=False)

    def clean_telefone(self):
        t = self.cleaned_data.get("telefone", "")
        if t and not re.fullmatch(r"[\d\s()+-]{8,20}", t):
            raise forms.ValidationError("Telefone inválido.")
        return t


class EnderecoForm(forms.Form):
    destinatario = forms.CharField(label="Quem recebe", max_length=100)
    cep = forms.CharField(label="CEP", max_length=9)
    logradouro = forms.CharField(label="Rua / avenida", max_length=150)
    numero = forms.CharField(label="Número", max_length=10)
    complemento = forms.CharField(label="Complemento", max_length=60, required=False)
    bairro = forms.CharField(label="Bairro", max_length=80)
    cidade = forms.CharField(label="Cidade", max_length=80)
    uf = forms.ChoiceField(label="UF", choices=[(u, u) for u in UFS])

    def clean_cep(self):
        c = frete_mod.limpar_cep(self.cleaned_data["cep"])
        if not frete_mod.cep_valido(c):
            raise forms.ValidationError("CEP inválido: use 8 números.")
        return c

    def clean_uf(self):
        return self.cleaned_data["uf"].upper()


class EntregaForm(EnderecoForm):
    frete = forms.ChoiceField(label="Entrega", choices=[("economico", "Econômico"), ("expresso", "Expresso")],
                              widget=forms.RadioSelect)
    salvar = forms.BooleanField(label="Salvar este endereço na minha conta", required=False)


class PagamentoForm(forms.Form):
    metodo = forms.ChoiceField(choices=[("cartao", "Cartão"), ("pix", "Pix"), ("boleto", "Boleto")], widget=forms.RadioSelect)
    cartao_numero = forms.CharField(required=False, max_length=23)
    cartao_nome = forms.CharField(required=False, max_length=60)
    cartao_validade = forms.CharField(required=False, max_length=5)
    cartao_cvv = forms.CharField(required=False, max_length=4)
