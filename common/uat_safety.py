"""Fail-closed isolation guards for synthetic UAT tooling (P022-A)."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

UAT_ENVIRONMENT_MARKER = "OJASIMS_ISOLATED_UAT"
UAT_SETTINGS_MODULE = "config.settings.uat"

# Host fragments that must never receive UAT fixture mutations.
_FORBIDDEN_HOST_FRAGMENTS = (
    "neon.tech",
    "neon.db",
    "amazonaws.com",
    "render.com",
    "supabase.co",
    "azure.com",
    "googleapis.com",
)


def settings_module_name() -> str:
    return (
        os.environ.get("DJANGO_SETTINGS_MODULE")
        or getattr(settings, "SETTINGS_MODULE", "")
        or ""
    ).strip()


def is_uat_settings_module(module: str | None = None) -> bool:
    name = (module or settings_module_name()).strip()
    return name == UAT_SETTINGS_MODULE or name.endswith(".uat")


def assert_isolated_uat_environment(*, operation: str) -> None:
    """Refuse synthetic seed/reset unless isolation is explicitly established."""
    module = settings_module_name()
    if not is_uat_settings_module(module):
        raise ImproperlyConfigured(
            f"Refusing {operation}: DJANGO_SETTINGS_MODULE must be "
            f"{UAT_SETTINGS_MODULE!r} (got {module!r})."
        )

    marker = getattr(settings, "OJASIMS_ENVIRONMENT", None)
    if marker != UAT_ENVIRONMENT_MARKER:
        raise ImproperlyConfigured(
            f"Refusing {operation}: OJASIMS_ENVIRONMENT must be "
            f"{UAT_ENVIRONMENT_MARKER!r} (got {marker!r})."
        )

    if not getattr(settings, "UAT_ISOLATED", False):
        raise ImproperlyConfigured(
            f"Refusing {operation}: UAT_ISOLATED must be True."
        )

    if getattr(settings, "RECEIPT_ISSUANCE_ENABLED", False):
        raise ImproperlyConfigured(
            f"Refusing {operation}: operational receipt issuance must stay disabled."
        )

    if getattr(settings, "RECEIPT_EXTERNAL_REGISTER_VERIFIED", False):
        raise ImproperlyConfigured(
            f"Refusing {operation}: external MOT register must remain unverified."
        )

    _assert_safe_database(operation=operation)
    _assert_safe_media(operation=operation)


def _database_name() -> str:
    db = settings.DATABASES.get("default") or {}
    name = db.get("NAME")
    if name is None:
        return ""
    return str(name)


def _assert_safe_database(*, operation: str) -> None:
    db = settings.DATABASES.get("default") or {}
    engine = str(db.get("ENGINE") or "")
    name = _database_name()
    host = str(db.get("HOST") or "").strip().lower()

    # Also inspect DATABASE_URL if present (fail closed on remote URLs).
    database_url = os.environ.get("DATABASE_URL", "")
    if database_url:
        parsed = urlparse(database_url)
        url_host = (parsed.hostname or "").lower()
        if url_host and url_host not in {"", "localhost", "127.0.0.1"}:
            raise ImproperlyConfigured(
                f"Refusing {operation}: DATABASE_URL host {url_host!r} is not local."
            )
        for fragment in _FORBIDDEN_HOST_FRAGMENTS:
            if fragment in database_url.lower():
                raise ImproperlyConfigured(
                    f"Refusing {operation}: DATABASE_URL appears remote ({fragment})."
                )
        if parsed.scheme in {"postgres", "postgresql", "mysql"} and url_host not in {
            "localhost",
            "127.0.0.1",
            "",
        }:
            raise ImproperlyConfigured(
                f"Refusing {operation}: non-local {parsed.scheme} DATABASE_URL."
            )

    for fragment in _FORBIDDEN_HOST_FRAGMENTS:
        if fragment in host or fragment in name.lower():
            raise ImproperlyConfigured(
                f"Refusing {operation}: database target appears remote ({fragment})."
            )

    if host and host not in {"", "localhost", "127.0.0.1"}:
        raise ImproperlyConfigured(
            f"Refusing {operation}: database HOST {host!r} is not local."
        )

    if "sqlite3" not in engine:
        raise ImproperlyConfigured(
            f"Refusing {operation}: UAT tooling only permits sqlite3 "
            f"(got ENGINE={engine!r})."
        )

    if name in {"", ":memory:"}:
        # In-memory is acceptable for automated safety unit tests only when
        # the disposable marker path is also configured.
        if not getattr(settings, "UAT_ALLOW_MEMORY_DB", False):
            raise ImproperlyConfigured(
                f"Refusing {operation}: disposable file SQLite path required "
                "(in-memory only when UAT_ALLOW_MEMORY_DB=True)."
            )
        return

    path = Path(name).resolve()
    allowed_roots = [
        Path(getattr(settings, "UAT_DISPOSABLE_DB_PATH", path)).resolve().parent,
        Path(settings.BASE_DIR).resolve() / ".uat",
        Path(settings.BASE_DIR).resolve() / "docs" / "verification",
    ]
    if not any(_is_relative_to(path, root) for root in allowed_roots):
        # Allow exact configured disposable path even if parent list differs.
        configured = getattr(settings, "UAT_DISPOSABLE_DB_PATH", None)
        if configured is None or path != Path(configured).resolve():
            raise ImproperlyConfigured(
                f"Refusing {operation}: database path {path} is outside "
                "approved disposable UAT locations."
            )

    # Never mutate the developer's default local db.sqlite3 at project root.
    project_db = (Path(settings.BASE_DIR) / "db.sqlite3").resolve()
    if path == project_db:
        raise ImproperlyConfigured(
            f"Refusing {operation}: project db.sqlite3 is not a disposable UAT database."
        )


def _assert_safe_media(*, operation: str) -> None:
    media_root = Path(getattr(settings, "MEDIA_ROOT", "")).resolve()
    configured = getattr(settings, "UAT_DISPOSABLE_MEDIA_ROOT", None)
    if configured is None:
        raise ImproperlyConfigured(
            f"Refusing {operation}: UAT_DISPOSABLE_MEDIA_ROOT is not configured."
        )
    expected = Path(configured).resolve()
    if media_root != expected:
        raise ImproperlyConfigured(
            f"Refusing {operation}: MEDIA_ROOT {media_root} must equal "
            f"disposable UAT media root {expected}."
        )

    project_media = (Path(settings.BASE_DIR) / "media").resolve()
    if media_root == project_media:
        raise ImproperlyConfigured(
            f"Refusing {operation}: project media/ is not disposable UAT storage."
        )


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False
