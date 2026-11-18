from django import forms
from django.forms import inlineformset_factory

from catalogo.models import Produto, Variacao
from vendas.models import Cupom


class ProdutoForm(forms.ModelForm):
    class Meta:
        model = Produto
        fields = ["nome", "categoria", "colecoes", "resumo", "descricao", "preco", "preco_promocional",
                  "forma", "cor_base", "imagem", "ativo", "destaque", "novo"]
        widgets = {
            "descricao": forms.Textarea(attrs={"rows": 5}),
            "cor_base": forms.TextInput(attrs={"type": "color"}),
            "colecoes": forms.CheckboxSelectMultiple,
        }

    def clean_imagem(self):
        img = self.cleaned_data.get("imagem")
        if img and hasattr(img, "content_type") and img.content_type not in ("image/png", "image/jpeg", "image/webp"):
            raise forms.ValidationError("Envie PNG, JPG ou WEBP.")
        return img


class VariacaoForm(forms.ModelForm):
    class Meta:
        model = Variacao
        fields = ["sku", "cor", "cor_hex", "tamanho", "estoque", "ativa"]
        widgets = {"cor_hex": forms.TextInput(attrs={"type": "color"})}


VariacaoFormSet = inlineformset_factory(Produto, Variacao, form=VariacaoForm, extra=2, can_delete=True)


class CupomForm(forms.ModelForm):
    class Meta:
        model = Cupom
        fields = ["codigo", "descricao", "tipo", "valor", "minimo", "inicio", "fim", "limite_usos", "ativo"]
        widgets = {
            "inicio": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "fim": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }

    def clean(self):
        d = super().clean()
        if d.get("tipo") == "percentual" and d.get("valor") is not None and not (0 < d["valor"] <= 100):
            self.add_error("valor", "Percentual deve estar entre 0 e 100.")
        if d.get("tipo") == "fixo" and d.get("valor") is not None and d["valor"] <= 0:
            self.add_error("valor", "Informe um valor maior que zero.")
        return d
