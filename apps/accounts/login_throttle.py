"""DB-backed login failure throttling (P021-B1 / C99).

Cross-worker safe via LoginThrottle rows + select_for_update.
Does not trust X-Forwarded-For unless AUTH_TRUST_X_FORWARDED_FOR is explicitly enabled
with a positive AUTH_TRUSTED_PROXY_COUNT (leftmost client after stripping proxies).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import LoginThrottle

SCOPE_USERNAME = LoginThrottle.Scope.USERNAME
SCOPE_CLIENT = LoginThrottle.Scope.CLIENT


@dataclass(frozen=True)
class ThrottleDecision:
    allowed: bool
    reason: str = ""


def normalize_username(raw: str | None) -> str:
    return (raw or "").strip().casefold()[:150]


def resolve_client_key(request) -> str:
    """Return a stable client key. Default: REMOTE_ADDR only."""
    remote = (request.META.get("REMOTE_ADDR") or "").strip()
    if not getattr(settings, "AUTH_TRUST_X_FORWARDED_FOR", False):
        return remote[:64] or "unknown"

    proxy_count = int(getattr(settings, "AUTH_TRUSTED_PROXY_COUNT", 0) or 0)
    if proxy_count <= 0:
        return remote[:64] or "unknown"

    forwarded = (request.META.get("HTTP_X_FORWARDED_FOR") or "").strip()
    if not forwarded:
        return remote[:64] or "unknown"
    parts = [p.strip() for p in forwarded.split(",") if p.strip()]
    if len(parts) <= proxy_count:
        # Not enough hops to peel; fall back to REMOTE_ADDR.
        return remote[:64] or "unknown"
    # Rightmost proxy_count entries are trusted proxies; client is before them.
    client = parts[-(proxy_count + 1)]
    return client[:64] or remote[:64] or "unknown"


def _limits():
    return (
        int(getattr(settings, "AUTH_LOGIN_FAILURE_LIMIT", 5)),
        int(getattr(settings, "AUTH_LOGIN_RESTRICTION_SECONDS", 15 * 60)),
        int(getattr(settings, "AUTH_LOGIN_CLIENT_FAILURE_LIMIT", 20)),
    )


def _get_locked(scope: str, key: str) -> LoginThrottle:
    obj, _ = LoginThrottle.objects.select_for_update().get_or_create(
        scope=scope,
        key=key,
        defaults={"failed_count": 0},
    )
    return obj


def _clear_if_restriction_elapsed(obj: LoginThrottle, now) -> None:
    if obj.restricted_until and obj.restricted_until <= now:
        obj.failed_count = 0
        obj.restricted_until = None
        obj.window_started_at = None
        obj.save(update_fields=["failed_count", "restricted_until", "window_started_at", "updated_at"])


def is_login_allowed(*, username: str, client_key: str) -> ThrottleDecision:
    user_key = normalize_username(username)
    client_key = (client_key or "unknown")[:64]
    now = timezone.now()
    with transaction.atomic():
        if user_key:
            u = _get_locked(SCOPE_USERNAME, user_key)
            _clear_if_restriction_elapsed(u, now)
            if u.restricted_until and u.restricted_until > now:
                return ThrottleDecision(False, "username_restricted")
        c = _get_locked(SCOPE_CLIENT, client_key)
        _clear_if_restriction_elapsed(c, now)
        if c.restricted_until and c.restricted_until > now:
            return ThrottleDecision(False, "client_restricted")
    return ThrottleDecision(True, "")


def record_login_failure(*, username: str, client_key: str) -> None:
    user_key = normalize_username(username)
    client_key = (client_key or "unknown")[:64]
    user_limit, restriction_seconds, client_limit = _limits()
    now = timezone.now()
    with transaction.atomic():
        if user_key:
            u = _get_locked(SCOPE_USERNAME, user_key)
            _clear_if_restriction_elapsed(u, now)
            if not u.window_started_at or (
                u.restricted_until is None
                and (now - u.window_started_at).total_seconds() > restriction_seconds
            ):
                u.window_started_at = now
                u.failed_count = 0
            u.failed_count = int(u.failed_count) + 1
            if u.failed_count >= user_limit:
                u.restricted_until = now + timedelta(seconds=restriction_seconds)
            u.save(
                update_fields=[
                    "failed_count",
                    "window_started_at",
                    "restricted_until",
                    "updated_at",
                ]
            )

        c = _get_locked(SCOPE_CLIENT, client_key)
        _clear_if_restriction_elapsed(c, now)
        if not c.window_started_at or (
            c.restricted_until is None
            and (now - c.window_started_at).total_seconds() > restriction_seconds
        ):
            c.window_started_at = now
            c.failed_count = 0
        c.failed_count = int(c.failed_count) + 1
        if c.failed_count >= client_limit:
            c.restricted_until = now + timedelta(seconds=restriction_seconds)
        c.save(
            update_fields=[
                "failed_count",
                "window_started_at",
                "restricted_until",
                "updated_at",
            ]
        )
    try:
        from common.security_logging import AUTH_LOGGER, log_security_event

        log_security_event(
            AUTH_LOGGER,
            event="authentication_failed",
            outcome="denied",
            reason="credentials_or_throttle",
        )
    except Exception:  # noqa: BLE001
        pass


def record_login_success(*, username: str, client_key: str) -> None:
    """Clear username failure state after successful authentication."""
    user_key = normalize_username(username)
    if not user_key:
        return
    with transaction.atomic():
        LoginThrottle.objects.filter(scope=SCOPE_USERNAME, key=user_key).update(
            failed_count=0,
            restricted_until=None,
            window_started_at=None,
        )
    try:
        from common.security_logging import AUTH_LOGGER, log_security_event

        log_security_event(
            AUTH_LOGGER,
            event="authentication_succeeded",
            outcome="ok",
            reason="login",
        )
    except Exception:  # noqa: BLE001
        pass
