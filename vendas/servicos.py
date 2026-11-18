"""Regras de negócio: reserva de estoque, criação, status e cancelamento de pedidos."""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.urls import reverse

from catalogo.models import Variacao
from core.templatetags.loja_tags import formatar_brl

from . import frete as frete_mod
from . import pagamentos
from .models import D0, Cupom, EventoPedido, ItemPedido, Pedido


class EstoqueInsuficiente(Exception):
    def __init__(self, problemas):
        self.problemas = problemas
        super().__init__("; ".join(problemas))


class PagamentoRecusado(Exception):
    pass


def reservar_estoque(itens):
    """Trava as variações (SELECT ... FOR UPDATE, em ordem de id) e baixa o estoque.

    Deve ser chamada dentro de transaction.atomic(). `itens` = [(variacao_id, qtd)].
    Devolve {id: Variacao} já travadas e com o estoque atualizado."""
    qtds = {}
    for vid, q in itens:
        qtds[vid] = qtds.get(vid, 0) + q
    travadas = {
        v.id: v
        for v in Variacao.objects.select_for_update(of=("self",)).select_related("produto")
        .filter(id__in=qtds.keys()).order_by("id")
    }
    problemas = []
    for vid, q in qtds.items():
        v = travadas.get(vid)
        if not v or not v.ativa or not v.produto.ativo:
            problemas.append("Um item do carrinho não está mais disponível.")
        elif v.estoque < q:
            nome = f"{v.produto.nome} ({v.descricao})"
            problemas.append(f"{nome}: restam {v.estoque}, você pediu {q}." if v.estoque else f"{nome}: esgotado.")
    if problemas:
        raise EstoqueInsuficiente(problemas)
    for vid, q in qtds.items():
        v = travadas[vid]
        Variacao.objects.filter(pk=vid).update(estoque=F("estoque") - q)
        v.estoque -= q
    return travadas


def _email(pedido, assunto, corpo):
    try:
        send_mail(assunto, corpo, None, [pedido.email], fail_silently=True)
    except Exception:
        pass


def _rodape():
    return "\n\n-- Trilha & Co. (loja de demonstração: nenhuma compra é real)"


def email_confirmacao(pedido, base_url=""):
    linhas = "\n".join(f"- {i.quantidade}x {i.produto_nome} ({i.variacao_desc}) - {formatar_brl(i.subtotal)}" for i in pedido.itens.all())
    status = "pagamento aprovado" if pedido.status == Pedido.PAGO else "aguardando pagamento (simulado)"
    corpo = (f"Olá, {pedido.nome}!\n\nRecebemos o pedido {pedido.numero} ({status}).\n\n{linhas}\n\n"
             f"Frete {pedido.frete_nome}: {formatar_brl(pedido.frete_valor)}\nTotal: {formatar_brl(pedido.total)}\n"
             f"Acompanhe: {base_url}{reverse('vendas:pedido', args=[pedido.numero])}{_rodape()}")
    _email(pedido, f"Pedido {pedido.numero} recebido", corpo)


def email_status(pedido, texto):
    _email(pedido, f"Pedido {pedido.numero}: {pedido.get_status_display()}",
           f"Olá, {pedido.nome}!\n\n{texto}{_rodape()}")


def registrar_evento(pedido, status, descricao=""):
    return EventoPedido.objects.create(pedido=pedido, status=status, descricao=descricao)


