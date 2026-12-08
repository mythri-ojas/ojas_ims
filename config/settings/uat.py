"""Isolated synthetic UAT settings (P022-A).

Use only with disposable local SQLite and private media under ``.uat/``.
Never point this module at Neon or operational databases.
"""

from __future__ import annotations

import os
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent.parent
_UAT_ROOT = _BASE_DIR / ".uat"
_UAT_DB = _UAT_ROOT / "uat_db.sqlite3"
_UAT_MEDIA = _UAT_ROOT / "media"

# Establish disposable defaults before base import (do not read/modify .env values
# for production secrets; these setdefault calls only fill missing keys).
os.environ.setdefault("DJANGO_SECRET_KEY", "uat-only-secret-key-not-for-production")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_UAT_DB.as_posix()}")
os.environ.setdefault("DJANGO_DEBUG", "True")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost,testserver")

# Fail closed if a caller already exported a remote DATABASE_URL into the process.
_existing_db_url = os.environ.get("DATABASE_URL", "")
_lower = _existing_db_url.lower()
if any(
    fragment in _lower
    for fragment in (
        "neon.tech",
        "neon.db",
        "amazonaws.com",
        "supabase.co",
        "postgres://",
        "postgresql://",
    )
) and "sqlite" not in _lower:
    raise RuntimeError(
        "config.settings.uat refused to start: DATABASE_URL looks remote/non-sqlite. "
        "Unset DATABASE_URL or point it at the disposable .uat SQLite file."
    )

from .base import *  # noqa: E402,F403

DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]

# Explicit synthetic environment identity (required by common.uat_safety).
OJASIMS_ENVIRONMENT = "OJASIMS_ISOLATED_UAT"
UAT_ISOLATED = True
UAT_ALLOW_MEMORY_DB = False
UAT_DISPOSABLE_DB_PATH = _UAT_DB
UAT_DISPOSABLE_MEDIA_ROOT = _UAT_MEDIA
UAT_ROOT = _UAT_ROOT
UAT_CREDENTIALS_PATH = _UAT_ROOT / "credentials.local.txt"
UAT_REFERENCE_TZ = "Asia/Kolkata"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

_UAT_ROOT.mkdir(parents=True, exist_ok=True)
_UAT_MEDIA.mkdir(parents=True, exist_ok=True)
(_UAT_MEDIA / "private").mkdir(parents=True, exist_ok=True)

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(_UAT_DB),
    }
}

MEDIA_ROOT = _UAT_MEDIA
MEDIA_URL = "/media/"

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Operational MOT issuance remains blocked. Synthetic path allowed for UAT only.
RECEIPT_ISSUANCE_ENABLED = False
RECEIPT_EXTERNAL_REGISTER_VERIFIED = False
RECEIPT_VOID_INTEGRATION_READY = True
RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED = True

# Local-only binding expectation (documented; runserver still caller-controlled).
UAT_BIND_HOST = "127.0.0.1"
UAT_DEFAULT_PORT = 8830
