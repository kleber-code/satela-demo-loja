# Trilha & Co. — loja online de demonstração

E-commerce **de teste** em Django, feito como vitrine de portfólio (pensado para rodar na plataforma Satela).
A marca é fictícia. **Nenhum pagamento, entrega, e-mail ou dado de pessoa é real**: a interface mostra a faixa
“Loja de demonstração — nenhuma compra é real” em todas as páginas.

## O que existe

- **Vitrine**: home com banners/coleções, categorias, destaques, lançamentos e ofertas; busca com filtros (categoria,
  faixa de preço, em estoque, em promoção) e ordenação; página de produto com galeria, cor/tamanho com **estoque por
  variação**, avaliações (moderadas), cálculo de frete por CEP e produtos relacionados.
- **SEO**: `<title>`/meta por página, canonical, Open Graph, JSON-LD `schema.org/Product` (preço em BRL, disponibilidade,
  nota média), `/sitemap.xml`, `/robots.txt`.
- **Imagens**: ilustrações SVG geradas por código (`/img/p/<slug>.svg?i=0..3&c=<cor>`), sem imagem de terceiros.
- **Carrinho** (sessão), **cupons** (percentual, valor fixo, frete grátis; mínimo, validade, limite de usos),
  **frete simulado** por região do CEP, **checkout em 3 etapas** (dados, entrega, pagamento), confirmação e acompanhamento.
- **Pagamento simulado**: cartão (aprova/recusa pelo número de teste), Pix (QR de exemplo não funcional + “simular
  pagamento”) e boleto fictício (+ “simular compensação”).
- **E-mails simulados**: gravados no banco e exibidos em `/demo/emails/` (“caixa de e-mails da demo”).
- **Conta do cliente**: cadastro/login, endereços, histórico de pedidos e linha do tempo; consulta pública de pedido
  por número + e-mail em `/rastreio/`.
- **Painel da loja** (`/painel/`, só equipe): visão geral, pedidos (avançar status, cancelar com devolução de estoque),
  produtos com variações, estoque rápido, cupons, moderação de avaliações e relatórios (vendas por dia, mais vendidos,
  ticket médio, por categoria, por pagamento, por status) com gráficos SVG/CSS próprios.
- **Estoque seguro**: a reserva acontece dentro de `transaction.atomic()` com `select_for_update()` (variações travadas
  em ordem de id). Pagamento recusado ou falta de estoque desfaz tudo (nada fica reservado pela metade). Cancelar devolve
  o estoque (e o uso do cupom) uma única vez.

## Rodar localmente

```bash
python3 -m venv /tmp/claude-0/loja-venv && . /tmp/claude-0/loja-venv/bin/activate   # ou qualquer venv fora do projeto
pip install -r requirements.txt
export DEBUG=1
python manage.py migrate
python manage.py seed_demo            # ~40 produtos, avaliações, ~70 pedidos históricos (idempotente)
python manage.py runserver
python manage.py test                 # suíte de testes
```

`seed_demo --reset` apaga catálogo, pedidos, cupons e clientes fictícios e recria tudo; `--se-vazio` só popula se não
houver produtos (usado no `release` do Procfile).

Com Docker: `docker build -t loja . && docker run -p 127.0.0.1:8000:8000 loja` (escuta `$PORT`, padrão 8000; roda como
usuário não root; `collectstatic` no build).

## Variáveis de ambiente

| Variável | Padrão | Para quê |
|---|---|---|
| `DJANGO_SECRET_KEY` | gerada e guardada em `/data/.secret_key` (ou `.secret_key`, fora do git) | chave secreta; defina em produção |
| `DEBUG` | `0` | modo debug (cookies não-seguros só com `DEBUG=1`) |
| `DJANGO_ALLOWED_HOSTS` | `.satela.com.br,localhost,127.0.0.1,[::1]` | hosts aceitos (lista por vírgula) |
| `CSRF_TRUSTED_ORIGINS` | derivado de `DJANGO_ALLOWED_HOSTS` (`https://*.satela.com.br`…) | origens confiáveis |
| `DATABASE_URL` | SQLite local (`/data/db.sqlite3` se `/data` existir) | use Postgres em produção |
| `DEMO_MODE` | `1` | liga os atalhos “Entrar como cliente demo” e “Entrar no painel da loja (demo)” |
| `DEMO_ADMIN_PASSWORD` | vazio | se definida, o `seed_demo` cria/atualiza o superusuário `admin` (acesso a `/admin/`); vazia = não cria |
| `FORCE_HTTPS` | `0` | redireciona para HTTPS (o `/saude/` é isento) |
| `HSTS_SECONDS` | `0` | liga HSTS quando > 0 |
| `LOG_LEVEL` | `INFO` | nível de log |
| `PORT` | `8000` | porta do gunicorn |

