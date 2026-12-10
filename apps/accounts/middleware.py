"""Session idle/absolute lifetime and inactive-user enforcement (P021-B1)."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import SESSION_KEY, logout
from django.contrib.auth.views import redirect_to_login
from django.utils import timezone
from django.utils.dateparse import parse_datetime

SESSION_LOGIN_AT_KEY = "_ojas_auth_login_at"
SESSION_LAST_ACTIVITY_KEY = "_ojas_auth_last_activity"


def _parse_ts(raw: str | None):
    if not raw:
        return None
    dt = parse_datetime(raw)
    if dt is None:
        return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def _redirect_login(request):
    return redirect_to_login(
        next=request.get_full_path(),
        login_url=settings.LOGIN_URL,
    )


class AuthenticationSessionMiddleware:
    """Enforce absolute/idle session lifetime and flush stale auth sessions.

    Inactive accounts are rejected by ModelBackend.get_user(), which leaves
    `_auth_user_id` in the session. Flushing that stale session prevents
    reactivation from silently restoring access — without an extra per-request
    User EXISTS query on healthy authenticated traffic.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        authenticated = user is not None and getattr(user, "is_authenticated", False)

        if authenticated:
            if self._terminate_if_required(request, user):
                return _redirect_login(request)
        elif SESSION_KEY in request.session:
            # Stale auth cookie (deactivated/missing user, backend rejection).
            request.session.flush()
            if request.method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
                return _redirect_login(request)

        response = self.get_response(request)
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            now = timezone.now()
            # Throttle activity writes to avoid a session UPDATE on every request
            # (preserves existing list/dashboard query budgets).
            last = _parse_ts(request.session.get(SESSION_LAST_ACTIVITY_KEY))
            if last is None or (now - last).total_seconds() >= 60:
                request.session[SESSION_LAST_ACTIVITY_KEY] = now.isoformat()
            if SESSION_LOGIN_AT_KEY not in request.session:
                request.session[SESSION_LOGIN_AT_KEY] = now.isoformat()
        return response

    def _terminate_if_required(self, request, user) -> bool:
        # Cheap in-memory guard (ModelBackend already excludes inactive users;
        # this covers non-default backends without an extra DB round-trip).
        if not getattr(user, "is_active", True):
            logout(request)
            return True

        now = timezone.now()
        idle_seconds = int(getattr(settings, "AUTH_SESSION_IDLE_SECONDS", 30 * 60))
        absolute_seconds = int(
            getattr(settings, "AUTH_SESSION_ABSOLUTE_SECONDS", 12 * 60 * 60)
        )

        login_at = _parse_ts(request.session.get(SESSION_LOGIN_AT_KEY))
        last_activity = _parse_ts(request.session.get(SESSION_LAST_ACTIVITY_KEY))

        if login_at is None:
            request.session[SESSION_LOGIN_AT_KEY] = now.isoformat()
            login_at = now

        if last_activity is None:
            request.session[SESSION_LAST_ACTIVITY_KEY] = now.isoformat()
            last_activity = now

        if now - login_at > timedelta(seconds=absolute_seconds):
            logout(request)
            return True
        if now - last_activity > timedelta(seconds=idle_seconds):
            logout(request)
            return True
        return False
