"""Dados fictícios ricos para a loja de demonstração. Idempotente; --reset recria tudo."""
import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from catalogo.models import Avaliacao, Categoria, Colecao, Produto, Variacao
from contas.models import Endereco
from core.models import EmailSimulado
from vendas import frete as frete_mod
from vendas import pagamentos
from vendas.models import D0, Cupom, EventoPedido, ItemPedido, Pedido

User = get_user_model()

CORES = {
    "Verde Floresta": "#2f6b4f", "Areia": "#d9c7a3", "Grafite": "#3a4147", "Azul Noite": "#23395d",
    "Terracota": "#b5573a", "Mostarda": "#d1a02e", "Off-white": "#ece8dc", "Preto": "#1d1f21",
    "Oliva": "#6b7a3a", "Azul Glacial": "#7fb2c9", "Vinho": "#6e2a3a", "Cinza": "#8a9099",
}
ROUPA = ["P", "M", "G", "GG"]
CALC = ["38", "39", "40", "41", "42", "43"]

CATEGORIAS = [
    ("Camisetas", "camiseta", "Leves, respiráveis e com cara de fim de semana."),
    ("Agasalhos", "moletom", "Moletons e jaquetas para o frio da serra ou da cidade."),
    ("Calças e bermudas", "calca", "Resistentes, confortáveis e prontas para o movimento."),
    ("Calçados", "tenis", "Tênis e botas para trilha, corrida e dia a dia."),
    ("Mochilas e bolsas", "mochila", "Carregue o essencial com organização."),
    ("Acessórios", "bone", "Bonés, garrafas e relógios para completar o kit."),
]
COLECOES = [
    ("Trilha de Outono", "Tons terrosos e camadas para as manhãs frias.", "#b5573a", "#4a2418"),
    ("Essenciais Urbanos", "Peças versáteis que vão do metrô ao mirante.", "#1b7a55", "#0c3a29"),
    ("Expedição 2026", "Lançamentos pensados para longas jornadas.", "#23395d", "#0f1b30"),
]
# (nome, categoria, forma, preço, promo, cores, tamanhos, resumo, coleções(idx), destaque, novo)
PRODUTOS = [
    ("Camiseta Algodão Orgânico Básica", 0, "camiseta", "79.90", None, ["Off-white", "Verde Floresta", "Grafite", "Areia"], ROUPA, "Algodão orgânico macio, caimento reto.", [1], True, False),
    ("Camiseta Dry-Fit Trilha", 0, "camiseta", "99.90", None, ["Azul Noite", "Oliva", "Preto"], ROUPA, "Secagem rápida e proteção contra odores.", [2], True, True),
    ("Camiseta Estampa Serra", 0, "camiseta", "89.90", None, ["Areia", "Terracota", "Off-white"], ROUPA, "Estampa autoral inspirada nas serras do Sudeste.", [0], False, False),
    ("Camiseta Manga Longa UV50", 0, "camiseta", "119.90", None, ["Azul Glacial", "Cinza", "Verde Floresta"], ROUPA, "Proteção solar UPF 50+ para longas caminhadas.", [2], False, True),
    ("Camiseta Henley Linho", 0, "camiseta", "129.90", "109.90", ["Areia", "Off-white", "Oliva"], ROUPA, "Mistura de linho e algodão, fresca e elegante.", [1], True, False),
    ("Regata Corrida Leve", 0, "camiseta", "69.90", None, ["Mostarda", "Preto", "Azul Glacial"], ROUPA, "Tecido vazado para treinos no calor.", [], False, False),
    ("Camiseta Pocket Essencial", 0, "camiseta", "84.90", None, ["Cinza", "Terracota", "Verde Floresta"], ROUPA, "Bolso frontal discreto, acabamento reforçado.", [1], False, False),
    ("Camiseta Térmica Merino", 0, "camiseta", "189.90", None, ["Grafite", "Vinho"], ROUPA, "Lã merino ultrafina: aquece sem pesar.", [0, 2], False, True),
    ("Moletom Canguru Mata Atlântica", 1, "moletom", "229.90", None, ["Verde Floresta", "Grafite", "Areia"], ROUPA, "Felpa macia por dentro, capuz forrado.", [0, 1], True, False),
    ("Jaqueta Corta-Vento Aurora", 1, "moletom", "349.90", "299.90", ["Azul Noite", "Mostarda", "Preto"], ROUPA, "Impermeável leve que cabe no bolso.", [2], True, False),
    ("Fleece Zíper Total", 1, "moletom", "259.90", None, ["Oliva", "Vinho", "Cinza"], ROUPA, "Fleece reciclado de alta densidade.", [0], False, False),
    ("Jaqueta Puffer Leve", 1, "moletom", "429.90", None, ["Preto", "Terracota"], ROUPA, "Enchimento sintético, quente mesmo molhada.", [0, 2], True, True),
    ("Moletom Careca Essencial", 1, "moletom", "199.90", None, ["Off-white", "Grafite", "Azul Noite"], ROUPA, "O básico que combina com tudo.", [1], False, False),
    ("Colete Térmico Expedição", 1, "moletom", "279.90", None, ["Oliva", "Preto"], ROUPA, "Camada extra sem restringir os braços.", [2], False, True),
    ("Calça Cargo Ripstop", 2, "calca", "249.90", None, ["Oliva", "Areia", "Preto"], ["38", "40", "42", "44"], "Tecido ripstop resistente a rasgos.", [0, 2], True, False),
    ("Calça Jogger Urbana", 2, "calca", "189.90", None, ["Grafite", "Azul Noite", "Cinza"], ["38", "40", "42", "44"], "Elastano para liberdade de movimento.", [1], False, False),
    ("Bermuda Trilha Secagem Rápida", 2, "calca", "139.90", None, ["Verde Floresta", "Mostarda", "Preto"], ["38", "40", "42", "44"], "Cintura ajustável e bolsos com zíper.", [2], False, False),
    ("Calça Softshell Inverno", 2, "calca", "299.90", "259.90", ["Preto", "Grafite"], ["38", "40", "42", "44"], "Corta o vento e repele chuva fina.", [0], False, False),
    ("Bermuda Cargo Algodão", 2, "calca", "149.90", None, ["Areia", "Oliva", "Terracota"], ["38", "40", "42", "44"], "Seis bolsos, algodão lavado.", [1], False, False),
    ("Legging Térmica Outdoor", 2, "calca", "159.90", None, ["Preto", "Vinho"], ROUPA, "Segunda pele para dias gelados.", [0], False, True),
    ("Tênis Trail Pantanal", 3, "tenis", "399.90", "349.90", ["Verde Floresta", "Terracota", "Grafite"], CALC, "Solado de tração agressiva para terrenos soltos.", [2], True, False),
    ("Tênis Urbano Cais", 3, "tenis", "299.90", None, ["Off-white", "Preto", "Azul Noite"], CALC, "Visual limpo e palmilha anatômica.", [1], True, False),
    ("Bota Caminhada Serra", 3, "tenis", "459.90", None, ["Terracota", "Preto"], CALC, "Cano médio e proteção para o tornozelo.", [0], False, False),
    ("Tênis Corrida Leve Alvorada", 3, "tenis", "349.90", None, ["Mostarda", "Azul Glacial", "Cinza"], CALC, "Amortecimento responsivo para longas distâncias.", [2], False, True),
    ("Sapatilha Camping Pé-Leve", 3, "tenis", "219.90", None, ["Oliva", "Grafite"], CALC, "Para o descanso depois da trilha.", [0], False, False),
    ("Tênis Casual Lona", 3, "tenis", "199.90", None, ["Off-white", "Verde Floresta", "Vinho"], CALC, "Lona resistente, sola de borracha vulcanizada.", [1], False, False),
    ("Mochila Trilha 30L", 4, "mochila", "329.90", None, ["Verde Floresta", "Preto", "Mostarda"], ["30L"], "Costas ventiladas e capa de chuva embutida.", [2], True, False),
    ("Mochila Urbana 20L", 4, "mochila", "219.90", None, ["Grafite", "Azul Noite", "Areia"], ["20L"], "Compartimento acolchoado para notebook.", [1], True, False),
    ("Mochila Day Hike 15L", 4, "mochila", "179.90", None, ["Terracota", "Oliva"], ["15L"], "Leve e compacta para passeios de um dia.", [0], False, False),
    ("Pochete Compacta", 4, "mochila", "89.90", None, ["Preto", "Areia", "Verde Floresta"], [""], "Zíper YKK-style e alça ajustável.", [1], False, False),
    ("Bolsa Transversal Utilitária", 4, "mochila", "129.90", None, ["Grafite", "Oliva"], [""], "Três bolsos, tecido hidrorrepelente.", [1], False, False),
    ("Mala Duffel Viagem 40L", 4, "mochila", "289.90", "249.90", ["Preto", "Azul Noite"], ["40L"], "Estrutura flexível e alças de mochila.", [2], False, False),
    ("Boné Aba Curva Logo", 5, "bone", "79.90", None, ["Verde Floresta", "Preto", "Off-white", "Areia"], [""], "Aba curva, ajuste traseiro.", [1], True, False),
    ("Boné Trucker Telado", 5, "bone", "69.90", None, ["Mostarda", "Azul Noite", "Cinza"], [""], "Tela traseira para ventilar.", [0], False, False),
    ("Chapéu Bucket Sol", 5, "bone", "89.90", None, ["Areia", "Oliva"], ["P/M", "G/GG"], "Aba larga com proteção UV.", [0, 2], False, True),
    ("Garrafa Térmica Inox 750ml", 5, "garrafa", "119.90", None, ["Verde Floresta", "Preto", "Terracota", "Azul Glacial"], [""], "Gelada por 24h, quente por 12h.", [1, 2], True, False),
    ("Garrafa Esportiva 500ml", 5, "garrafa", "49.90", None, ["Azul Glacial", "Mostarda", "Cinza"], [""], "Bico retrátil, livre de BPA.", [], False, False),
    ("Caneca Esmaltada Acampamento", 5, "garrafa", "54.90", None, ["Off-white", "Verde Floresta", "Vinho"], [""], "Esmalte resistente, borda de aço.", [0], False, False),
    ("Relógio Digital Expedição", 5, "relogio", "399.90", None, ["Preto", "Oliva"], [""], "Altímetro, bússola e 100 m de resistência à água (modelo fictício).", [2], True, True),
    ("Relógio Analógico Mirante", 5, "relogio", "459.90", "399.90", ["Grafite", "Verde Floresta"], [""], "Caixa em aço, vidro mineral (modelo fictício).", [1], False, False),
]
NOMES = ["Ana Lima", "Bruno Costa", "Carla Mendes", "Diego Alves", "Elisa Rocha", "Fábio Nunes", "Gabriela Prado", "Henrique Dias",
         "Isabela Freitas", "João Pedro Melo", "Karina Duarte", "Lucas Teixeira", "Mariana Campos", "Nicolas Ribeiro", "Olívia Barros"]
