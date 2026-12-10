"""P021-B1 authentication, password and session security tests."""

from __future__ import annotations

from datetime import timedelta

from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    validate_password,
)
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.login_throttle import (
    is_login_allowed,
    record_login_failure,
    resolve_client_key,
)
from apps.accounts.middleware import SESSION_LAST_ACTIVITY_KEY, SESSION_LOGIN_AT_KEY
from apps.accounts.models import LoginThrottle
from apps.accounts.password_validation import MaximumLengthValidator
from apps.enquiries.tests.factories import make_user


class PasswordPolicyTests(TestCase):
    def test_rejects_short_password(self):
        with self.assertRaises(ValidationError):
            MinimumLengthValidator(min_length=15).validate("shortpassword")

    def test_accepts_15_char_password(self):
        validate_password("abcdefghijklmno")

    def test_accepts_64_char_password(self):
        validate_password("A1b2c3d4e5f6g7h8i9j0" + ("x" * 44))

    def test_rejects_common_password(self):
        with self.assertRaises(ValidationError):
            CommonPasswordValidator().validate("password")

    def test_rejects_too_long_password(self):
        with self.assertRaises(ValidationError):
            MaximumLengthValidator(max_length=256).validate("x" * 257)

    def test_existing_short_password_still_authenticates(self):
        make_user(username="legacy_pwd")
        self.assertTrue(self.client.login(username="legacy_pwd", password="pass12345"))


class LoginThrottleTests(TestCase):
    def setUp(self):
        self.user = make_user(username="throttle_user")

    def test_five_failures_restrict_username(self):
        for _ in range(5):
            record_login_failure(username="throttle_user", client_key="10.0.0.1")
        decision = is_login_allowed(username="throttle_user", client_key="10.0.0.1")
        self.assertFalse(decision.allowed)

    def test_restriction_is_temporary(self):
        for _ in range(5):
            record_login_failure(username="throttle_user", client_key="10.0.0.2")
        row = LoginThrottle.objects.get(scope="username", key="throttle_user")
        row.restricted_until = timezone.now() - timedelta(seconds=1)
        row.save(update_fields=["restricted_until"])
        self.assertTrue(is_login_allowed(username="throttle_user", client_key="10.0.0.2").allowed)

    def test_success_clears_username_throttle(self):
        for _ in range(4):
            record_login_failure(username="throttle_user", client_key="10.0.0.3")
        response = self.client.post(
            reverse("login"),
            {"username": "throttle_user", "password": "pass12345"},
        )
        self.assertEqual(response.status_code, 302)
        row = LoginThrottle.objects.filter(scope="username", key="throttle_user").first()
        self.assertTrue(row is None or row.failed_count == 0)

    def test_login_view_blocks_when_restricted(self):
        for _ in range(5):
            self.client.post(
                reverse("login"),
                {"username": "throttle_user", "password": "wrong"},
            )
        response = self.client.post(
            reverse("login"),
            {"username": "throttle_user", "password": "pass12345"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertIn("correct username and password", response.content.decode().lower())

    def test_restricted_attempts_do_not_extend_lock(self):
        for _ in range(5):
            record_login_failure(username="throttle_user", client_key="10.0.0.9")
        row = LoginThrottle.objects.get(scope="username", key="throttle_user")
        until = row.restricted_until
        self.client.post(
            reverse("login"),
            {"username": "throttle_user", "password": "wrong-again"},
        )
        row.refresh_from_db()
        self.assertEqual(row.restricted_until, until)

    def test_client_key_ignores_xff_by_default(self):
        class R:
            META = {
                "REMOTE_ADDR": "203.0.113.10",
                "HTTP_X_FORWARDED_FOR": "198.51.100.1, 203.0.113.10",
            }

        self.assertEqual(resolve_client_key(R()), "203.0.113.10")


class SessionSecurityTests(TestCase):
    def setUp(self):
        self.user = make_user(username="sess_user")

    def test_login_stamps_session_clocks(self):
        self.client.post(
            reverse("login"),
            {"username": "sess_user", "password": "pass12345"},
        )
        session = self.client.session
        self.assertIn(SESSION_LOGIN_AT_KEY, session)
        self.assertIn(SESSION_LAST_ACTIVITY_KEY, session)

    def test_login_rotates_session_key(self):
        self.client.get(reverse("login"))
        before = self.client.session.session_key
        self.client.post(
            reverse("login"),
            {"username": "sess_user", "password": "pass12345"},
        )
        after = self.client.session.session_key
        self.assertTrue(after)
        self.assertNotEqual(before, after)

    def test_idle_timeout_logs_out(self):
        self.client.login(username="sess_user", password="pass12345")
        session = self.client.session
        past = (timezone.now() - timedelta(minutes=31)).isoformat()
        session[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
        session[SESSION_LAST_ACTIVITY_KEY] = past
        session.save()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_absolute_timeout_logs_out(self):
        self.client.login(username="sess_user", password="pass12345")
        session = self.client.session
        past = (timezone.now() - timedelta(hours=13)).isoformat()
        session[SESSION_LOGIN_AT_KEY] = past
        session[SESSION_LAST_ACTIVITY_KEY] = timezone.now().isoformat()
        session.save()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_deactivated_user_session_invalidated(self):
        self.client.login(username="sess_user", password="pass12345")
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_expired_session_blocks_financial_post(self):
        self.client.login(username="sess_user", password="pass12345")
        past = (timezone.now() - timedelta(minutes=31)).isoformat()
        session = self.client.session
        session[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
        session[SESSION_LAST_ACTIVITY_KEY] = past
        session.save()
        response = self.client.post("/finance/reports/", {"report": "overview"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        response = self.client.post(
            reverse("login"),
            {"username": "sess_user", "password": "pass12345"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertIn("correct username and password", response.content.decode().lower())


class RedirectAndLogoutTests(TestCase):
    def setUp(self):
        self.user = make_user(username="redir_user")

    def test_external_next_rejected(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "redir_user",
                "password": "pass12345",
                "next": "https://evil.example/",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("dashboard"))

    def test_safe_next_honoured(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "redir_user",
                "password": "pass12345",
                "next": "/enquiries/",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/enquiries/")

    def test_logout_get_rejected(self):
        self.client.login(username="redir_user", password="pass12345")
        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 405)
        # Still authenticated after rejected GET.
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)

    def test_logout_post_succeeds(self):
        self.client.login(username="redir_user", password="pass12345")
        response = self.client.post(reverse("logout"))
        self.assertEqual(response.status_code, 302)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


@override_settings(SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True)
class CookieSettingTests(TestCase):
    def test_secure_flags_respected_in_settings(self):
        from django.conf import settings as dj_settings

        self.assertTrue(dj_settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(dj_settings.SESSION_COOKIE_SAMESITE, "Lax")
        self.assertEqual(dj_settings.SESSION_COOKIE_AGE, 12 * 60 * 60)
        self.assertEqual(dj_settings.AUTH_SESSION_IDLE_SECONDS, 30 * 60)
        self.assertEqual(dj_settings.AUTH_LOGIN_FAILURE_LIMIT, 5)
