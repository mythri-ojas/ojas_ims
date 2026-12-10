import os
from pathlib import Path

# Ensure required env vars exist before base settings import.
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key-not-for-production")
os.environ.setdefault(
    "DATABASE_URL",
    f"sqlite:///{Path(__file__).resolve().parent.parent.parent / 'test_db.sqlite3'}",
)
os.environ.setdefault("DJANGO_DEBUG", "False")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")

from .base import *  # noqa: E402

DEBUG = False

# Fast hasher for tests.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# Synthetic issuance may be toggled per-test via override_settings.
# External register remains unverified (do not claim cutover complete).
RECEIPT_ISSUANCE_ENABLED = False
RECEIPT_EXTERNAL_REGISTER_VERIFIED = False
RECEIPT_VOID_INTEGRATION_READY = False
RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED = True