RUAS = ["Rua das Palmeiras", "Avenida Exemplo", "Rua Fictícia", "Travessa do Mirante", "Alameda dos Ipês", "Rua Demonstração"]
CIDADES = [("São Paulo", "SP", "0"), ("Campinas", "SP", "1"), ("Rio de Janeiro", "RJ", "2"), ("Belo Horizonte", "MG", "3"),
           ("Salvador", "BA", "4"), ("Recife", "PE", "5"), ("Goiânia", "GO", "7"), ("Curitiba", "PR", "8"), ("Porto Alegre", "RS", "9")]
TEXTOS = {
    5: [("Superou as expectativas", "Qualidade excelente, o acabamento é muito bom e chegou antes do prazo simulado."),
        ("Recomendo", "Uso toda semana e continua como novo. Vale cada centavo."),
        ("Perfeito para trilha", "Leve, confortável e resistente. Já fiz duas viagens com ele.")],
    4: [("Muito bom", "Gostei bastante. Só achei a cor um pouco diferente da foto."),
        ("Bom custo-benefício", "Cumpre o que promete, tamanho certo e boa costura.")],
    3: [("Ok", "Atende, mas esperava um material um pouco mais grosso."),
        ("Mediano", "Bonito, porém o tamanho veio um pouco justo.")],
    2: [("Poderia ser melhor", "A costura soltou depois de algumas lavagens.")],
}


