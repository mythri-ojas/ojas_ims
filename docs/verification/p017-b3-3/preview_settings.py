"""Disposable SQLite preview settings for P017-B3.3 browser verification (synthetic only)."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PREVIEW_DB = Path(
    os.environ.get(
        "B33_PREVIEW_DB",
        str(
            Path(os.environ.get("TEMP", str(Path(__file__).parent)))
            / "ojas_b33_preview"
            / "preview.sqlite3"
        ),
    )
)
PREVIEW_DB.parent.mkdir(parents=True, exist_ok=True)

os.environ.setdefault("DJANGO_SECRET_KEY", "b33-preview-only-not-production")
os.environ.setdefault("DJANGO_DEBUG", "True")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost")

from config.settings.base import *  # noqa: E402

DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(PREVIEW_DB),
    }
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

RECEIPT_ISSUANCE_ENABLED = False
RECEIPT_EXTERNAL_REGISTER_VERIFIED = False
RECEIPT_VOID_INTEGRATION_READY = True
RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED = True