Mídia (uploads opcionais de imagem de produto, máx. 2 MB) vai para `/data/media` se `/data` existir, senão `./media`.
`GET /saude/` responde `200 ok` sem login; o arquivo `ENV` traz `HEALTHCHECK_PATH=/saude/`.

## Cartões de teste

| Número | Resultado |
|---|---|
| `4242 4242 4242 4242` | aprovado (Visa) |
| `5555 5555 5555 4444` | aprovado (Mastercard) |
| `4000 0000 0000 0002` | recusado pelo emissor |
| `4000 0000 0000 9995` | saldo insuficiente |
| `4000 0000 0000 0069` | cartão expirado |

Qualquer validade no formato MM/AA, CVV de 3–4 dígitos e qualquer nome. Qualquer outro número é recusado.
Cupons de teste: `BEMVINDO10` (10%), `FRETEGRATIS`, `VERDE50` (R$ 50 acima de R$ 300); `EXPIRADO` e `ESGOTADO`
existem para mostrar as mensagens de validação. Frete grátis (Econômico) a partir de R$ 299.

## Roteiro de demonstração (2 minutos)

1. **Home** (0:00–0:15): faixa de demonstração, coleções, destaques, modo escuro pelo botão da lua.
2. **Busca** (0:15–0:35): digite “mochila”, filtre por preço/em estoque, ordene por menor preço.
3. **Produto** (0:35–1:00): escolha cor (a imagem muda) e tamanho (combinações sem estoque ficam riscadas; “últimas unidades”),
   calcule o frete com o CEP `01310-100`, adicione ao carrinho.
4. **Carrinho e checkout** (1:00–1:30): aplique `BEMVINDO10`, siga as 3 etapas, pague com `4242…` (ou teste a recusa com
   `4000 0000 0000 0002`), veja a confirmação com linha do tempo e a **caixa de e-mails da demo**.
5. **Painel** (1:30–2:00): “Entrar no painel da loja (demo)”: veja os gráficos, avance o status do pedido (novo e-mail
   simulado), **cancele** outro pedido e confira o estoque voltando, e modere uma avaliação pendente.

## Segurança e limitações (honestas)

- CSRF ativo em todos os formulários; limites de requisição/upload; rate limit simples (cache em memória **por processo**:
  com 2 workers do gunicorn o limite efetivo é por worker) no login, cupom, avaliação, rastreio e pagamento.
- Em `DEMO_MODE=1` qualquer visitante pode entrar no painel como “gerente demo” (equipe, sem superusuário): é intencional
  para a demo, **desligue com `DEMO_MODE=0`** se a instância ficar exposta a usuários não confiáveis.
- Pagamento, frete, e-mail, Pix e boleto são simulações; o “QR” do Pix é um desenho que não codifica nada.
- Pedido de visitante só é visível na mesma sessão (ou por número + e-mail no `/rastreio/`).
- A reserva de estoque é definitiva ao criar o pedido (Pix/boleto aguardando pagamento seguram o estoque até pagar ou
  cancelar; não há expiração automática).
- A “caixa de e-mails” mostra e-mails da sessão/conta; equipe vê todos.

## Acesso direto na demonstração

Com `DEMO_MODE=1`, `/painel/` abre como `gerente.demo` e `/conta/` como o cliente demo, sem tela de login. A vitrine segue sem sessão. Todo dia às 04:00 (America/Sao_Paulo) o processo `cron` do `Procfile` (`reset_diario --agendar`, uma réplica) apaga as sessões vencidas e recria os dados. Para rodar na hora: `python manage.py reset_diario`.
