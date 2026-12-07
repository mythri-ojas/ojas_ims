"""Structured security logging helpers and redaction (P021-B6 / F-LOG-01)."""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any

SECURITY_LOGGER = logging.getLogger("ojasims.security")
AUTH_LOGGER = logging.getLogger("ojasims.authentication")
AUTHZ_LOGGER = logging.getLogger("ojasims.authorization")
FINANCE_LOGGER = logging.getLogger("ojasims.finance")
STORAGE_LOGGER = logging.getLogger("ojasims.storage")
APP_LOGGER = logging.getLogger("ojasims.application")

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
_SECRETISH = re.compile(
    r"(?i)("
    r"password\s*=|passwd\s*=|secret[_-]?key|api[_-]?key\s*=|"
    r"authorization:\s*|bearer\s+[a-z0-9\-._~+/]+=*|csrfmiddlewaretoken|"
    r"sessionid=|database_url\s*=|postgres(?:ql)?://|mysql://|mongodb(?:\+srv)?://"
    r")"
)
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def new_request_id() -> str:
    return uuid.uuid4().hex


def normalize_request_id(raw: str | None) -> str | None:
    if not raw:
        return None
    candidate = raw.strip()[:64]
    if _REQUEST_ID_RE.fullmatch(candidate):
        return candidate
    return None


def sanitize_log_value(value: Any, *, max_len: int = 200) -> str:
    """Make untrusted values safe for single-line structured logs."""
    text = "" if value is None else str(value)
    text = text.replace("\r", " ").replace("\n", " ")
    text = _CONTROL_CHARS.sub("", text)
    if _SECRETISH.search(text):
        return "[REDACTED]"
    if len(text) > max_len:
        return text[: max_len - 3] + "..."
    return text


class SensitiveDataFilter(logging.Filter):
    """Defense-in-depth redaction for accidental secret-like log payloads."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:  # noqa: BLE001
            return True
        if _SECRETISH.search(msg):
            record.msg = "[REDACTED sensitive log content]"
            record.args = ()
        return True


def log_security_event(
    logger: logging.Logger,
    *,
    event: str,
    outcome: str,
    request=None,
    actor_id: int | None = None,
    object_type: str | None = None,
    object_id: str | int | None = None,
    reason: str | None = None,
    status: int | None = None,
    extra: dict | None = None,
) -> None:
    """Emit a single-line structured security/application event."""
    payload = {
        "event": sanitize_log_value(event, max_len=80),
        "outcome": sanitize_log_value(outcome, max_len=40),
    }
    if request is not None:
        payload["request_id"] = sanitize_log_value(
            getattr(request, "request_id", "") or "", max_len=64
        )
        payload["method"] = sanitize_log_value(getattr(request, "method", ""), max_len=10)
        path = getattr(request, "path", "") or ""
        payload["path"] = sanitize_log_value(path.split("?")[0], max_len=120)
    if actor_id is not None:
        payload["actor_id"] = int(actor_id)
    if object_type:
        payload["object_type"] = sanitize_log_value(object_type, max_len=40)
    if object_id is not None:
        payload["object_id"] = sanitize_log_value(object_id, max_len=40)
    if reason:
        payload["reason"] = sanitize_log_value(reason, max_len=120)
    if status is not None:
        payload["status"] = int(status)
    if extra:
        for key, value in extra.items():
            payload[sanitize_log_value(key, max_len=40)] = sanitize_log_value(value)
    # Prefer key=value pairs (no nested JSON) to avoid multiline injection.
    message = " ".join(f"{k}={v}" for k, v in payload.items())
    logger.info(message)
