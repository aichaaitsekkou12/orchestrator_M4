import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")

if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-only-insecure-key-change-me"
    else:
        raise RuntimeError("DJANGO_SECRET_KEY must be configured")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1,testserver",
    ).split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "orchestrator",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "orchestrator.middleware.RequestContextMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = []
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "orchestrator.exception_handler.api_exception_handler",
}

INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN", "")

M1_BASE_URL = os.getenv("M1_BASE_URL", "http://m1:8001")
M1_INTERNAL_TOKEN = os.getenv("M1_INTERNAL_TOKEN", "")

M2_BASE_URL = os.getenv("M2_BASE_URL", "http://m2:8002")
M2_INTERNAL_TOKEN = os.getenv("M2_INTERNAL_TOKEN", "")

M1_TIMEOUT_S = float(os.getenv("M1_TIMEOUT_S", "5"))
M1_IMAGE_TIMEOUT_S = float(os.getenv("M1_IMAGE_TIMEOUT_S", "60"))
M2_GENERAL_TIMEOUT_S = float(os.getenv("M2_GENERAL_TIMEOUT_S", "20"))
M2_DIAGNOSIS_TIMEOUT_S = float(os.getenv("M2_DIAGNOSIS_TIMEOUT_S", "10"))

ROUTING_TABLE_VERSION = os.getenv("ROUTING_TABLE_VERSION", "1.0.0")
ROUTING_TABLE_JSON = os.getenv("ROUTING_TABLE_JSON", "{}")
MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "2000"))
MAX_STATE_CHARS = int(os.getenv("MAX_STATE_CHARS", "4096"))

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "plain",
        },
    },
    "formatters": {
        "plain": {
            "format": "%(message)s",
        },
    },
    "loggers": {
        "m4": {
            "handlers": ["console"],
            "level": LOG_LEVEL,
            "propagate": False,
        },
    },
}
