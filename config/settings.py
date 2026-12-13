"""Configurações da loja de demonstração (tudo por variável de ambiente)."""
import os
import secrets
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(nome, padrao=False):
    v = os.environ.get(nome)
    if v is None or v == "":
        return padrao
    return v.strip().lower() in {"1", "true", "yes", "sim", "on"}


def env_list(nome, padrao=""):
    return [x.strip() for x in os.environ.get(nome, padrao).split(",") if x.strip()]


DEBUG = env_bool("DEBUG", False)
DEMO_MODE = env_bool("DEMO_MODE", True)
DEMO_ADMIN_PASSWORD = os.environ.get("DEMO_ADMIN_PASSWORD", "")

DATA_DIR = Path("/data")
TEM_DATA = DATA_DIR.is_dir() and os.access(DATA_DIR, os.W_OK)


def _secret_key():
    v = os.environ.get("DJANGO_SECRET_KEY")
    if v:
        return v
    # Sem variável: gera e persiste uma chave local (fora do git) para que os
    # workers compartilhem a mesma chave. Nunca há chave fixa no repositório.
    arq = (DATA_DIR if TEM_DATA else BASE_DIR) / ".secret_key"
    try:
        if arq.exists():
            return arq.read_text().strip()
        chave = secrets.token_urlsafe(60)
        arq.write_text(chave)
        os.chmod(arq, 0o600)
        return chave
    except OSError:
        return secrets.token_urlsafe(60)


SECRET_KEY = _secret_key()

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", ".satela.com.br,localhost,127.0.0.1,[::1]")


def _csrf_origins():
    explicit = env_list("CSRF_TRUSTED_ORIGINS")
    if explicit:
        return explicit
    saida = []
    for h in ALLOWED_HOSTS:
        if h == "*":
            continue
        if h in {"localhost", "127.0.0.1", "[::1]"}:
            saida += [f"http://{h}", f"https://{h}"]
        else:
            host = f"*{h}" if h.startswith(".") else h
            saida.append(f"https://{host}")
    return saida


CSRF_TRUSTED_ORIGINS = _csrf_origins()

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "core",
    "catalogo",
    "vendas",
    "contas",
    "painel",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.EntradaDemoMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.loja",
            ],
            "builtins": ["core.templatetags.loja_tags"],
        },
    },
]

_db_padrao = f"sqlite:///{(DATA_DIR if TEM_DATA else BASE_DIR) / 'db.sqlite3'}"
DATABASES = {"default": dj_database_url.config(default=_db_padrao, conn_max_age=60)}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True
USE_THOUSAND_SEPARATOR = False

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = DEBUG

MEDIA_URL = "/media/"
MEDIA_ROOT = (DATA_DIR / "media") if TEM_DATA else (BASE_DIR / "media")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "contas:entrar"
LOGIN_REDIRECT_URL = "contas:resumo"
LOGOUT_REDIRECT_URL = "catalogo:home"

# E-mail: nunca sai nada de verdade; as mensagens vão para a "caixa de e-mails da demo".
EMAIL_BACKEND = "core.email_backend.DemoEmailBackend"
DEFAULT_FROM_EMAIL = "Trilha & Co. <loja@demo.invalid>"

# Limites de upload e de corpo de requisição
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000
UPLOAD_IMAGEM_MAX_BYTES = 2 * 1024 * 1024

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "loja"}}

# Proxy / HTTPS
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 24 * (1 if DEMO_MODE else 14)  # demonstração: 1 dia
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
# Redirecionar para HTTPS só se pedido (o proxy da plataforma costuma já fazê-lo).
SECURE_SSL_REDIRECT = env_bool("FORCE_HTTPS", False) and not DEBUG
SECURE_REDIRECT_EXEMPT = [r"^saude/$"]
SECURE_HSTS_SECONDS = int(os.environ.get("HSTS_SECONDS", "0")) if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = False

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}

# Regras da loja (valores fictícios)
LOJA_NOME = "Trilha & Co."
FRETE_GRATIS_ACIMA = "299.00"
