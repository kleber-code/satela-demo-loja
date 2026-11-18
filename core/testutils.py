from decimal import Decimal

from catalogo.models import Categoria, Produto, Variacao


def criar_produto(nome="Camiseta Teste", preco="100.00", estoque=5, promo=None, tamanhos=("M",), cores=(("Verde", "#2f6b4f"),)):
    cat, _ = Categoria.objects.get_or_create(nome="Camisetas", defaults={"forma": "camiseta"})
    p = Produto.objects.create(nome=nome, categoria=cat, preco=Decimal(preco),
                               preco_promocional=Decimal(promo) if promo else None, forma="camiseta")
    vs = []
    for cor, hexa in cores:
        for t in tamanhos:
            vs.append(Variacao.objects.create(produto=p, sku=f"{p.slug}-{cor}-{t}"[:40], cor=cor, cor_hex=hexa, tamanho=t, estoque=estoque))
    return p, vs


DADOS_CLIENTE = {"nome": "Cliente Teste", "email": "cliente@exemplo.test", "telefone": ""}
ENDERECO = {"destinatario": "Cliente Teste", "cep": "01310100", "logradouro": "Rua Exemplo", "numero": "10",
            "complemento": "", "bairro": "Centro", "cidade": "São Paulo", "uf": "SP"}
CARTAO_OK = {"numero": "4242 4242 4242 4242", "validade": "12/30", "cvv": "123", "nome": "TESTE"}
