"""Authentication views (P021-B1)."""

from __future__ import annotations

from django.contrib.auth.views import LoginView

from apps.accounts.forms import OjasAuthenticationForm


class OjasLoginView(LoginView):
    """Application login with throttled form and safe redirect handling."""

    template_name = "registration/login.html"
    authentication_form = OjasAuthenticationForm
    redirect_authenticated_user = True