def criar_pedido(*, itens, cliente, endereco, frete_codigo, cupom_codigo="", metodo, cartao=None, usuario=None, base_url=""):
    """Cria o pedido de forma atômica. Levanta EstoqueInsuficiente / PagamentoRecusado /
    ValidationError (cupom) / ValueError (frete). Em qualquer erro nada é gravado
    (inclusive o estoque), pois tudo ocorre na mesma transação."""
    if not itens:
        raise ValidationError("Carrinho vazio.")
    with transaction.atomic():
        travadas = reservar_estoque(itens)
        subtotal = D0
        qtd_total = 0
        for vid, q in itens:
            subtotal += travadas[vid].produto.preco_final * q
            qtd_total += q

        cupom, desconto, frete_gratis = None, D0, False
        if cupom_codigo:
            try:
                cupom = Cupom.objects.select_for_update().get(codigo=cupom_codigo.upper())
            except Cupom.DoesNotExist:
                raise ValidationError("Cupom não encontrado.")
            cupom.validar(subtotal)
            desconto, frete_gratis = cupom.calcular(subtotal)
            Cupom.objects.filter(pk=cupom.pk).update(usos=F("usos") + 1)

        opcao = frete_mod.opcao_por_codigo(endereco["cep"], subtotal, qtd_total, frete_codigo)
        frete_valor = D0 if frete_gratis else opcao.valor
        total = max(subtotal - desconto + frete_valor, D0)

        final = ""
        if metodo == "cartao":
            r = pagamentos.processar_cartao(**(cartao or {}))
            if not r.aprovado:
                raise PagamentoRecusado(r.mensagem)
            final = r.final

        pedido = Pedido(
            usuario=usuario, nome=cliente["nome"], email=cliente["email"], telefone=cliente.get("telefone", ""),
            destinatario=endereco["destinatario"], cep=frete_mod.limpar_cep(endereco["cep"]),
            logradouro=endereco["logradouro"], numero_end=endereco["numero"], complemento=endereco.get("complemento", ""),
            bairro=endereco["bairro"], cidade=endereco["cidade"], uf=endereco["uf"].upper(),
            frete_nome=opcao.nome, frete_prazo=opcao.prazo, frete_valor=frete_valor,
            subtotal=subtotal, desconto=desconto, total=total,
            cupom=cupom, cupom_codigo=cupom.codigo if cupom else "",
            metodo=metodo, cartao_final=final,
            status=Pedido.PAGO if metodo == "cartao" else Pedido.AGUARDANDO,
        )
        pedido.save()
        if metodo == "pix":
            pedido.pix_codigo = pagamentos.codigo_pix(pedido.numero)
        elif metodo == "boleto":
            pedido.boleto_linha = pagamentos.linha_boleto(pedido.numero)
        pedido.save()
        for vid, q in itens:
            v = travadas[vid]
            ItemPedido.objects.create(
                pedido=pedido, variacao=v, produto_nome=v.produto.nome, produto_slug=v.produto.slug,
                variacao_desc=v.descricao, cor_hex=v.cor_hex, preco_unit=v.produto.preco_final, quantidade=q,
            )
        registrar_evento(pedido, Pedido.AGUARDANDO, "Pedido realizado.")
        if pedido.status == Pedido.PAGO:
            registrar_evento(pedido, Pedido.PAGO, f"Pagamento aprovado no cartão final {final} (simulado).")
    email_confirmacao(pedido, base_url)
    return pedido


def confirmar_pagamento(pedido, descricao="Pagamento confirmado (simulado)."):
    with transaction.atomic():
        p = Pedido.objects.select_for_update().get(pk=pedido.pk)
        if p.status != Pedido.AGUARDANDO:
            raise ValidationError("O pedido não está aguardando pagamento.")
        p.status = Pedido.PAGO
        p.save(update_fields=["status"])
        registrar_evento(p, Pedido.PAGO, descricao)
    email_status(p, "Recebemos a confirmação do seu pagamento (simulado). Já estamos separando o pedido.")
    return p


def mudar_status(pedido, novo, descricao=""):
    """Avança o pedido no fluxo (nunca volta, nunca sai de cancelado)."""
    with transaction.atomic():
        p = Pedido.objects.select_for_update().get(pk=pedido.pk)
        if p.status == Pedido.CANCELADO:
            raise ValidationError("Pedido cancelado não pode mudar de status.")
        if novo not in Pedido.FLUXO:
            raise ValidationError("Status inválido.")
        if Pedido.FLUXO.index(novo) <= Pedido.FLUXO.index(p.status):
            raise ValidationError("O status só pode avançar.")
        p.status = novo
        p.save(update_fields=["status"])
        registrar_evento(p, novo, descricao)
    textos = {
        Pedido.ENVIADO: f"Seu pedido saiu para entrega (simulada). Prazo estimado: {p.frete_prazo} dias úteis.",
        Pedido.ENTREGUE: "Seu pedido foi entregue (simulado). Que tal avaliar os produtos?",
        Pedido.PAGO: "Pagamento confirmado (simulado).",
        Pedido.SEPARANDO: "Estamos separando o seu pedido.",
    }
    if novo in textos:
        email_status(p, textos[novo])
    return p


def cancelar_pedido(pedido, motivo="Cancelado."):
    """Cancela e devolve o estoque (uma única vez) e o uso do cupom."""
    with transaction.atomic():
        p = Pedido.objects.select_for_update().get(pk=pedido.pk)
        if p.status == Pedido.CANCELADO:
            raise ValidationError("Este pedido já foi cancelado.")
        if not p.cancelavel:
            raise ValidationError("Pedidos enviados ou entregues não podem ser cancelados.")
        if not p.estoque_devolvido:
            ids = [i.variacao_id for i in p.itens.all() if i.variacao_id]
            list(Variacao.objects.select_for_update(of=("self",)).filter(id__in=ids).order_by("id"))
            for i in p.itens.all():
                if i.variacao_id:
                    Variacao.objects.filter(pk=i.variacao_id).update(estoque=F("estoque") + i.quantidade)
            if p.cupom_id:
                Cupom.objects.filter(pk=p.cupom_id, usos__gt=0).update(usos=F("usos") - 1)
            p.estoque_devolvido = True
        p.status = Pedido.CANCELADO
        p.save(update_fields=["status", "estoque_devolvido"])
        registrar_evento(p, Pedido.CANCELADO, motivo)
    email_status(p, f"Seu pedido foi cancelado. {motivo} O estoque foi devolvido e nenhum valor real foi cobrado.")
    return p
