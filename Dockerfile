FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

RUN useradd --create-home --uid 10001 app
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# collectstatic no build (chave descartável só para esta etapa)
RUN DJANGO_SECRET_KEY=build-only-nao-usar DEBUG=0 python manage.py collectstatic --noinput \
    && mkdir -p /app/media && chown -R app:app /app

USER app
EXPOSE 8000
# Em produção o release (Procfile) faz migrate + seed; aqui o padrão também prepara o banco.
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py seed_demo --se-vazio && exec gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 2"]
