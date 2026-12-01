"""Django settings for the AI Knowledge Base project.

Every value comes from environment variables (see `.env.example`).
PostgreSQL with the pgvector extension is required: vector search does not work on SQLite.
"""

import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


DEBUG = env_bool("DEBUG", default=True)

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("SECRET_KEY must be set when DEBUG is off")
    SECRET_KEY = "django-insecure-dev-only-key"

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

# Render sets this to the service's public host name (e.g. knowledge-hub.onrender.com).
RENDER_EXTERNAL_HOSTNAME = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "core",
    "users",
    "workspaces",
    "documents",
    "chat",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Local default matches the docker-compose database published on port 5433.
DATABASES = {
    "default": dj_database_url.config(
        default="postgres://kb:kb@localhost:5433/kb",
        conn_max_age=600,
        conn_health_checks=True,
    )
}

AUTH_USER_MODEL = "users.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Europe/Kyiv"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# The React build (`npm run build` in frontend/). Its hashed assets are collected as static files
# and served by WhiteNoise; index.html is returned by core.views.spa for every non-API route.
FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist"))
STATICFILES_DIRS = [FRONTEND_DIST] if FRONTEND_DIST.is_dir() else []
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}


# ---------- REST API ----------
# Token auth for the React app (Authorization: Token <key>); session auth for the browsable API.

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/minute",
        "user": "300/minute",
        "auth": "10/minute",
        "upload": "30/minute",
        "search": "60/minute",
        "chat": "20/minute",
    },
}

CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:5173,http://localhost:8000")
if RENDER_EXTERNAL_HOSTNAME:
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_EXTERNAL_HOSTNAME}")
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", default=True)
    SESSION_COOKIE_SECURE = SECURE_SSL_REDIRECT
    CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT
    SECURE_CONTENT_TYPE_NOSNIFF = True


# ---------- Background jobs (Celery) ----------
# With REDIS_URL set, tasks go to Redis and the worker runs them.
# Without it (local dev, tests) tasks run eagerly in-process.

REDIS_URL = os.environ.get("REDIS_URL", "")
CELERY_BROKER_URL = REDIS_URL or "memory://"
CELERY_RESULT_BACKEND = None
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", default=not REDIS_URL)
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 600
CELERY_TIMEZONE = TIME_ZONE
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# "celery": queue documents for the Celery worker (eager in-process when REDIS_URL is unset).
# "thread": process in a background thread of the web process, for hosting without a worker.
DOCUMENT_PROCESSING = os.environ.get("DOCUMENT_PROCESSING", "celery").strip().lower()
if DOCUMENT_PROCESSING not in {"celery", "thread"}:
    raise RuntimeError("DOCUMENT_PROCESSING must be 'celery' or 'thread'")
# A document stuck in pending/processing longer than this (e.g. the server restarted mid-run)
# can be processed again from the UI.
DOCUMENT_STALE_AFTER_SECONDS = int(os.environ.get("DOCUMENT_STALE_AFTER_SECONDS", str(CELERY_TASK_TIME_LIMIT + 60)))


# ---------- Document uploads ----------
# Files are stored privately under MEDIA_ROOT and are never served as public URLs.

MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "10"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
MAX_PDF_PAGES = int(os.environ.get("MAX_PDF_PAGES", "500"))


# ---------- Chunking and search ----------
# Chunks never cross page boundaries, so every citation points to one exact page.

CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.environ.get("CHUNK_OVERLAP", "150"))
SEARCH_TOP_K = int(os.environ.get("SEARCH_TOP_K", "5"))
SEARCH_MAX_TOP_K = 20


# ---------- Chat ----------
# Below SEARCH_MIN_SCORE (cosine similarity) a chunk is not trusted as evidence; with no chunk
# above it the assistant answers "not found" without calling the LLM. Tune with `manage.py evaluate`.

# 0.65 was tuned on gemini-embedding-001 (768): relevant chunks scored 0.69-0.78, off-topic ones 0.53-0.60.
SEARCH_MIN_SCORE = float(os.environ.get("SEARCH_MIN_SCORE", "0.65"))
CHAT_CONTEXT_CHUNKS = int(os.environ.get("CHAT_CONTEXT_CHUNKS", "5"))
CHAT_HISTORY_MESSAGES = int(os.environ.get("CHAT_HISTORY_MESSAGES", "6"))
CHAT_MAX_QUESTION_CHARS = 2000


# ---------- AI providers ----------
# The provider is picked by name; switching needs only env changes, no code changes.
# Changing EMBEDDING_PROVIDER / EMBEDDING_MODEL / EMBEDDING_DIMENSIONS requires re-indexing all documents.
# API keys live only here (backend env): never in the frontend, git or logs.

LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "gemini").strip().lower()
LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-3.5-flash")
LLM_TEMPERATURE = float(os.environ.get("LLM_TEMPERATURE", "0.2"))
LLM_MAX_OUTPUT_TOKENS = int(os.environ.get("LLM_MAX_OUTPUT_TOKENS", "2048"))

EMBEDDING_PROVIDER = os.environ.get("EMBEDDING_PROVIDER", "gemini").strip().lower()
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "gemini-embedding-001")
# The vector column size is fixed by a migration: changing it needs a new migration and a reindex.
EMBEDDING_DIMENSIONS = int(os.environ.get("EMBEDDING_DIMENSIONS", "768"))
# Texts per embeddings API call, timeout per call and retries on rate limits / server errors.
EMBEDDING_BATCH_SIZE = int(os.environ.get("EMBEDDING_BATCH_SIZE", "50"))
AI_REQUEST_TIMEOUT = int(os.environ.get("AI_REQUEST_TIMEOUT", "30"))
AI_MAX_RETRIES = int(os.environ.get("AI_MAX_RETRIES", "4"))
# Total seconds a request may spend waiting between retries (keep below the Gunicorn timeout).
AI_RETRY_BUDGET_SECONDS = int(os.environ.get("AI_RETRY_BUDGET_SECONDS", "45"))

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}
