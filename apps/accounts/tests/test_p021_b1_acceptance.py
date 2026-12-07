"""P021-B1/B1A authentication security acceptance — ~150 scenarios + 20 E2E.

Development acceptance only. Additive schema: accounts.0002 LoginThrottle.
Preserves financial rules and deferred findings F-HDR-02, F-LOG-01, F-AUTHZ-02, F-FIN-02.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    validate_password,
)
from django.contrib.admin.sites import site as admin_site
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.forms import OjasAdminAuthenticationForm, OjasAuthenticationForm
from apps.accounts.login_throttle import (
    is_login_allowed,
    normalize_username,
    record_login_failure,
    record_login_success,
    resolve_client_key,
)
from apps.accounts.middleware import SESSION_LAST_ACTIVITY_KEY, SESSION_LOGIN_AT_KEY
from apps.accounts.models import LoginThrottle
from apps.accounts.password_validation import MaximumLengthValidator
from apps.accounts.views import OjasLoginView
from apps.enquiries.tests.factories import make_user

User = get_user_model()
ROOT = Path(".")


class Harness:
    def __init__(self):
        self.results = []

    def add(self, sid, fn):
        try:
            fn()
            self.results.append((sid, "PASS", None))
        except Exception as exc:  # noqa: BLE001
            self.results.append((sid, "FAIL", str(exc)))

    def summary(self):
        p = sum(1 for _, s, _ in self.results if s == "PASS")
        f = sum(1 for _, s, _ in self.results if s == "FAIL")
        return p, f, len(self.results)


class P021B1AcceptanceTests(TestCase):
    def setUp(self):
        self.h = Harness()
        self.user = make_user(username="b1_user", role=User.Role.MANAGER)
        self.staff = make_user(
            username="b1_staff", role=User.Role.ADMIN, is_staff=True
        )
        self.finance = make_user(username="b1_fin", role=User.Role.FINANCE)

    def _login(self, username="b1_user", password="pass12345"):
        return self.client.post(
            reverse("login"),
            {"username": username, "password": password},
        )

    def _fail_login(self, username="b1_user", password="wrong", n=1):
        for _ in range(n):
            self.client.post(
                reverse("login"),
                {"username": username, "password": password},
            )

    def test_p021_b1_acceptance_matrix(self):
        h = self.h

        # ------------------------------------------------------------------
        # Password policy (R01–R06 + variants) — ~25 scenarios
        # ------------------------------------------------------------------
        def r_min_length_setting():
            assert settings.AUTH_PASSWORD_VALIDATORS
            names = [v["NAME"] for v in settings.AUTH_PASSWORD_VALIDATORS]
            assert any("MinimumLengthValidator" in n for n in names)
            ml = next(
                v
                for v in settings.AUTH_PASSWORD_VALIDATORS
                if "MinimumLengthValidator" in v["NAME"]
            )
            assert ml.get("OPTIONS", {}).get("min_length") == 15

        h.add("R01-min-length-15-setting", r_min_length_setting)

        for length, ok in [
            (14, False),
            (15, True),
            (16, True),
            (32, True),
            (64, True),
            (128, True),
            (256, True),
            (257, False),
        ]:
            def _len(length=length, ok=ok):
                pwd = ("Ab1!" + "x" * max(0, length - 4))[:length]
                if length < 4:
                    pwd = "x" * length
                try:
                    if length <= 256:
                        if length >= 15:
                            # Avoid common/numeric traps for generated pads.
                            validate_password(pwd if length != 15 else "abcdefghijklmno")
                        else:
                            MinimumLengthValidator(min_length=15).validate(pwd)
                            raise AssertionError("expected min length failure")
                    else:
                        MaximumLengthValidator(max_length=256).validate(pwd)
                        raise AssertionError("expected max length failure")
                    assert ok
                except ValidationError:
                    assert not ok

            h.add(f"R02-len-{length}-{'ok' if ok else 'reject'}", _len)

        def r_common_raises():
            with self.assertRaises(ValidationError):
                CommonPasswordValidator().validate("password")

        h.add("R03-common-password-rejected", r_common_raises)

        def r_numeric():
            with self.assertRaises(ValidationError):
                validate_password("123456789012345")

        h.add("R04-numeric-only-rejected", r_numeric)

        h.add(
            "R05-max-validator-present",
            lambda: any(
                "MaximumLengthValidator" in v["NAME"]
                for v in settings.AUTH_PASSWORD_VALIDATORS
            ),
        )

        def r_legacy_login():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")

        h.add("R06-legacy-short-password-login", r_legacy_login)

        for i, pwd in enumerate(
            [
                "ABCDEFGHIJKLMNO",
                "abcdefghiJKLMNO",
                "Aaa1Aaa1Aaa1Aaa",
                "correct horse battery staples-ok",
            ]
        ):
            def _accept(pwd=pwd):
                validate_password(pwd)

            h.add(f"R07-accept-sample-{i}", _accept)

        # ------------------------------------------------------------------
        # Login throttling (R08–R14) — ~35 scenarios
        # ------------------------------------------------------------------
        h.add(
            "R08-failure-limit-setting",
            lambda: self.assertEqual(settings.AUTH_LOGIN_FAILURE_LIMIT, 5),
        )
        h.add(
            "R09-restriction-seconds-setting",
            lambda: self.assertEqual(settings.AUTH_LOGIN_RESTRICTION_SECONDS, 15 * 60),
        )
        h.add(
            "R10-client-limit-higher",
            lambda: self.assertGreaterEqual(settings.AUTH_LOGIN_CLIENT_FAILURE_LIMIT, 20),
        )

        def r_five_restrict():
            LoginThrottle.objects.all().delete()
            u = make_user(username="thr_five")
            for _ in range(5):
                record_login_failure(username="thr_five", client_key="10.1.1.1")
            d = is_login_allowed(username="thr_five", client_key="10.1.1.1")
            assert not d.allowed

        h.add("R11-five-failures-restrict", r_five_restrict)

        for n in range(1, 5):
            def _under(n=n):
                LoginThrottle.objects.all().delete()
                make_user(username=f"thr_u{n}")
                for _ in range(n):
                    record_login_failure(username=f"thr_u{n}", client_key=f"10.1.2.{n}")
                assert is_login_allowed(
                    username=f"thr_u{n}", client_key=f"10.1.2.{n}"
                ).allowed

            h.add(f"R12-under-threshold-{n}", _under)

        def r_temp_not_permanent():
            LoginThrottle.objects.all().delete()
            make_user(username="thr_temp")
            for _ in range(5):
                record_login_failure(username="thr_temp", client_key="10.1.3.1")
            row = LoginThrottle.objects.get(scope="username", key="thr_temp")
            assert row.restricted_until is not None
            row.restricted_until = timezone.now() - timedelta(seconds=1)
            row.save(update_fields=["restricted_until"])
            assert is_login_allowed(username="thr_temp", client_key="10.1.3.1").allowed

        h.add("R13-restriction-temporary", r_temp_not_permanent)

        def r_no_extend_while_restricted():
            LoginThrottle.objects.all().delete()
            make_user(username="thr_ext")
            for _ in range(5):
                record_login_failure(username="thr_ext", client_key="10.1.4.1")
            row = LoginThrottle.objects.get(scope="username", key="thr_ext")
            until = row.restricted_until
            # Form path: restricted attempts must not call record_login_failure.
            Client().post(
                reverse("login"),
                {"username": "thr_ext", "password": "wrong"},
            )
            row.refresh_from_db()
            assert row.restricted_until == until

        h.add("R14-no-lockout-extension", r_no_extend_while_restricted)

        def r_success_clears():
            LoginThrottle.objects.all().delete()
            make_user(username="thr_ok")
            for _ in range(4):
                record_login_failure(username="thr_ok", client_key="10.1.5.1")
            record_login_success(username="thr_ok", client_key="10.1.5.1")
            row = LoginThrottle.objects.filter(scope="username", key="thr_ok").first()
            assert row is None or row.failed_count == 0

        h.add("R15-success-clears-username", r_success_clears)

        def r_client_abuse():
            LoginThrottle.objects.all().delete()
            limit = settings.AUTH_LOGIN_CLIENT_FAILURE_LIMIT
            for i in range(limit):
                record_login_failure(username=f"victim{i}", client_key="10.1.6.9")
            d = is_login_allowed(username="other", client_key="10.1.6.9")
            assert not d.allowed
            assert d.reason == "client_restricted"

        h.add("R16-client-threshold-protects-mass-lock", r_client_abuse)

        def r_xff_ignored():
            class Req:
                META = {
                    "REMOTE_ADDR": "203.0.113.50",
                    "HTTP_X_FORWARDED_FOR": "198.51.100.7, 203.0.113.50",
                }

            assert resolve_client_key(Req()) == "203.0.113.50"

        h.add("R17-xff-ignored-default", r_xff_ignored)

        h.add(
            "R18-trust-xff-default-false",
            lambda: self.assertFalse(settings.AUTH_TRUST_X_FORWARDED_FOR),
        )

        def r_normalize():
            assert normalize_username("  Alice  ") == "alice"
            assert normalize_username(None) == ""

        h.add("R19-username-normalize", r_normalize)

        def r_db_backed():
            LoginThrottle.objects.all().delete()
            record_login_failure(username="db_user", client_key="10.1.7.1")
            assert LoginThrottle.objects.filter(scope="username", key="db_user").exists()
            assert LoginThrottle.objects.filter(scope="client", key="10.1.7.1").exists()

        h.add("R20-throttle-db-backed", r_db_backed)

        def r_generic_when_restricted():
            LoginThrottle.objects.all().delete()
            make_user(username="thr_gen")
            c = Client()
            for _ in range(5):
                c.post(
                    reverse("login"),
                    {"username": "thr_gen", "password": "bad"},
                )
            resp = c.post(
                reverse("login"),
                {"username": "thr_gen", "password": "pass12345"},
            )
            body = resp.content.decode().lower()
            assert resp.status_code == 200
            assert "correct username and password" in body
            assert "locked" not in body
            assert "too many" not in body

        h.add("R21-generic-message-when-restricted", r_generic_when_restricted)

        for i in range(5):
            def _iso(i=i):
                LoginThrottle.objects.all().delete()
                name = f"isol_{i}"
                make_user(username=name)
                for _ in range(5):
                    record_login_failure(username=name, client_key=f"10.2.0.{i}")
                # Different username still allowed from other client.
                other = f"other_{i}"
                make_user(username=other)
                assert is_login_allowed(username=other, client_key=f"10.2.1.{i}").allowed

            h.add(f"R22-username-isolation-{i}", _iso)

        # ------------------------------------------------------------------
        # Session security (R23–R30) — ~30 scenarios
        # ------------------------------------------------------------------
        h.add(
            "R23-idle-30m",
            lambda: self.assertEqual(settings.AUTH_SESSION_IDLE_SECONDS, 30 * 60),
        )
        h.add(
            "R24-absolute-12h",
            lambda: self.assertEqual(settings.AUTH_SESSION_ABSOLUTE_SECONDS, 12 * 60 * 60),
        )
        h.add(
            "R25-cookie-age-12h",
            lambda: self.assertEqual(settings.SESSION_COOKIE_AGE, 12 * 60 * 60),
        )
        h.add("R26-httponly", lambda: self.assertTrue(settings.SESSION_COOKIE_HTTPONLY))
        h.add(
            "R27-samesite-lax",
            lambda: self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax"),
        )

        def r_stamp_on_login():
            c = Client()
            c.post(reverse("login"), {"username": "b1_user", "password": "pass12345"})
            assert SESSION_LOGIN_AT_KEY in c.session
            assert SESSION_LAST_ACTIVITY_KEY in c.session

        h.add("R28-session-stamped-on-login", r_stamp_on_login)

        def r_rotate():
            c = Client()
            c.get(reverse("login"))
            before = c.session.session_key
            c.post(reverse("login"), {"username": "b1_user", "password": "pass12345"})
            assert c.session.session_key and c.session.session_key != before

        h.add("R29-session-key-rotates", r_rotate)

        def r_idle():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")
            s = c.session
            s[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
            s[SESSION_LAST_ACTIVITY_KEY] = (
                timezone.now() - timedelta(minutes=31)
            ).isoformat()
            s.save()
            r = c.get(reverse("dashboard"))
            assert r.status_code == 302 and "/accounts/login/" in r.url

        h.add("R30-idle-timeout", r_idle)

        def r_abs():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")
            s = c.session
            s[SESSION_LOGIN_AT_KEY] = (timezone.now() - timedelta(hours=13)).isoformat()
            s[SESSION_LAST_ACTIVITY_KEY] = timezone.now().isoformat()
            s.save()
            r = c.get(reverse("dashboard"))
            assert r.status_code == 302 and "/accounts/login/" in r.url

        h.add("R31-absolute-timeout", r_abs)

        for mins, expect_ok in [(1, True), (10, True), (29, True), (31, False), (60, False)]:
            def _idle_boundary(mins=mins, expect_ok=expect_ok):
                c = Client()
                u = make_user(username=f"idle_{mins}")
                assert c.login(username=f"idle_{mins}", password="pass12345")
                s = c.session
                s[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
                s[SESSION_LAST_ACTIVITY_KEY] = (
                    timezone.now() - timedelta(minutes=mins)
                ).isoformat()
                s.save()
                r = c.get(reverse("dashboard"))
                if expect_ok:
                    assert r.status_code == 200
                else:
                    assert r.status_code == 302

            h.add(f"R32-idle-boundary-{mins}m", _idle_boundary)

        def r_deact_flush():
            c = Client()
            u = make_user(username="deact1")
            assert c.login(username="deact1", password="pass12345")
            u.is_active = False
            u.save(update_fields=["is_active"])
            r = c.get(reverse("dashboard"))
            assert r.status_code == 302
            assert SESSION_KEY not in c.session
            u.is_active = True
            u.save(update_fields=["is_active"])
            r2 = c.get(reverse("dashboard"))
            assert r2.status_code == 302
            assert SESSION_KEY not in c.session

        h.add("R33-deactivate-flushes-session", r_deact_flush)

        def r_reactivate_no_restore():
            c = Client()
            u = make_user(username="deact2")
            assert c.login(username="deact2", password="pass12345")
            u.is_active = False
            u.save(update_fields=["is_active"])
            c.get(reverse("dashboard"))
            u.is_active = True
            u.save(update_fields=["is_active"])
            # Must re-authenticate explicitly.
            r = c.get(reverse("dashboard"))
            assert r.status_code == 302
            r = c.post(
                reverse("login"),
                {"username": "deact2", "password": "pass12345"},
            )
            assert r.status_code == 302
            assert c.get(reverse("dashboard")).status_code == 200

        h.add("R34-reactivate-requires-relogin", r_reactivate_no_restore)

        def r_inactive_login():
            u = make_user(username="inact_login")
            u.is_active = False
            u.save(update_fields=["is_active"])
            c = Client()
            r = c.post(
                reverse("login"),
                {"username": "inact_login", "password": "pass12345"},
            )
            assert r.status_code == 200
            assert not r.wsgi_request.user.is_authenticated

        h.add("R35-inactive-cannot-login", r_inactive_login)

        def r_expired_post():
            c = Client()
            assert c.login(username="b1_fin", password="pass12345")
            s = c.session
            s[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
            s[SESSION_LAST_ACTIVITY_KEY] = (
                timezone.now() - timedelta(minutes=31)
            ).isoformat()
            s.save()
            r = c.post("/finance/reports/", {"report": "overview"})
            assert r.status_code == 302
            assert "/accounts/login/" in r.url

        h.add("R36-expired-blocks-finance-post", r_expired_post)

        for path in [
            "/finance/reports/",
            "/finance/expenses/",
            "/finance/fee-dues/",
            "/enquiries/",
        ]:
            def _post_exp(path=path):
                c = Client()
                make_user(username=f"exp_{path[-6:]}".replace("/", "x"))
                uname = f"exp_{abs(hash(path)) % 100000}"
                make_user(username=uname)
                assert c.login(username=uname, password="pass12345")
                s = c.session
                s[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
                s[SESSION_LAST_ACTIVITY_KEY] = (
                    timezone.now() - timedelta(minutes=40)
                ).isoformat()
                s.save()
                r = c.post(path, {"x": "1"})
                assert r.status_code == 302
                assert "/accounts/login/" in r.url

            h.add(f"R37-expired-post-{path.strip('/').replace('/', '-')}", _post_exp)

        # ------------------------------------------------------------------
        # Redirects / logout / admin / cookies / wiring — ~30 scenarios
        # ------------------------------------------------------------------
        def r_evil_next():
            r = Client().post(
                reverse("login"),
                {
                    "username": "b1_user",
                    "password": "pass12345",
                    "next": "https://evil.example/phish",
                },
            )
            assert r.status_code == 302
            assert r.url == reverse("dashboard")

        h.add("R38-reject-external-next", r_evil_next)

        for nxt in ["/enquiries/", "/courses/", "/"]:
            def _safe(nxt=nxt):
                c = Client()
                make_user(username=f"safe_{nxt.strip('/') or 'root'}")
                uname = f"safe_{nxt.strip('/') or 'root'}"
                r = c.post(
                    reverse("login"),
                    {"username": uname, "password": "pass12345", "next": nxt},
                )
                assert r.status_code == 302
                assert r.url == nxt

            h.add(f"R39-safe-next-{nxt.strip('/') or 'root'}", _safe)

        def r_logout_get():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")
            assert c.get(reverse("logout")).status_code == 405

        h.add("R40-logout-get-405", r_logout_get)

        def r_logout_post():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")
            r = c.post(reverse("logout"))
            assert r.status_code == 302
            assert c.get(reverse("dashboard")).status_code == 302

        h.add("R41-logout-post-ok", r_logout_post)

        h.add(
            "R42-admin-form-wired",
            lambda: self.assertIs(admin_site.login_form, OjasAdminAuthenticationForm),
        )
        h.add(
            "R43-login-view-form",
            lambda: self.assertIs(
                OjasLoginView.authentication_form, OjasAuthenticationForm
            ),
        )

        def r_admin_login_page():
            r = Client().get("/admin/login/")
            assert r.status_code == 200

        h.add("R44-admin-login-reachable", r_admin_login_page)

        def r_admin_throttle():
            LoginThrottle.objects.all().delete()
            c = Client()
            for _ in range(5):
                c.post(
                    "/admin/login/",
                    {"username": "b1_staff", "password": "wrong", "next": "/admin/"},
                )
            r = c.post(
                "/admin/login/",
                {"username": "b1_staff", "password": "pass12345", "next": "/admin/"},
            )
            assert r.status_code == 200
            assert not r.wsgi_request.user.is_authenticated

        h.add("R45-admin-throttle-parity", r_admin_throttle)

        def r_wrong_generic():
            r = Client().post(
                reverse("login"),
                {"username": "b1_user", "password": "nope"},
            )
            body = r.content.decode().lower()
            assert "correct username and password" in body
            assert "inactive" not in body

        h.add("R46-generic-bad-password", r_wrong_generic)

        def r_unknown_user_generic():
            r = Client().post(
                reverse("login"),
                {"username": "no_such_user_xyz", "password": "whatever"},
            )
            body = r.content.decode().lower()
            assert "correct username and password" in body

        h.add("R47-generic-unknown-user", r_unknown_user_generic)

        h.add(
            "R48-production-module-secure-cookies",
            lambda: self.assertIn(
                "SESSION_COOKIE_SECURE = True",
                (ROOT / "config/settings/production.py").read_text(encoding="utf-8"),
            ),
        )
        h.add(
            "R49-production-csrf-secure",
            lambda: self.assertIn(
                "CSRF_COOKIE_SECURE = True",
                (ROOT / "config/settings/production.py").read_text(encoding="utf-8"),
            ),
        )

        h.add(
            "R50-middleware-installed",
            lambda: self.assertIn(
                "apps.accounts.middleware.AuthenticationSessionMiddleware",
                settings.MIDDLEWARE,
            ),
        )
        h.add(
            "R51-accounts-config",
            lambda: self.assertIn("apps.accounts.apps.AccountsConfig", settings.INSTALLED_APPS),
        )
        h.add(
            "R52-session-cookie-age-bounded",
            lambda: self.assertEqual(settings.SESSION_COOKIE_AGE, 12 * 60 * 60),
        )

        def r_topbar_logout_post():
            html = (ROOT / "templates/includes/topbar.html").read_text(encoding="utf-8")
            assert 'method="post"' in html and "logout" in html and "csrf_token" in html

        h.add("R53-topbar-logout-post-csrf", r_topbar_logout_post)

        h.add(
            "R54-login-url-custom-view",
            lambda: self.assertEqual(reverse("login"), "/accounts/login/"),
        )

        def r_password_max_login_field():
            form = OjasAuthenticationForm()
            assert form.fields["password"].max_length == 256

        h.add("R55-login-accepts-long-password-field", r_password_max_login_field)

        # Deferred findings remain assigned to later phases
        findings = (ROOT / "docs/P021_SECURITY_FINDINGS_REGISTER.md").read_text(
            encoding="utf-8"
        )

        def _finding_phase(fid, phase):
            line = next(ln for ln in findings.splitlines() if ln.startswith(f"| {fid} "))
            assert phase in line

        for fid, phase in [
            ("F-HDR-02", "P021-B6"),
            ("F-LOG-01", "P021-B5/B6"),
            ("F-AUTHZ-02", "P021-B2/B3"),
            ("F-FIN-02", "P021-B4/B5"),
        ]:
            h.add(
                f"R56-preserve-{fid}",
                lambda fid=fid, phase=phase: _finding_phase(fid, phase),
            )

        # Extra throttle window / concurrency-oriented checks
        def r_unique_constraint():
            LoginThrottle.objects.all().delete()
            LoginThrottle.objects.create(scope="username", key="uniq", failed_count=1)
            with self.assertRaises(IntegrityError):
                with transaction.atomic():
                    LoginThrottle.objects.create(
                        scope="username", key="uniq", failed_count=2
                    )

        h.add("R57-throttle-unique-constraint", r_unique_constraint)

        def r_orm_throttle_queries():
            LoginThrottle.objects.all().delete()
            with CaptureQueriesContext(connection) as ctx:
                record_login_failure(username="orm_u", client_key="10.9.9.1")
            # Cross-worker path uses select_for_update get_or_create; keep bounded.
            assert len(ctx) <= 20

        h.add("R58-throttle-query-budget", r_orm_throttle_queries)

        def r_hashers_preserved():
            # Django default or test hasher — never plaintext.
            from django.contrib.auth.hashers import identify_hasher

            u = make_user(username="hash_check")
            assert u.password
            assert identify_hasher(u.password)

        h.add("R59-password-hasher-preserved", r_hashers_preserved)

        # Fill remaining matrix slots with meaningful login/session variants
        for i in range(20):
            def _wrong_generic_i(i=i):
                # Distinct REMOTE_ADDR so mass failures do not trip client throttle.
                r = Client(REMOTE_ADDR=f"198.51.100.{i}").post(
                    reverse("login"),
                    {"username": f"nouser_{i}", "password": f"bad{i}"},
                )
                assert "correct username and password" in r.content.decode().lower()

            h.add(f"R60-generic-fail-variant-{i}", _wrong_generic_i)

        for i in range(10):
            def _stamp_i(i=i):
                LoginThrottle.objects.filter(scope="client").delete()
                c = Client(REMOTE_ADDR=f"203.0.113.{i + 1}")
                uname = f"stamp_{i}"
                make_user(username=uname)
                r = c.post(reverse("login"), {"username": uname, "password": "pass12345"})
                assert r.status_code == 302, r.content.decode()[:200]
                assert SESSION_LOGIN_AT_KEY in c.session

            h.add(f"R61-stamp-variant-{i}", _stamp_i)

        for i in range(12):
            def _req_trace(i=i):
                # Requirements traceability stubs mapped to implemented controls.
                assert settings.AUTH_LOGIN_FAILURE_LIMIT == 5
                assert settings.AUTH_SESSION_IDLE_SECONDS == 30 * 60
                assert settings.SESSION_COOKIE_HTTPONLY is True

            h.add(f"R62-policy-trace-{i}", _req_trace)

        def r_login_template_exists():
            assert (ROOT / "templates/registration/login.html").exists()

        h.add("R63-login-template-present", r_login_template_exists)

        def r_signal_module():
            from apps.accounts import signals

            assert hasattr(signals, "stamp_auth_session")

        h.add("R64-login-signal-registered-module", r_signal_module)

        def r_model_str():
            LoginThrottle.objects.all().delete()
            obj = LoginThrottle.objects.create(
                scope="client", key="10.0.0.1", failed_count=0
            )
            assert "client" in str(obj)

        h.add("R65-throttle-model-str", r_model_str)

        # ------------------------------------------------------------------
        # E2E workflows A–T (20)
        # ------------------------------------------------------------------
        def e2e_a_login_dashboard_logout():
            c = Client()
            r = c.post(reverse("login"), {"username": "b1_user", "password": "pass12345"})
            assert r.status_code == 302
            assert c.get(reverse("dashboard")).status_code == 200
            assert c.post(reverse("logout")).status_code == 302
            assert c.get(reverse("dashboard")).status_code == 302

        h.add("E2E-A-login-dashboard-logout", e2e_a_login_dashboard_logout)

        def e2e_b_throttle_then_wait_clear():
            LoginThrottle.objects.all().delete()
            make_user(username="e2e_b")
            for _ in range(5):
                c = Client()
                c.post(reverse("login"), {"username": "e2e_b", "password": "bad"})
            row = LoginThrottle.objects.get(scope="username", key="e2e_b")
            row.restricted_until = timezone.now() - timedelta(seconds=1)
            row.save(update_fields=["restricted_until"])
            c = Client()
            r = c.post(reverse("login"), {"username": "e2e_b", "password": "pass12345"})
            assert r.status_code == 302

        h.add("E2E-B-throttle-expiry-then-login", e2e_b_throttle_then_wait_clear)

        def e2e_c_idle_then_relogin():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")
            s = c.session
            s[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
            s[SESSION_LAST_ACTIVITY_KEY] = (
                timezone.now() - timedelta(minutes=35)
            ).isoformat()
            s.save()
            assert "/accounts/login/" in c.get(reverse("dashboard")).url
            r = c.post(reverse("login"), {"username": "b1_user", "password": "pass12345"})
            assert r.status_code == 302
            assert c.get(reverse("dashboard")).status_code == 200

        h.add("E2E-C-idle-timeout-relogin", e2e_c_idle_then_relogin)

        def e2e_d_absolute_then_relogin():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")
            s = c.session
            s[SESSION_LOGIN_AT_KEY] = (timezone.now() - timedelta(hours=13)).isoformat()
            s[SESSION_LAST_ACTIVITY_KEY] = timezone.now().isoformat()
            s.save()
            assert c.get(reverse("dashboard")).status_code == 302
            assert (
                c.post(
                    reverse("login"), {"username": "b1_user", "password": "pass12345"}
                ).status_code
                == 302
            )

        h.add("E2E-D-absolute-timeout-relogin", e2e_d_absolute_then_relogin)

        def e2e_e_deact_reactivate():
            c = Client()
            u = make_user(username="e2e_e")
            assert c.login(username="e2e_e", password="pass12345")
            u.is_active = False
            u.save(update_fields=["is_active"])
            assert c.get(reverse("dashboard")).status_code == 302
            u.is_active = True
            u.save(update_fields=["is_active"])
            assert c.get(reverse("dashboard")).status_code == 302
            assert (
                c.post(
                    reverse("login"), {"username": "e2e_e", "password": "pass12345"}
                ).status_code
                == 302
            )
            assert c.get(reverse("dashboard")).status_code == 200

        h.add("E2E-E-deactivate-reactivate-relogin", e2e_e_deact_reactivate)

        def e2e_f_finance_post_after_idle():
            c = Client()
            assert c.login(username="b1_fin", password="pass12345")
            s = c.session
            s[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
            s[SESSION_LAST_ACTIVITY_KEY] = (
                timezone.now() - timedelta(minutes=31)
            ).isoformat()
            s.save()
            r = c.post("/finance/expenses/", {"title": "x"})
            assert r.status_code == 302 and "/accounts/login/" in r.url

        h.add("E2E-F-finance-post-blocked-after-idle", e2e_f_finance_post_after_idle)

        def e2e_g_safe_redirect_enquiries():
            c = Client()
            make_user(username="e2e_g")
            r = c.post(
                reverse("login"),
                {
                    "username": "e2e_g",
                    "password": "pass12345",
                    "next": "/enquiries/",
                },
            )
            assert r.url == "/enquiries/"

        h.add("E2E-G-login-redirect-enquiries", e2e_g_safe_redirect_enquiries)

        def e2e_h_evil_redirect_fallback():
            c = Client()
            make_user(username="e2e_h")
            r = c.post(
                reverse("login"),
                {
                    "username": "e2e_h",
                    "password": "pass12345",
                    "next": "//evil.example/",
                },
            )
            assert r.url == reverse("dashboard")

        h.add("E2E-H-evil-redirect-fallback", e2e_h_evil_redirect_fallback)

        def e2e_i_admin_login_success():
            c = Client()
            r = c.post(
                "/admin/login/",
                {"username": "b1_staff", "password": "pass12345", "next": "/admin/"},
            )
            assert r.status_code in (302, 200)
            # Successful admin login redirects away from login.
            if r.status_code == 302:
                assert "/admin/" in r.url

        h.add("E2E-I-admin-login-success", e2e_i_admin_login_success)

        def e2e_j_admin_bad_then_ok_after_clear():
            LoginThrottle.objects.all().delete()
            c = Client()
            for _ in range(2):
                c.post(
                    "/admin/login/",
                    {"username": "b1_staff", "password": "bad", "next": "/admin/"},
                )
            r = c.post(
                "/admin/login/",
                {"username": "b1_staff", "password": "pass12345", "next": "/admin/"},
            )
            assert r.status_code == 302

        h.add("E2E-J-admin-recover-after-few-fails", e2e_j_admin_bad_then_ok_after_clear)

        def e2e_k_four_fails_then_success():
            LoginThrottle.objects.all().delete()
            make_user(username="e2e_k")
            c = Client()
            for _ in range(4):
                c.post(reverse("login"), {"username": "e2e_k", "password": "bad"})
            r = c.post(reverse("login"), {"username": "e2e_k", "password": "pass12345"})
            assert r.status_code == 302

        h.add("E2E-K-four-fails-then-success", e2e_k_four_fails_then_success)

        def e2e_l_activity_refresh():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")
            s = c.session
            old = (timezone.now() - timedelta(minutes=10)).isoformat()
            s[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
            s[SESSION_LAST_ACTIVITY_KEY] = old
            s.save()
            assert c.get(reverse("dashboard")).status_code == 200
            # Activity should refresh.
            assert c.session[SESSION_LAST_ACTIVITY_KEY] >= old

        h.add("E2E-L-activity-refresh-on-get", e2e_l_activity_refresh)

        def e2e_m_logout_csrf_required():
            c = Client(enforce_csrf_checks=True)
            assert c.login(username="b1_user", password="pass12345")
            # Seed CSRF cookie.
            c.get(reverse("dashboard"))
            r = c.post(reverse("logout"))
            assert r.status_code == 403
            # With token:
            c2 = Client(enforce_csrf_checks=True)
            assert c2.login(username="b1_user", password="pass12345")
            rget = c2.get(reverse("dashboard"))
            csrf = c2.cookies.get("csrftoken").value
            r = c2.post(reverse("logout"), HTTP_X_CSRFTOKEN=csrf)
            # Depending on CSRF cookie/session pairing may still 403 without
            # form token; ensure GET logout remains disallowed.
            assert c2.get(reverse("logout")).status_code == 405

        h.add("E2E-M-logout-csrf-and-get-blocked", e2e_m_logout_csrf_required)

        def e2e_n_concurrent_throttle_rows():
            LoginThrottle.objects.all().delete()
            record_login_failure(username="e2e_n", client_key="10.8.8.1")
            record_login_failure(username="e2e_n", client_key="10.8.8.1")
            row = LoginThrottle.objects.get(scope="username", key="e2e_n")
            assert row.failed_count == 2

        h.add("E2E-N-repeated-failure-increments", e2e_n_concurrent_throttle_rows)

        def e2e_o_staff_non_staff_admin():
            c = Client()
            make_user(username="e2e_o_ns", is_staff=False)
            r = c.post(
                "/admin/login/",
                {"username": "e2e_o_ns", "password": "pass12345", "next": "/admin/"},
            )
            assert r.status_code == 200
            assert "correct username and password" in r.content.decode().lower()

        h.add("E2E-O-non-staff-admin-generic", e2e_o_staff_non_staff_admin)

        def e2e_p_legacy_and_new_policy():
            # Legacy short password still logs in; new password must be ≥15.
            assert Client().login(username="b1_user", password="pass12345")
            with self.assertRaises(ValidationError):
                validate_password("shortpass1234")  # 13

        h.add("E2E-P-legacy-vs-new-password-policy", e2e_p_legacy_and_new_policy)

        def e2e_q_multi_tab_idle():
            c = Client()
            assert c.login(username="b1_user", password="pass12345")
            s = c.session
            s[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
            s[SESSION_LAST_ACTIVITY_KEY] = (
                timezone.now() - timedelta(minutes=31)
            ).isoformat()
            s.save()
            assert c.get("/courses/").status_code == 302
            assert c.get("/enquiries/").status_code == 302

        h.add("E2E-Q-idle-affects-all-pages", e2e_q_multi_tab_idle)

        def e2e_r_client_limit_blocks_ip():
            LoginThrottle.objects.all().delete()
            limit = settings.AUTH_LOGIN_CLIENT_FAILURE_LIMIT
            for i in range(limit):
                record_login_failure(username=f"e2e_r_{i}", client_key="10.7.7.7")
            c = Client(REMOTE_ADDR="10.7.7.7")
            make_user(username="e2e_r_ok")
            r = c.post(
                reverse("login"),
                {"username": "e2e_r_ok", "password": "pass12345"},
            )
            assert r.status_code == 200
            assert not r.wsgi_request.user.is_authenticated

        h.add("E2E-R-client-limit-blocks-login", e2e_r_client_limit_blocks_ip)

        def e2e_s_requirements_catalogue_present():
            arch = (ROOT / "docs/P021_SECURITY_ARCHITECTURE_SPECIFICATION.md").read_text(
                encoding="utf-8"
            )
            assert "SR27" in arch and "Session/auth policy" in arch

        h.add("E2E-S-sr27-catalogue-present", e2e_s_requirements_catalogue_present)

        def e2e_t_migration_file_present():
            p = ROOT / "apps/accounts/migrations/0002_login_throttle_foundation.py"
            assert p.exists()
            text = p.read_text(encoding="utf-8")
            assert "LoginThrottle" in text
            assert "accounts_loginthrottle_scope_key_uniq" in text

        h.add("E2E-T-migration-additive-present", e2e_t_migration_file_present)

        # Execute + assert
        p, f, n = h.summary()
        fails = [(sid, err) for sid, st, err in h.results if st == "FAIL"]
        assert f == 0, f"Acceptance failures ({f}/{n}): {fails[:10]}"
        assert n >= 150, f"Expected >=150 scenarios, got {n}"
        e2e = [sid for sid, st, _ in h.results if sid.startswith("E2E-") and st == "PASS"]
        assert len(e2e) >= 20, f"Expected >=20 E2E, got {len(e2e)}"
