from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    label = "accounts"

    def ready(self):
        # Register login session stamp signal.
        from apps.accounts import signals  # noqa: F401

        # Apply throttled admin login form once apps are loaded.
        from django.contrib import admin

        from apps.accounts.forms import OjasAdminAuthenticationForm

        admin.site.login_form = OjasAdminAuthenticationForm
