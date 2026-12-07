"""Auth session stamping on login (P021-B1)."""

from __future__ import annotations

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
from django.utils import timezone

from apps.accounts.middleware import SESSION_LAST_ACTIVITY_KEY, SESSION_LOGIN_AT_KEY


@receiver(user_logged_in)
def stamp_auth_session(sender, request, user, **kwargs):
    """Set absolute login and activity timestamps after session cycle_key."""
    if request is None or not hasattr(request, "session"):
        return
    now_iso = timezone.now().isoformat()
    request.session[SESSION_LOGIN_AT_KEY] = now_iso
    request.session[SESSION_LAST_ACTIVITY_KEY] = now_iso