class Command(BaseCommand):
    help = "Cria dados fictícios de demonstração (idempotente)."

    def add_arguments(self, p):
        p.add_argument("--reset", action="store_true", help="apaga catálogo, pedidos e clientes fictícios e recria tudo")
        p.add_argument("--se-vazio", action="store_true", help="só popula se ainda não houver produtos")

    def handle(self, *a, **o):
        self.garantir_admin()
        if o["se_vazio"] and Produto.objects.exists():
            self.stdout.write("Catálogo já existe; nada a fazer (--se-vazio).")
            return
        with transaction.atomic():
            if o["reset"]:
                self.resetar()
            self.catalogo()
            self.cupons()
            self.avaliacoes()
            self.pedidos()
        self.stdout.write(self.style.SUCCESS(
            f"Demo pronta: {Produto.objects.count()} produtos, {Variacao.objects.count()} variações, "
            f"{Pedido.objects.count()} pedidos, {Avaliacao.objects.count()} avaliações."))

    # ------------------------------------------------------------------
    def garantir_admin(self):
        senha = settings.DEMO_ADMIN_PASSWORD
        if not senha:
            return
        u, _ = User.objects.get_or_create(username="admin", defaults={"email": "admin@exemplo.test"})
        u.is_staff = u.is_superuser = True
        u.set_password(senha)
        u.save()
        self.stdout.write("Superusuário 'admin' garantido (DEMO_ADMIN_PASSWORD).")

    def resetar(self):
        Pedido.objects.all().delete()
        Cupom.objects.all().delete()
        Avaliacao.objects.all().delete()
        Produto.objects.all().delete()
        Categoria.objects.all().delete()
        Colecao.objects.all().delete()
        EmailSimulado.objects.all().delete()
        User.objects.filter(username__endswith="@exemplo.test").delete()

    def catalogo(self):
        rng = random.Random(2026)
        cats = []
        for i, (nome, forma, desc) in enumerate(CATEGORIAS):
            c, _ = Categoria.objects.update_or_create(slug=slugify(nome), defaults=dict(nome=nome, forma=forma, descricao=desc, ordem=i))
            cats.append(c)
        cols = []
        for i, (nome, sub, a, b) in enumerate(COLECOES):
            c, _ = Colecao.objects.update_or_create(slug=slugify(nome), defaults=dict(nome=nome, subtitulo=sub, cor_a=a, cor_b=b, ordem=i))
            cols.append(c)
        for n, (nome, ci, forma, preco, promo, cores, tams, resumo, cidx, dest, novo) in enumerate(PRODUTOS, 1):
            desc = (f"{resumo}\n\nA {nome} faz parte da linha {cats[ci].nome.lower()} da Trilha & Co., marca fictícia criada "
                    f"para esta demonstração. Desenvolvida com foco em conforto, durabilidade e visual sóbrio.\n\n"
                    f"Cuidados: lavar à mão ou no ciclo delicado, não usar alvejante, secar à sombra.")
            p, _ = Produto.objects.update_or_create(
                slug=slugify(nome), defaults=dict(
                    nome=nome, categoria=cats[ci], forma=forma, preco=Decimal(preco), resumo=resumo, descricao=desc,
                    preco_promocional=Decimal(promo) if promo else None, cor_base=CORES[cores[0]],
                    ativo=True, destaque=dest, novo=novo))
            p.colecoes.set([cols[i] for i in cidx])
            for cor in cores:
                for t in tams:
                    sku = f"TC{n:03d}-{slugify(cor)[:3].upper()}-{slugify(t).upper() or 'U'}"
                    est = rng.choice([0, 1, 2, 3, 5, 8, 12, 15, 20, 30])
                    if n == 8:  # produto totalmente esgotado, para mostrar o estado vazio
                        est = 0
                    Variacao.objects.get_or_create(
                        produto=p, tamanho=t, cor=cor, defaults=dict(sku=sku, cor_hex=CORES[cor], estoque=est))

    def cupons(self):
        agora = timezone.now()
        for cod, desc, tipo, val, minimo, fim, lim in [
            ("BEMVINDO10", "10% na primeira compra", "percentual", "10", "0", None, None),
            ("FRETEGRATIS", "Frete grátis em qualquer pedido", "frete", "0", "0", None, None),
            ("VERDE50", "R$ 50 de desconto acima de R$ 300", "fixo", "50", "300", None, None),
            ("EXPIRADO", "Cupom vencido (para testar a validação)", "percentual", "20", "0", agora - timedelta(days=5), None),
            ("ESGOTADO", "Cupom sem usos restantes (para testar a validação)", "percentual", "15", "0", None, 1),
        ]:
            c, novo = Cupom.objects.get_or_create(codigo=cod, defaults=dict(
                descricao=desc, tipo=tipo, valor=Decimal(val), minimo=Decimal(minimo), fim=fim, limite_usos=lim))
            if novo and cod == "ESGOTADO":
                c.usos = 1
                c.save(update_fields=["usos"])

    def avaliacoes(self):
        rng = random.Random(7)
        pesos = [5, 5, 5, 5, 4, 4, 4, 3, 2]
        for p in Produto.objects.all():
            if p.avaliacoes.exists():
                continue
            for _ in range(rng.randint(2, 6)):
                nota = rng.choice(pesos)
                tit, txt = rng.choice(TEXTOS[nota])
                a = Avaliacao.objects.create(produto=p, nome=rng.choice(NOMES), nota=nota, titulo=tit, texto=txt,
                                             status=rng.choices(["aprovada", "pendente", "rejeitada"], [90, 8, 2])[0])
                Avaliacao.objects.filter(pk=a.pk).update(criado=timezone.now() - timedelta(days=rng.randint(1, 120)))

    def pedidos(self):
        from core.views import obter_cliente_demo, obter_gerente_demo
        demo = obter_cliente_demo()
        obter_gerente_demo()
        if Pedido.objects.filter(demo_seed=True).exists():
            return
        rng = random.Random(99)
        clientes = []
        for i, nome in enumerate(NOMES):
            email = f"{slugify(nome).replace('-', '.')}@exemplo.test"
            u, novo = User.objects.get_or_create(username=email, defaults=dict(email=email, first_name=nome.split()[0], last_name=" ".join(nome.split()[1:])))
            if novo:
                u.set_unusable_password()
                u.save()
            clientes.append(u)
        clientes.append(demo)
        variacoes = list(Variacao.objects.select_related("produto").filter(produto__ativo=True))
        bem_vindo = Cupom.objects.filter(codigo="BEMVINDO10").first()
        agora = timezone.now()
        n_total = 72
        for k in range(n_total):
            # mais pedidos nos dias recentes
            dias = int(abs(rng.gauss(0, 24))) % 60
            criado = agora - timedelta(days=dias, hours=rng.randint(0, 20), minutes=rng.randint(0, 59))
            if k < 5:  # pedidos do cliente demo, de idades variadas
                cli, dias = demo, [1, 4, 9, 20, 0][k]
                criado = agora - timedelta(days=dias, hours=rng.randint(1, 6))
            else:
                cli = rng.choice(clientes)
            itens = []
            for v in rng.sample(variacoes, rng.randint(1, 3)):
                itens.append((v, rng.choice([1, 1, 1, 2])))
            cidade, uf, d = rng.choice(CIDADES)
            cep = f"{d}{rng.randint(1000000, 9999999)}"
            sub = sum((v.produto.preco_final * q for v, q in itens), D0)
            qtd = sum(q for _, q in itens)
            cod_frete = rng.choice(["economico", "economico", "expresso"])
            op = frete_mod.opcao_por_codigo(cep, sub, qtd, cod_frete)
            desc, cup = D0, None
            if bem_vindo and rng.random() < 0.18:
                cup = bem_vindo
                desc, _ = cup.calcular(sub)
            metodo = rng.choices(["cartao", "pix", "boleto"], [55, 35, 10])[0]
            idade = (agora - criado).days
            if k == 4:
                status = Pedido.AGUARDANDO
            elif k < 5:
                status = {0: Pedido.SEPARANDO, 1: Pedido.ENVIADO, 2: Pedido.ENTREGUE, 3: Pedido.ENTREGUE}[k]
            elif rng.random() < 0.07:
                status = Pedido.CANCELADO
            elif idade >= 10:
                status = Pedido.ENTREGUE
            elif idade >= 4:
                status = rng.choice([Pedido.ENVIADO, Pedido.ENTREGUE])
            elif idade >= 1:
                status = rng.choice([Pedido.SEPARANDO, Pedido.ENVIADO, Pedido.PAGO])
            else:
                status = rng.choice([Pedido.AGUARDANDO, Pedido.PAGO])
            if status == Pedido.AGUARDANDO and metodo == "cartao":
                metodo = "pix"
            nome_cli = f"{cli.first_name} {cli.last_name}".strip().replace(" (demo)", "")
            p = Pedido.objects.create(
                usuario=cli, nome=nome_cli, email=cli.email, destinatario=nome_cli, cep=cep,
                logradouro=rng.choice(RUAS), numero_end=str(rng.randint(1, 999)), bairro="Centro", cidade=cidade, uf=uf,
                frete_nome=op.nome, frete_prazo=op.prazo, frete_valor=op.valor, subtotal=sub, desconto=desc,
                total=max(sub - desc + op.valor, D0), cupom=cup, cupom_codigo=cup.codigo if cup else "",
                metodo=metodo, cartao_final="4242" if metodo == "cartao" else "", status=status,
                estoque_devolvido=status == Pedido.CANCELADO, demo_seed=True, criado=criado)
            if metodo == "pix":
                p.pix_codigo = pagamentos.codigo_pix(p.numero)
            elif metodo == "boleto":
                p.boleto_linha = pagamentos.linha_boleto(p.numero)
            p.save()
            for v, q in itens:
                ItemPedido.objects.create(pedido=p, variacao=v, produto_nome=v.produto.nome, produto_slug=v.produto.slug,
                                          variacao_desc=v.descricao, cor_hex=v.cor_hex, preco_unit=v.produto.preco_final, quantidade=q)
            # linha do tempo
            marcos = [(Pedido.AGUARDANDO, "Pedido realizado.", 0)]
            if status == Pedido.CANCELADO:
                marcos.append((Pedido.CANCELADO, "Cancelado a pedido do cliente.", 3))
            else:
                ordem = Pedido.FLUXO
                textos = {Pedido.PAGO: "Pagamento confirmado (simulado).", Pedido.SEPARANDO: "Pedido em separação.",
                          Pedido.ENVIADO: "Pedido enviado (simulado).", Pedido.ENTREGUE: "Pedido entregue (simulado)."}
                for i, s in enumerate(ordem[1: ordem.index(status) + 1], 1):
                    marcos.append((s, textos[s], i * 6 + 1))
            for s, txt, h in marcos:
                EventoPedido.objects.create(pedido=p, status=s, descricao=txt, criado=min(criado + timedelta(hours=h * 2), agora))
        if not EmailSimulado.objects.filter(para=demo.email).exists():
            EmailSimulado.objects.create(para=demo.email, assunto="Bem-vinda à Trilha & Co.",
                                         corpo="Olá, Marina! Sua conta de demonstração está pronta.\n\n-- loja de demonstração: nenhuma compra é real")
            ult = Pedido.objects.filter(usuario=demo).order_by("-criado").first()
            if ult:
                EmailSimulado.objects.create(para=demo.email, assunto=f"Pedido {ult.numero} recebido",
                                             corpo=f"Recebemos seu pedido {ult.numero}. Total: R$ {ult.total}.\n\n-- loja de demonstração: nenhuma compra é real")
        if not demo.enderecos.exists():
            Endereco.objects.create(usuario=demo, apelido="Casa", destinatario="Marina Souza", cep="01310100", logradouro="Avenida Exemplo",
                                    numero="100", bairro="Centro", cidade="São Paulo", uf="SP", padrao=True)
