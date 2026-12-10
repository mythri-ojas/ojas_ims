"""P023-A deployment preparation checks. Isolated settings only."""

from __future__ import annotations

import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.fee_schedules import schedule_activation_is_ready
from apps.finance.models import Expense, ExpenseAttachment
from apps.finance.services import receipt_issuance_is_active

ROOT = Path(__file__).resolve().parents[3]
PDF = b"%PDF-1.4 p023"


class DeploymentConfigurationTests(TestCase):
    def test_build_does_not_migrate_automatically(self):
        text = (ROOT / "build.sh").read_text(encoding="utf-8")
        self.assertNotIn("manage.py migrate", text)
        self.assertIn("collectstatic", text)

    def test_render_blueprint_uses_health_endpoint_and_manual_deploy(self):
        text = (ROOT / "render.yaml").read_text(encoding="utf-8")
        self.assertIn("healthCheckPath: /health/live/", text)
        self.assertIn("autoDeploy: false", text)
        self.assertIn("config.settings.production", text)
        self.assertIn("gunicorn config.wsgi:application", text)
        self.assertNotIn("migrate", text)

    def test_production_settings_require_postgresql_ssl_and_disable_uploads(self):
        text = (ROOT / "config/settings/production.py").read_text(encoding="utf-8")
        self.assertIn("django.db.backends.postgresql", text)
        self.assertIn('sslmode"] = "require"', text)
        self.assertIn("CONN_HEALTH_CHECKS", text)
        self.assertIn("PRIVATE_UPLOADS_ENABLED", text)
        self.assertIn("RECEIPT_ISSUANCE_ENABLED = False", text)
        self.assertIn("DEBUG = False", text)
        self.assertNotIn("sqlite", text.lower())

    def test_postgresql_driver_is_available(self):
        import psycopg2

        self.assertTrue(psycopg2.__version__)

    def test_production_settings_load_with_isolated_safe_values(self):
        env = os.environ.copy()
        env["DJANGO_SETTINGS_MODULE"] = "config.settings.production"
        env["DJANGO_SECRET_KEY"] = "p023-isolated-production-check-secret-value-48"
        env["DJANGO_DEBUG"] = "False"
        env["DJANGO_ALLOWED_HOSTS"] = "ojas-ims.onrender.com"
        env["DJANGO_CSRF_TRUSTED_ORIGINS"] = "https://ojas-ims.onrender.com"
        env["DATABASE_URL"] = (
            "postgresql://ojas:unused@127.0.0.1:1/ojasims_p023?sslmode=require"
        )
        env["RECEIPT_ISSUANCE_ENABLED"] = "True"
        script = (
            "import django\n"
            "django.setup()\n"
            "from django.conf import settings\n"
            "db = settings.DATABASES['default']\n"
            "assert db['ENGINE'] == 'django.db.backends.postgresql'\n"
            "assert db['OPTIONS'].get('sslmode') == 'require'\n"
            "assert db['CONN_HEALTH_CHECKS'] is True\n"
            "assert settings.DEBUG is False\n"
            "assert settings.RECEIPT_ISSUANCE_ENABLED is False\n"
            "assert settings.RECEIPT_EXTERNAL_REGISTER_VERIFIED is False\n"
            "assert settings.RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED is False\n"
            "assert settings.PRIVATE_UPLOADS_ENABLED is False\n"
            "assert settings.SESSION_COOKIE_SECURE is True\n"
            "assert settings.SECURE_SSL_REDIRECT is True\n"
            "print('PRODUCTION_SETTINGS_OK')\n"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("PRODUCTION_SETTINGS_OK", completed.stdout)

    def test_sqlite_database_url_is_rejected_by_production_settings(self):
        env = os.environ.copy()
        env["DJANGO_SETTINGS_MODULE"] = "config.settings.production"
        env["DJANGO_SECRET_KEY"] = "p023-isolated-production-check-secret-value-48"
        env["DJANGO_ALLOWED_HOSTS"] = "ojas-ims.onrender.com"
        env["DJANGO_CSRF_TRUSTED_ORIGINS"] = "https://ojas-ims.onrender.com"
        env["DATABASE_URL"] = "sqlite:///p023-should-not-load.sqlite3"
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                "import django; django.setup()",
            ],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("PostgreSQL", completed.stderr)


class PrivateUploadRestrictionTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="p023_dir", role=User.Role.DIRECTOR, is_staff=True)
        self.centre = create_centre(actor=self.director, code="P023", name="P023 Centre")
        self.category = create_expense_category(
            actor=self.director, name="P023 Category", code="P23"
        )

    def _draft(self, **overrides):
        payload = {
            "actor": self.director,
            "centre": self.centre,
            "category": self.category,
            "title": "P023 expense",
            "expense_date": self.today,
            "vendor_name": "P023 Vendor",
            "amount": Decimal("250.00"),
            "documents_available": False,
            "missing_document_reason": "Durable storage is not configured",
            "funding_classification": Expense.FundingClassification.ORG_OBLIGATION,
            "is_capital": False,
        }
        payload.update(overrides)
        return create_expense_draft(**payload)

    @override_settings(PRIVATE_UPLOADS_ENABLED=False)
    def test_upload_is_rejected_when_private_uploads_are_disabled(self):
        expense = self._draft()
        upload = SimpleUploadedFile("proof.pdf", PDF, content_type="application/pdf")
        with self.assertRaises(ValidationError):
            add_expense_attachment(
                actor=self.director,
                expense=expense,
                upload=upload,
                document_type=ExpenseAttachment.DocumentType.INVOICE,
            )
        self.assertEqual(expense.attachments.count(), 0)

    @override_settings(PRIVATE_UPLOADS_ENABLED=False)
    def test_missing_document_reason_still_allows_ordinary_submit(self):
        expense = self._draft()
        submitted = submit_expense(actor=self.director, expense=expense)
        self.assertEqual(submitted.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)

    @override_settings(PRIVATE_UPLOADS_ENABLED=False)
    def test_already_paid_expense_still_requires_payment_proof(self):
        expense = self._draft(
            title="P023 already paid",
            funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
            missing_document_reason="",
        )
        with self.assertRaises(ValidationError):
            submit_expense(actor=self.director, expense=expense)
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.DRAFT)

    def test_receipt_issuance_and_schedule_activation_remain_disabled(self):
        self.assertFalse(receipt_issuance_is_active())
        self.assertFalse(schedule_activation_is_ready())
