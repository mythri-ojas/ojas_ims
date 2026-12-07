"""
Shared Django settings for OjasIMS.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")

DEBUG = env.bool("DJANGO_DEBUG", default=False)

ALLOWED_HOSTS = env.list(
    "DJANGO_ALLOWED_HOSTS",
    default=[],
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "apps.accounts.apps.AccountsConfig",
    "apps.core",
    "apps.courses",
    "apps.faculty",
    "apps.batches",
    "apps.enquiries",
    "apps.admissions",
    "apps.finance",
    "apps.certificates",
    "apps.reports",
    "apps.audit",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.AuthenticationSessionMiddleware",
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
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Required for runtime. Render must set DATABASE_URL before deploy/build migrate.
DATABASES = {
    "default": env.db("DATABASE_URL"),
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 15},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
    {
        "NAME": "apps.accounts.password_validation.MaximumLengthValidator",
        "OPTIONS": {"max_length": 256},
    },
]

# ---------------------------------------------------------------------------
# P021-B1 — Authentication / session security policy (C99)
# ---------------------------------------------------------------------------
# Absolute cookie lifetime matches absolute authenticated session policy.
SESSION_COOKIE_AGE = 12 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
# Idle/absolute enforcement is handled by AuthenticationSessionMiddleware.
SESSION_SAVE_EVERY_REQUEST = False

AUTH_SESSION_IDLE_SECONDS = 30 * 60
AUTH_SESSION_ABSOLUTE_SECONDS = 12 * 60 * 60
AUTH_LOGIN_FAILURE_LIMIT = 5
AUTH_LOGIN_RESTRICTION_SECONDS = 15 * 60
# Higher client threshold slows mass username lockout from one source.
AUTH_LOGIN_CLIENT_FAILURE_LIMIT = 20
# Never trust X-Forwarded-For unless explicitly enabled with proxy count.
AUTH_TRUST_X_FORWARDED_FOR = env.bool("AUTH_TRUST_X_FORWARDED_FOR", default=False)
AUTH_TRUSTED_PROXY_COUNT = env.int("AUTH_TRUSTED_PROXY_COUNT", default=0)

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [
    BASE_DIR / "static",
]

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# P018-B2 expense attachment limits (D-P018-19).
EXPENSE_ATTACHMENT_MAX_BYTES = 5 * 1024 * 1024
EXPENSE_ATTACHMENT_MAX_FILES = 10
EXPENSE_ATTACHMENT_ALLOWED_CONTENT_TYPES = frozenset(
    {
        "application/pdf",
        "image/jpeg",
        "image/png",
        "image/webp",
    }
)

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        # Compressed (non-manifest) is more deploy-friendly while assets evolve.
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

# ---------------------------------------------------------------------------
# P016-B2 — Official MOT receipt issuance cutover (disabled by default)
# ---------------------------------------------------------------------------
# Ordinary users cannot toggle these via forms. Set only via environment /
# deployment configuration after operational approval.
#
# Live activation requires ALL of:
#   RECEIPT_ISSUANCE_ENABLED=True
#   RECEIPT_EXTERNAL_REGISTER_VERIFIED=True  (org confirmed MOT20270+ cutover)
#   RECEIPT_VOID_INTEGRATION_READY=True      (P016-B4A functional VOID readiness)
#
# Isolated synthetic tests may set RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True
# with ENABLED=True without claiming external verification is complete.
# Live issuance still requires ENABLED + EXTERNAL_REGISTER_VERIFIED + VOID ready.
RECEIPT_ISSUANCE_ENABLED = env.bool("RECEIPT_ISSUANCE_ENABLED", default=False)
RECEIPT_EXTERNAL_REGISTER_VERIFIED = env.bool(
    "RECEIPT_EXTERNAL_REGISTER_VERIFIED",
    default=False,
)
RECEIPT_VOID_INTEGRATION_READY = env.bool(
    "RECEIPT_VOID_INTEGRATION_READY",
    default=True,
)
RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED = env.bool(
    "RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED",
    default=False,
)
