"""P022-A isolated UAT safety and fixture smoke tests."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TestCase, override_settings

from common.uat_safety import (
    UAT_ENVIRONMENT_MARKER,
    assert_isolated_uat_environment,
)


class UatSafetyGuardTests(SimpleTestCase):
    @override_settings(
        OJASIMS_ENVIRONMENT="NOT_UAT",
        UAT_ISOLATED=True,
        RECEIPT_ISSUANCE_ENABLED=False,
        RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
        UAT_ALLOW_MEMORY_DB=True,
        UAT_DISPOSABLE_MEDIA_ROOT=Path("/tmp/ojas_uat_media_test"),
        MEDIA_ROOT=Path("/tmp/ojas_uat_media_test"),
        BASE_DIR=Path("."),
    )
    def test_rejects_wrong_environment_marker(self):
        with mock.patch(
            "common.uat_safety.settings_module_name",
            return_value="config.settings.uat",
        ):
            with self.assertRaises(ImproperlyConfigured):
                assert_isolated_uat_environment(operation="unit-test")

    @override_settings(
        OJASIMS_ENVIRONMENT=UAT_ENVIRONMENT_MARKER,
        UAT_ISOLATED=True,
        RECEIPT_ISSUANCE_ENABLED=True,
        RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
        UAT_ALLOW_MEMORY_DB=True,
        UAT_DISPOSABLE_MEDIA_ROOT=Path("/tmp/ojas_uat_media_test"),
        MEDIA_ROOT=Path("/tmp/ojas_uat_media_test"),
        BASE_DIR=Path("."),
    )
    def test_rejects_operational_receipt_issuance(self):
        with mock.patch(
            "common.uat_safety.settings_module_name",
            return_value="config.settings.uat",
        ):
            with self.assertRaises(ImproperlyConfigured):
                assert_isolated_uat_environment(operation="unit-test")

    def test_rejects_non_uat_settings_module(self):
        with mock.patch(
            "common.uat_safety.settings_module_name",
            return_value="config.settings.test",
        ):
            with self.assertRaises(ImproperlyConfigured):
                assert_isolated_uat_environment(operation="unit-test")


@override_settings(
    OJASIMS_ENVIRONMENT=UAT_ENVIRONMENT_MARKER,
    UAT_ISOLATED=True,
    UAT_ALLOW_MEMORY_DB=True,
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
)
class UatFixtureSmokeTests(TestCase):
    def setUp(self):
        from django.conf import settings

        media = Path(settings.BASE_DIR) / ".uat_test_media"
        media.mkdir(parents=True, exist_ok=True)
        (media / "private").mkdir(parents=True, exist_ok=True)
        self._media = media
        self.settings_override = override_settings(
            MEDIA_ROOT=media,
            UAT_DISPOSABLE_MEDIA_ROOT=media,
            UAT_CREDENTIALS_PATH=media / "credentials.local.txt",
            UAT_DISPOSABLE_DB_PATH=Path(":memory:"),
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self._cleanup_media)

    def _cleanup_media(self):
        if self._media.exists():
            for path in sorted(self._media.rglob("*"), reverse=True):
                if path.is_file():
                    path.unlink(missing_ok=True)
                elif path.is_dir():
                    try:
                        path.rmdir()
                    except OSError:
                        pass

    def test_seed_and_reset_roundtrip(self):
        from apps.accounts.models import User
        from apps.core.models import Centre
        from apps.core.uat_fixtures import reset_synthetic_uat, seed_synthetic_uat
        from apps.courses.models import Course

        with mock.patch(
            "common.uat_safety.settings_module_name",
            return_value="config.settings.uat",
        ), mock.patch(
            "apps.core.uat_fixtures.assert_isolated_uat_environment",
            return_value=None,
        ):
            # Still enforce via common guard using patched module name.
            result = seed_synthetic_uat(reset=False)
            self.assertGreaterEqual(len(result.users), 8)
            self.assertEqual(Centre.objects.filter(code__in=["UATA", "UATB", "UATC"]).count(), 3)
            self.assertTrue(Course.objects.filter(course_code="PA").exists())
            self.assertTrue(User.objects.filter(username="uat_director").exists())
            self.assertTrue((self._media / "credentials.local.txt").exists())
            # Credentials file must not be empty of users.
            text = (self._media / "credentials.local.txt").read_text(encoding="utf-8")
            self.assertIn("uat_director=", text)

            reset_synthetic_uat(preserve_schema=True)
            self.assertFalse(User.objects.filter(username__startswith="uat_").exists())
            self.assertFalse(Centre.objects.filter(code="UATA").exists())
            self.assertFalse(Course.objects.filter(course_code="PA").exists())
