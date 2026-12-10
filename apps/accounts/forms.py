"""Authentication forms with throttling and generic failure messages (P021-B1)."""

from __future__ import annotations

from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from apps.accounts.login_throttle import (
    is_login_allowed,
    record_login_failure,
    record_login_success,
    resolve_client_key,
)

GENERIC_LOGIN_ERROR = _(
    "Please enter a correct username and password. Note that both fields may be case-sensitive."
)


class ThrottledAuthenticationFormMixin:
    """Shared throttle + generic error behavior for staff and admin login."""

    error_messages = {
        "invalid_login": GENERIC_LOGIN_ERROR,
        "inactive": GENERIC_LOGIN_ERROR,
    }

    def clean(self):
        request = getattr(self, "request", None)
        raw_username = ""
        if hasattr(self, "data"):
            raw_username = self.data.get(self.add_prefix("username"), "") or ""
        client_key = resolve_client_key(request) if request is not None else "unknown"

        decision = is_login_allowed(username=str(raw_username), client_key=client_key)
        if not decision.allowed:
            # Same generic message — do not disclose restriction vs bad password.
            raise ValidationError(
                self.error_messages["invalid_login"],
                code="invalid_login",
                params={"username": self.username_field.verbose_name},
            )

        try:
            cleaned = super().clean()
        except ValidationError:
            # Count only credential/inactive failures (not empty-field field errors
            # raised before authenticate). AuthenticationForm raises invalid_login /
            # inactive after authenticate attempts.
            if str(raw_username).strip():
                record_login_failure(username=str(raw_username), client_key=client_key)
            raise

        user = getattr(self, "user_cache", None)
        if user is not None:
            record_login_success(username=user.get_username(), client_key=client_key)
        return cleaned


class OjasAuthenticationForm(ThrottledAuthenticationFormMixin, AuthenticationForm):
    """Application login form."""

    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username"}),
    )
    password = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        max_length=256,
    )


class OjasAdminAuthenticationForm(ThrottledAuthenticationFormMixin, AdminAuthenticationForm):
    """Django admin login form with the same throttle policy."""

    password = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
        max_length=256,
    )

    def confirm_login_allowed(self, user):
        # Keep inactive check from AuthenticationForm; use generic messaging for
        # non-staff as well (do not reveal account state).
        AuthenticationForm.confirm_login_allowed(self, user)
        if not user.is_staff:
            raise ValidationError(
                self.error_messages["invalid_login"],
                code="invalid_login",
                params={"username": self.username_field.verbose_name},
            )
