import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

ENVIRONMENT = os.environ.get("ENVIRONMENT", "development").lower()
DEBUG = os.environ.get("DEBUG", "false").lower() in ("1", "true", "yes")
DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() in ("1", "true", "yes")

# Twarda blokada trybu demonstracyjnego w środowisku produkcyjnym
if ENVIRONMENT == "production" and DEMO_MODE:
    raise ImproperlyConfigured(
        "DEMO_MODE nie może być aktywny w środowisku produkcyjnym (ENVIRONMENT=production)."
    )

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-secret-key-change-in-production-euprawnienia-2026",
)
if ENVIRONMENT == "production" and (
    len(SECRET_KEY) < 32 or SECRET_KEY.startswith("dev-only-")
):
    raise ImproperlyConfigured(
        "W produkcji wymagany jest silny DJANGO_SECRET_KEY (min. 32 znaki)."
    )

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get(
        "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend,nginx"
    ).split(",")
    if h.strip()
]

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CSRF_TRUSTED_ORIGINS",
        "http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173",
    ).split(",")
    if o.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Zewnętrzne
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "corsheaders",
    # Moduły eUprawnienia
    "apps.core",
    "apps.audit",
    "apps.organization",
    "apps.accounts",
    "apps.systems",
    "apps.requests_workflow",
    "apps.entitlements",
    "apps.documents",
    "apps.integrations",
    "apps.lifecycle",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.core.middleware.CorrelationIdMiddleware",
    "apps.core.middleware.SessionInactivityMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Baza danych: PostgreSQL (domyślnie) lub SQLite dla szybkich testów jednostkowych
if os.environ.get("USE_SQLITE_FOR_TESTS", "false").lower() in ("1", "true", "yes"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "test_db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("POSTGRES_DB", "euprawnienia"),
            "USER": os.environ.get("POSTGRES_USER", "euprawnienia"),
            "PASSWORD": os.environ.get(
                "POSTGRES_PASSWORD", "euprawnienia_dev_password"
            ),
            "HOST": os.environ.get("POSTGRES_HOST", "db"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "pl"
TIME_ZONE = "Europe/Warsaw"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", str(BASE_DIR / "media")))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Sesje i ciasteczka bezpieczeństwa
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = ENVIRONMENT == "production"
SESSION_INACTIVITY_TIMEOUT_SECONDS = int(
    os.environ.get("SESSION_INACTIVITY_TIMEOUT_SECONDS", "1800")
)
SESSION_COOKIE_AGE = SESSION_INACTIVITY_TIMEOUT_SECONDS
SESSION_SAVE_EVERY_REQUEST = True

CSRF_COOKIE_HTTPONLY = False  # Frontend SPA czyta X-CSRFToken
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = ENVIRONMENT == "production"

X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True

# Polityka bezpieczeństwa aplikacji
APP_BASE_URL = os.environ.get("APP_BASE_URL", "http://localhost:8080").rstrip("/")
SOD_BLOCK_SAME_APPROVER_AND_ADMIN = os.environ.get(
    "SOD_BLOCK_SAME_APPROVER_AND_ADMIN", "true"
).lower() in ("1", "true", "yes")
LOGIN_RATE_LIMIT_MAX_ATTEMPTS = int(
    os.environ.get("LOGIN_RATE_LIMIT_MAX_ATTEMPTS", "10")
)
LOGIN_RATE_LIMIT_WINDOW_SECONDS = int(
    os.environ.get("LOGIN_RATE_LIMIT_WINDOW_SECONDS", "300")
)

# Cache do rate limitingu (w produkcji można podmienić na Redis)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "euprawnienia-cache",
    }
}

# CORS wyłącznie dla lokalnego środowiska deweloperskiego Vite
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080",
    ).split(",")
    if o.strip()
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "eUprawnienia API – KP PSP Oświęcim",
    "DESCRIPTION": (
        "Elektroniczny system zarządzania uprawnieniami do systemów informatycznych "
        "w Komendzie Powiatowej Państwowej Straży Pożarnej w Oświęcimiu."
    ),
    "VERSION": "1.0.0-mvp",
    "SERVE_INCLUDE_SCHEMA": False,
}

# Integracja Active Directory / LDAPS (Etap 2 – sekrety wyłącznie ze zmiennych środowiskowych)
AD_ENABLED = os.environ.get("AD_ENABLED", "false").lower() in ("1", "true", "yes")
AD_SERVER_URI = os.environ.get("AD_SERVER_URI", "")
AD_BASE_DN = os.environ.get("AD_BASE_DN", "")
AD_SOURCE_DOMAIN = os.environ.get("AD_SOURCE_DOMAIN", "kppsp-oswiecim.local")
AD_ALLOWED_OUS = [
    ou.strip()
    for ou in os.environ.get("AD_ALLOWED_OUS", "").split(";")
    if ou.strip()
]
AD_EXCLUDED_OUS = [
    ou.strip()
    for ou in os.environ.get("AD_EXCLUDED_OUS", "").split(";")
    if ou.strip()
]
# Automatyczne budowanie struktury organizacyjnej na podstawie OU z Active Directory
AD_SYNC_ORG_UNITS = os.environ.get("AD_SYNC_ORG_UNITS", "true").lower() in ("1", "true", "yes")
AD_ORG_BASE_OU = os.environ.get("AD_ORG_BASE_OU", "")
AD_BIND_DN = os.environ.get("AD_BIND_DN", "")
AD_BIND_PASSWORD = os.environ.get("AD_BIND_PASSWORD", "")
AD_CA_CERT_PATH = os.environ.get("AD_CA_CERT_PATH", "")
AD_VERIFY_TLS = os.environ.get("AD_VERIFY_TLS", "true").lower() in ("1", "true", "yes")
AD_SYNC_INTERVAL_MINUTES = int(os.environ.get("AD_SYNC_INTERVAL_MINUTES", "60"))

# Powiadomienia e-mail / SMTP (Etap 2)
SMTP_ENABLED = os.environ.get("SMTP_ENABLED", "false").lower() in ("1", "true", "yes")
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend"
    if SMTP_ENABLED
    else "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "true").lower() in ("1", "true", "yes")
EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "false").lower() in ("1", "true", "yes")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", "10"))
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", "eUprawnienia <euprawnienia@kppsp-oswiecim.local>"
)
