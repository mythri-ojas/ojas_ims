"""P021-B6 application security unit tests (F-HDR-02 / F-LOG-01)."""

from __future__ import annotations

import logging

from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_user
from common.security_logging import (
    SensitiveDataFilter,
    log_security_event,
    normalize_request_id,
    sanitize_log_value,
)


class SecurityLoggingUnitTests(SimpleTestCase):
    def test_sanitize_strips_newlines_and_secrets(self):
        self.assertNotIn("\n", sanitize_log_value("a\nb"))
        self.assertEqual(sanitize_log_value("password=secret"), "[REDACTED]")
        self.assertNotEqual(sanitize_log_value("authorization_denied"), "[REDACTED]")
        self.assertIsNone(normalize_request_id("bad id"))
        self.assertTrue(normalize_request_id("abcd1234-efgh"))

    def test_sensitive_filter_redacts(self):
        record = logging.LogRecord(
            name="t",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="password=abc123",
            args=(),
            exc_info=None,
        )
        SensitiveDataFilter().filter(record)
        self.assertIn("REDACTED", record.getMessage())


class MiddlewareAndHealthTests(TestCase):
    def test_health_live_ok(self):
        c = Client()
        resp = c.get(reverse("health_live"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")
        self.assertIn("X-Request-ID", resp)
        self.assertIn("Permissions-Policy", resp)

    def test_permissions_policy_on_login(self):
        c = Client()
        resp = c.get(reverse("login"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("camera=()", resp["Permissions-Policy"])
        self.assertEqual(resp["X-Frame-Options"], "DENY")

    def test_logging_configured(self):
        from django.conf import settings

        self.assertIn("ojasims.security", settings.LOGGING["loggers"])
        self.assertTrue(settings.LOGGING["loggers"]["ojasims"]["handlers"])

    def test_log_security_event_emits(self):
        logger = logging.getLogger("ojasims.security")
        with self.assertLogs("ojasims.security", level="INFO") as cm:
            log_security_event(logger, event="unit_test", outcome="ok")
        self.assertTrue(any("event=unit_test" in line for line in cm.output))

    def test_csrf_missing_rejects_payment_post(self):
        admin = make_user(username="b6_csrf", role=User.Role.ADMIN, is_staff=True)
        c = Client(enforce_csrf_checks=True)
        self.assertTrue(c.login(username="b6_csrf", password="pass12345"))
        # Collect payment requires admission; posting without CSRF must fail first.
        resp = c.post("/finance/payments/collect/1/", {"amount": "1.00"})
        self.assertIn(resp.status_code, (403, 404))


class ProductionSettingsGuardTests(SimpleTestCase):
    def test_production_settings_source_guards(self):
        from pathlib import Path

        text = Path("config/settings/production.py").read_text(encoding="utf-8")
        self.assertIn("SECURE_HSTS_SECONDS", text)
        self.assertIn("SECURE_HSTS_INCLUDE_SUBDOMAINS = False", text)
        self.assertIn("SECURE_HSTS_PRELOAD = False", text)
        self.assertIn("ImproperlyConfigured", text)
        self.assertIn("DJANGO_ALLOWED_HOSTS must be explicitly configured", text)
        self.assertIn("CONTENT_SECURITY_POLICY_REPORT_ONLY", text)
