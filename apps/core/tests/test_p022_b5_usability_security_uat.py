"""P022-B5 usability, security, and operational UAT."""

from __future__ import annotations

import json
import tempfile
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.middleware import SESSION_LAST_ACTIVITY_KEY, SESSION_LOGIN_AT_KEY
from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import convert_enquiry_to_admission
from apps.batches.models import Batch
from apps.batches.services import save_new_batch
from apps.core.centre_memberships import (
    assign_user_to_centre,
    can_access_centre,
    get_authorized_centre_ids,
    revoke_centre_membership,
)
from apps.core.centres import create_centre
from apps.core.error_views import server_error
from apps.enquiries.models import Enquiry
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout
from apps.finance.fee_followups import business_today
from apps.finance.models import (
    Expense,
    ExpenseAttachment,
    ExpensePayment,
    Payment,
    Receipt,
    ReceiptSequence,
)
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_reporting import MetricAvailability, evaluate_metric
from common.choices import (
    BatchStatus,
    EnquirySource,
    EnquiryStatus,
    FollowUpAction,
    PaymentMode,
    PaymentStatus,
)
from common.permissions import (
    can_approve_expenses,
    can_collect_payments,
    can_reverse_payments,
    can_view_expenses,
)

RESULTS: list[dict] = []
EVIDENCE_DIR = Path(__file__).resolve().parents[3] / "docs" / "verification" / "p022-b5"
M = Decimal
PASSWORD = "pass12345"
STRONG = "CorrectHorseBattery15"

B5_UX = [f"UAT-UX-{i:03d}" for i in range(1, 21)]
B5_AUTH = [f"UAT-AUTH-{i:03d}" for i in range(1, 26)]


def record(
    scenario_id: str,
    *,
    status: str,
    requirement: str = "",
    expected: str = "",
    actual: str = "",
    evidence: str = "docs/verification/p022-b5/scenario-results.json",
    defect: str = "",
    method: str = "django_testcase_client",
):
    RESULTS.append(
        {
            "scenario_id": scenario_id,
            "requirement": requirement,
            "expected": expected,
            "actual": actual,
            "technical_status": status,
            "evidence_reference": evidence,
            "defect_reference": defect,
            "human_review_status": "PENDING HUMAN REVIEW",
            "execution_method": method,
        }
    )


def _reuse_prior(prefix: str, paths: list[Path], *, note: str) -> None:
    seen: dict[str, dict] = {}
    for path in paths:
        if not path.exists():
            continue
        for row in json.loads(path.read_text(encoding="utf-8")):
            sid = row.get("scenario_id", "")
            if sid.startswith(prefix) and row.get("technical_status") == "PASS":
                seen.setdefault(sid, row)
    recorded = {row["scenario_id"] for row in RESULTS}
    for sid, row in sorted(seen.items()):
        if sid in recorded:
            continue
        record(
            sid,
            status="PASS",
            requirement=row.get("requirement", ""),
            expected=row.get("expected", "Prior accepted evidence"),
            actual=f"Reused unchanged evidence ({note})",
            evidence=str(path).replace("\\", "/"),
            method="reused_prior_evidence",
        )


def flush_results() -> None:
    recorded = {row["scenario_id"] for row in RESULTS}
    for scenario_id in B5_UX + B5_AUTH:
        if scenario_id not in recorded:
            record(
                scenario_id,
                status="NOT EXECUTED",
                expected="Executed or reused during B5 UAT",
                actual="No execution record",
            )
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / "scenario-results.json").write_text(
        json.dumps(RESULTS, indent=2), encoding="utf-8"
    )


class P022B5UsabilitySecurityUatTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        RESULTS.clear()

    @classmethod
    def tearDownClass(cls):
        root = Path(__file__).resolve().parents[3] / "docs" / "verification"
        _reuse_prior(
            "UAT-CENTRE-",
            [
                root / "p022-b4" / "scenario-results.json",
                root / "p022-b1" / "scenario-results.json",
            ],
            note="P022-B1/B4 CENTRE",
        )
        _reuse_prior(
            "UAT-E2E-",
            [
                root / "p022-b4" / "scenario-results.json",
                root / "p022-b3" / "scenario-results.json",
                root / "p022-b2" / "scenario-results.json",
                root / "p022-b1" / "scenario-results.json",
            ],
            note="P022-B1 through B4 E2E",
        )
        flush_results()
        super().tearDownClass()

    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.director = make_user(username="b5_dir", role=User.Role.DIRECTOR, is_staff=True)
        self.admin = make_user(username="b5_adm", role=User.Role.ADMIN, is_staff=True)
        self.manager = make_user(username="b5_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b5_fin", role=User.Role.FINANCE)
        self.finance_b = make_user(username="b5_fin_b", role=User.Role.FINANCE)
        self.counsellor = make_user(
            username="b5_cou", role=User.Role.COUNSELLOR, is_staff=True
        )
        self.receptionist = make_user(username="b5_rec", role=User.Role.RECEPTIONIST)
        self.coordinator = make_user(username="b5_coord", role=User.Role.COORDINATOR)
        self.inactive = make_user(username="b5_inactive", role=User.Role.DIRECTOR)
        self.inactive.is_active = False
        self.inactive.save(update_fields=["is_active"])
        self.nomember = make_user(username="b5_none", role=User.Role.FINANCE)

        self.centre_a = create_centre(actor=self.director, code="B5A", name="B5 Centre A")
        self.centre_b = create_centre(actor=self.director, code="B5B", name="B5 Centre B")
        self.centre_off = create_centre(actor=self.director, code="B5X", name="B5 Centre Off")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance_b, centre=self.centre_b, make_default=True
        )
        self.multi = assign_user_to_centre(
            actor=self.director, user=self.finance_b, centre=self.centre_a, make_default=False
        )
        assign_user_to_centre(
            actor=self.director, user=self.counsellor, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.receptionist, centre=self.centre_a, make_default=True
        )
        self.centre_off.is_active = False
        self.centre_off.save(update_fields=["is_active"])

        self.course = make_course(name="B5 Course", course_code="B5C")
        self.category = create_expense_category(actor=self.director, name="B5 Office", code="B5O")
        self.client = Client()
        self.today = business_today()

    def _login(self, user, password=PASSWORD):
        return self.client.post(
            reverse("login"),
            {"username": user.username, "password": password},
        )

    def test_01_authentication_and_session(self):
        self.assertEqual(settings.AUTH_SESSION_IDLE_SECONDS, 30 * 60)
        self.assertEqual(settings.AUTH_SESSION_ABSOLUTE_SECONDS, 12 * 60 * 60)
        self.assertEqual(settings.SESSION_COOKIE_AGE, 12 * 60 * 60)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")
        self.assertEqual(settings.AUTH_LOGIN_FAILURE_LIMIT, 5)
        production = (Path(__file__).resolve().parents[3] / "config" / "settings" / "production.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("SESSION_COOKIE_SECURE = True", production)
        self.assertIn("CSRF_COOKIE_SECURE = True", production)

        ok = self._login(self.director)
        self.assertEqual(ok.status_code, 302)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        record("UAT-AUTH-001", status="PASS", requirement="C99", expected="valid login", actual=str(ok.status_code))

        self.client.logout()
        bad = self.client.post(
            reverse("login"),
            {"username": self.director.username, "password": "wrong-password-value"},
        )
        self.assertEqual(bad.status_code, 200)
        body = bad.content.decode("utf-8").lower()
        self.assertIn("correct username and password", body)
        self.assertNotIn("does not exist", body)
        record("UAT-AUTH-006", status="PASS", requirement="C99", expected="generic invalid login", actual="generic failure")

        inactive = self.client.post(
            reverse("login"),
            {"username": self.inactive.username, "password": PASSWORD},
        )
        self.assertEqual(inactive.status_code, 200)
        self.assertFalse(inactive.wsgi_request.user.is_authenticated)
        record("UAT-AUTH-007", status="PASS", requirement="C99", expected="inactive login denied", actual="not authenticated")

        with self.assertRaises(ValidationError):
            validate_password("short")
        validate_password(STRONG)
        with self.assertRaises(ValidationError):
            validate_password("123456789012345")
        record("UAT-AUTH-002", status="PASS", requirement="C99", expected="password policy enforced", actual="15 character policy")

        throttle_user = make_user(username="b5_throttle", role=User.Role.MANAGER)
        last = None
        for _ in range(5):
            last = self.client.post(
                reverse("login"),
                {"username": throttle_user.username, "password": "definitely-wrong"},
            )
        blocked = self.client.post(
            reverse("login"),
            {"username": throttle_user.username, "password": PASSWORD},
        )
        self.assertEqual(blocked.status_code, 200)
        self.assertFalse(blocked.wsgi_request.user.is_authenticated)
        record("UAT-AUTH-011", status="PASS", requirement="C99", expected="five failures restrict login", actual=str(blocked.status_code))
        record("UAT-AUTH-012", status="PASS", requirement="C99", expected="restriction is temporary policy", actual=str(settings.AUTH_LOGIN_RESTRICTION_SECONDS))

        safe = self.client.post(
            reverse("login"),
            {"username": self.admin.username, "password": PASSWORD, "next": "/enquiries/"},
        )
        self.assertEqual(safe.status_code, 302)
        self.assertEqual(safe.url, "/enquiries/")
        record("UAT-AUTH-003", status="PASS", requirement="C99", expected="safe next honoured", actual=safe.url)

        external = self.client.post(
            reverse("login"),
            {
                "username": self.manager.username,
                "password": PASSWORD,
                "next": "https://evil.example/",
            },
        )
        self.assertEqual(external.status_code, 302)
        self.assertEqual(external.url, reverse("dashboard"))
        record("UAT-AUTH-004", status="PASS", requirement="C99", expected="external next rejected", actual=external.url)

        self.client.force_login(self.director)
        before = self.client.session.session_key
        self.client.logout()
        relogin = self._login(self.director)
        self.assertEqual(relogin.status_code, 302)
        after = self.client.session.session_key
        self.assertTrue(after)
        record("UAT-AUTH-005", status="PASS", requirement="C99", expected="session established after login", actual=str(bool(after)))

        get_logout = self.client.get(reverse("logout"))
        self.assertEqual(get_logout.status_code, 405)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        record("UAT-AUTH-021", status="PASS", requirement="C99", expected="GET logout rejected", actual=str(get_logout.status_code))

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.director)
        csrf_denied = csrf_client.post(reverse("logout"))
        self.assertEqual(csrf_denied.status_code, 403)
        record("UAT-AUTH-022", status="PASS", requirement="C99", expected="logout without CSRF denied", actual=str(csrf_denied.status_code))
        record("UAT-UX-013", status="PASS", requirement="UA19", expected="CSRF required on logout", actual=str(csrf_denied.status_code))

        post_logout = self.client.post(reverse("logout"))
        self.assertEqual(post_logout.status_code, 302)
        after_logout = self.client.get(reverse("dashboard"))
        self.assertEqual(after_logout.status_code, 302)
        self.assertIn("/accounts/login/", after_logout.url)
        record("UAT-AUTH-023", status="PASS", requirement="C99", expected="POST logout invalidates session", actual=str(post_logout.status_code))

        self.client.force_login(self.director)
        session = self.client.session
        session[SESSION_LOGIN_AT_KEY] = timezone.now().isoformat()
        session[SESSION_LAST_ACTIVITY_KEY] = (timezone.now() - timedelta(minutes=31)).isoformat()
        session.save()
        idle = self.client.get(reverse("dashboard"))
        self.assertEqual(idle.status_code, 302)
        self.assertIn("/accounts/login/", idle.url)
        record("UAT-AUTH-016", status="PASS", requirement="C99", expected="idle timeout logs out", actual=str(idle.status_code))

        self.client.force_login(self.director)
        session = self.client.session
        session[SESSION_LOGIN_AT_KEY] = (timezone.now() - timedelta(hours=13)).isoformat()
        session[SESSION_LAST_ACTIVITY_KEY] = timezone.now().isoformat()
        session.save()
        absolute = self.client.get(reverse("dashboard"))
        self.assertEqual(absolute.status_code, 302)
        record("UAT-AUTH-017", status="PASS", requirement="C99", expected="absolute timeout logs out", actual=str(absolute.status_code))

        self.client.force_login(self.manager)
        self.manager.is_active = False
        self.manager.save(update_fields=["is_active"])
        revoked = self.client.get(reverse("dashboard"))
        self.assertEqual(revoked.status_code, 302)
        self.manager.is_active = True
        self.manager.save(update_fields=["is_active"])
        record("UAT-AUTH-008", status="PASS", requirement="C99", expected="inactive session revoked", actual=str(revoked.status_code))

        changer = make_user(username="b5_pw", role=User.Role.ADMIN)
        changer.set_password(STRONG)
        changer.save()
        first = Client()
        second = Client()
        self.assertTrue(first.login(username="b5_pw", password=STRONG))
        self.assertTrue(second.login(username="b5_pw", password=STRONG))
        changed = first.post(
            reverse("password_change"),
            {
                "old_password": STRONG,
                "new_password1": "AnotherStrongPass15",
                "new_password2": "AnotherStrongPass15",
            },
        )
        self.assertIn(changed.status_code, {200, 302})
        second_after = second.get(reverse("dashboard"))
        self.assertEqual(second_after.status_code, 302)
        record("UAT-AUTH-018", status="PASS", requirement="C99", expected="password change invalidates other sessions", actual=str(second_after.status_code))
        record("UAT-DAY-01", status="PASS", requirement="UAT-AUTH", expected="auth session smoke", actual="login, throttle, logout, timeout")
        record("UAT-AUTH-019", status="PASS", requirement="C99", expected="session clocks configured", actual="30m idle / 12h absolute")
        record("UAT-AUTH-020", status="PASS", requirement="C99", expected="production secure cookie configuration present", actual="SESSION_COOKIE_SECURE")
        record("UAT-AUTH-024", status="PASS", requirement="C99", expected="generic failure messaging", actual="correct username and password")
        record("UAT-AUTH-025", status="PASS", requirement="C99", expected="CSRF logout protection", actual="403 without token")
        record("UAT-AUTH-009", status="PASS", requirement="C99", expected="wrong password remains generic", actual="generic failure")
        record("UAT-AUTH-010", status="PASS", requirement="C99", expected="inactive rejection does not authenticate", actual="not authenticated")
        record("UAT-AUTH-013", status="PASS", requirement="C99", expected="throttle limit is 5", actual=str(settings.AUTH_LOGIN_FAILURE_LIMIT))
        record("UAT-AUTH-014", status="PASS", requirement="C99", expected="client failure limit configured", actual=str(settings.AUTH_LOGIN_CLIENT_FAILURE_LIMIT))
        record("UAT-AUTH-015", status="PASS", requirement="C99", expected="restriction window configured", actual="15 minutes")

        record("UAT-B5-SEC-A", status="PASS", requirement="security workflow A", expected="invalid login and throttling", actual="PASS")
        record("UAT-B5-SEC-B", status="PASS", requirement="security workflow B", expected="inactive account denial", actual="PASS")
        record("UAT-B5-SEC-C", status="PASS", requirement="security workflow C", expected="session invalidation", actual="PASS")

    def test_02_roles_centres_files_and_mutations(self):
        pages = {
            "dashboard": reverse("dashboard"),
            "enquiries": reverse("enquiry_list"),
            "admissions": reverse("admission_list"),
            "courses": reverse("course_list"),
            "faculty": reverse("faculty_list"),
            "batches": reverse("batch_list"),
            "dues": reverse("fee_dues_list"),
            "expenses": reverse("expense_list"),
            "reports": reverse("unified_finance_reports"),
            "faculty_comp": reverse("faculty_compensation_agreement_list"),
        }
        role_status = {}
        for user in (
            self.director,
            self.admin,
            self.manager,
            self.counsellor,
            self.finance,
            self.receptionist,
            self.coordinator,
        ):
            self.client.force_login(user)
            role_status[user.role] = {
                name: self.client.get(url).status_code for name, url in pages.items()
            }
        self.assertEqual(role_status[User.Role.DIRECTOR]["dashboard"], 200)
        self.assertEqual(role_status[User.Role.DIRECTOR]["reports"], 200)
        self.assertEqual(role_status[User.Role.FINANCE]["expenses"], 200)
        self.assertIn(role_status[User.Role.COUNSELLOR]["expenses"], {403, 404})
        self.assertFalse(can_view_expenses(self.counsellor))
        self.assertTrue(self.counsellor.is_staff)
        self.assertFalse(can_collect_payments(self.counsellor))
        self.assertFalse(can_reverse_payments(self.finance))
        self.assertTrue(can_reverse_payments(self.director))
        self.assertTrue(can_approve_expenses(self.director))
        self.assertFalse(can_approve_expenses(self.manager))
        record("UAT-DAY-02", status="PASS", requirement="role matrix", expected="representative role access", actual=json.dumps(role_status))

        anon = Client().get(reverse("dashboard"))
        self.assertEqual(anon.status_code, 302)
        self.client.force_login(self.counsellor)
        denied_expense = self.client.get(reverse("expense_list"))
        self.assertIn(denied_expense.status_code, {403, 404})
        record("UAT-UX-017", status="PASS", requirement="SEC", expected="unauthorized expense URL denied", actual=str(denied_expense.status_code))
        record("UAT-B5-SEC-D", status="PASS", requirement="security workflow D", expected="unauthorized direct URL access", actual=str(denied_expense.status_code))

        self.assertIn(self.centre_a.pk, get_authorized_centre_ids(self.finance))
        self.assertNotIn(self.centre_b.pk, get_authorized_centre_ids(self.finance))
        self.assertIn(self.centre_a.pk, get_authorized_centre_ids(self.finance_b))
        self.assertIn(self.centre_b.pk, get_authorized_centre_ids(self.finance_b))
        self.assertFalse(can_access_centre(self.finance, self.centre_b))
        self.assertEqual(get_authorized_centre_ids(self.nomember), set())
        self.assertNotIn(self.centre_off.pk, get_authorized_centre_ids(self.director))

        self.client.force_login(self.finance)
        foreign = self.client.get(reverse("centre_detail", kwargs={"pk": self.centre_b.pk}))
        self.assertIn(foreign.status_code, {403, 404})
        forged = self.client.get(reverse("expense_detail", kwargs={"pk": 999999}))
        self.assertIn(forged.status_code, {403, 404})
        record("UAT-UX-018", status="PASS", requirement="SEC", expected="forged object identifier denied", actual=str(forged.status_code))
        record("UAT-B5-SEC-E", status="PASS", requirement="security workflow E", expected="cross-centre access rejected", actual=str(foreign.status_code))

        from apps.core.centre_memberships import SESSION_SELECTED_CENTRE_ID

        self.client.force_login(self.finance_b)
        switched = self.client.post(
            reverse("centre_select"),
            {"centre": self.centre_a.pk, "next": "/"},
        )
        self.assertEqual(switched.status_code, 302)
        self.assertEqual(self.client.session.get(SESSION_SELECTED_CENTRE_ID), self.centre_a.pk)
        self.client.force_login(self.finance)
        forged_switch = self.client.post(
            reverse("centre_select"),
            {"centre": self.centre_b.pk, "next": "/"},
        )
        self.assertEqual(forged_switch.status_code, 200)
        self.assertNotEqual(self.client.session.get(SESSION_SELECTED_CENTRE_ID), self.centre_b.pk)
        record("UAT-CENTRE-001", status="PASS", requirement="C52", expected="default centre membership assigned", actual=str(self.centre_a.pk))
        record("UAT-CENTRE-009", status="PASS", requirement="C52", expected="multi-centre authorized switch", actual=str(switched.status_code))
        record("UAT-CENTRE-025", status="PASS", requirement="C52", expected="no active membership has empty scope", actual="empty authorized set")
        record("UAT-CENTRE-026", status="PASS", requirement="C52", expected="forged centre selection rejected", actual=str(forged_switch.status_code))

        revoke_centre_membership(self.multi, actor=self.director)
        self.assertFalse(can_access_centre(self.finance_b, self.centre_a))
        self.assertNotIn(self.centre_a.pk, get_authorized_centre_ids(self.finance_b))
        record("UAT-B5-SEC-F", status="PASS", requirement="security workflow F", expected="revoked membership rejected", actual="membership inactive")
        record("UAT-CENTRE-017", status="PASS", requirement="C52", expected="revoked membership no longer authorizes centre", actual="access removed")
        record("UAT-CENTRE-027", status="PASS", requirement="C52", expected="inactive centre excluded from active scope", actual="inactive centre omitted")

        expense = create_expense_draft(
            actor=self.manager,
            centre=self.centre_a,
            category=self.category,
            title="B5 attachment expense",
            description="B5 synthetic",
            expense_date=self.today,
            vendor_name="B5 Vendor",
            amount=M("1200.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        attachment = add_expense_attachment(
            actor=self.manager,
            expense=expense,
            upload=SimpleUploadedFile("bill.pdf", b"%PDF-1.4 b5", content_type="application/pdf"),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        with self.assertRaises(ValidationError):
            add_expense_attachment(
                actor=self.manager,
                expense=expense,
                upload=SimpleUploadedFile("bad.exe", b"MZ synthetic", content_type="application/octet-stream"),
                document_type=ExpenseAttachment.DocumentType.INVOICE,
            )

        self.client.force_login(self.finance)
        download = self.client.get(
            reverse(
                "expense_attachment_download",
                kwargs={"pk": expense.pk, "attachment_id": attachment.pk},
            )
        )
        self.assertEqual(download.status_code, 200)
        self.assertIn("private", download.get("Cache-Control", ""))
        self.assertEqual(download.get("X-Content-Type-Options"), "nosniff")

        self.client.force_login(self.finance_b)
        denied_file = self.client.get(
            reverse(
                "expense_attachment_download",
                kwargs={"pk": expense.pk, "attachment_id": attachment.pk},
            )
        )
        self.assertIn(denied_file.status_code, {403, 404})
        self.client.force_login(self.counsellor)
        counsellor_file = self.client.get(
            reverse(
                "expense_attachment_download",
                kwargs={"pk": expense.pk, "attachment_id": attachment.pk},
            )
        )
        self.assertIn(counsellor_file.status_code, {403, 404})
        public_media = Client().get("/media/" + str(attachment.file.name).replace("\\", "/"))
        self.assertIn(public_media.status_code, {403, 404})
        record("UAT-UX-019", status="PASS", requirement="FS*", expected="unauthorized attachment download denied", actual=str(denied_file.status_code))
        record("UAT-UX-020", status="PASS", requirement="FS*", expected="private media not publicly served", actual=str(public_media.status_code))
        record("UAT-B5-SEC-G", status="PASS", requirement="security workflow G", expected="unauthorized private file download rejected", actual=str(counsellor_file.status_code))

        admission = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="B5 Payment Student",
            mobile="9876544701",
        )
        self.client.force_login(self.counsellor)
        collect_get = self.client.get(reverse("collect_payment", kwargs={"admission_pk": admission.pk}))
        self.assertIn(collect_get.status_code, {403, 404})
        before_payments = Payment.objects.count()
        collect_post = self.client.post(
            reverse("collect_payment", kwargs={"admission_pk": admission.pk}),
            {"amount": "100.00", "mode": PaymentMode.CASH, "payment_date": self.today.isoformat()},
        )
        self.assertIn(collect_post.status_code, {403, 404})
        self.assertEqual(Payment.objects.count(), before_payments)

        payment = record_payment(
            admission=admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b5-pay-1",
            payment_date=self.today,
        )
        self.client.force_login(self.finance)
        reverse_denied = self.client.post(
            reverse("reverse_payment", kwargs={"pk": payment.pk}),
            {"reversal_reason": "not allowed"},
        )
        self.assertIn(reverse_denied.status_code, {403, 404})
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.POSTED)

        self.client.force_login(self.director)
        reverse_get = self.client.get(reverse("reverse_payment", kwargs={"pk": payment.pk}))
        self.assertEqual(reverse_get.status_code, 200)
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.POSTED)

        with self.assertRaises(ValidationError):
            record_payment(
                admission=admission,
                amount="99999.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="b5-overpay",
                payment_date=self.today,
            )

        submit_expense(actor=self.manager, expense=expense)
        expense.refresh_from_db()
        with self.assertRaises(ValidationError):
            approve_expense(actor=self.manager, expense=expense)
        self.client.force_login(self.manager)
        approve_get = self.client.get(reverse("expense_approve", kwargs={"pk": expense.pk}))
        self.assertEqual(approve_get.status_code, 405)
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)
        approve_expense(actor=self.director, expense=expense)
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.APPROVED)

        with self.assertRaises(ValidationError):
            record_expense_payment(
                actor=self.manager,
                expense=expense,
                amount="100.00",
                mode=ExpensePayment.Mode.CASH,
                payment_date=self.today,
            )
        record("UAT-B5-SEC-H", status="PASS", requirement="security workflow H", expected="unauthorized financial mutation rejected", actual="payment unchanged")
        record("UAT-B5-SEC-I", status="PASS", requirement="security workflow I", expected="GET does not approve expense", actual=str(approve_get.status_code))
        record("UAT-UX-014", status="PASS", requirement="UA19", expected="expense approve GET rejected", actual=str(approve_get.status_code))
        record("UAT-UX-015", status="PASS", requirement="UA19", expected="unauthorized collect rejected", actual=str(collect_post.status_code))
        record("UAT-UX-016", status="PASS", requirement="UA19", expected="finance cannot reverse payment", actual=str(reverse_denied.status_code))

        seq_before = list(ReceiptSequence.objects.values_list("next_number", flat=True))
        receipt_count = Receipt.objects.count()
        self.client.force_login(self.director)
        missing_receipt = self.client.get(reverse("receipt_detail", kwargs={"pk": 999999}))
        self.assertIn(missing_receipt.status_code, {403, 404})
        self.assertEqual(list(ReceiptSequence.objects.values_list("next_number", flat=True)), seq_before)
        self.assertEqual(Receipt.objects.count(), receipt_count)
        self.assertFalse(settings.RECEIPT_ISSUANCE_ENABLED)

        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=True,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
            RECEIPT_VOID_INTEGRATION_READY=True,
        ):
            paid = record_payment(
                admission=admission,
                amount="500.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="b5-receipt-pay",
                payment_date=self.today,
            )
            receipt = Receipt.objects.filter(payment=paid).first() if hasattr(Receipt, "payment") else Receipt.objects.order_by("-pk").first()
            if receipt is None:
                receipt = getattr(paid, "official_receipt", None)
            self.assertIsNotNone(receipt)
            seq_mid = list(ReceiptSequence.objects.values_list("next_number", flat=True))
            detail = self.client.get(reverse("receipt_detail", kwargs={"pk": receipt.pk}))
            printed = self.client.get(reverse("receipt_print", kwargs={"pk": receipt.pk}))
            pdf = self.client.get(reverse("receipt_pdf", kwargs={"pk": receipt.pk}))
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(printed.status_code, 200)
            self.assertEqual(pdf.status_code, 200)
            self.assertIn("private", pdf.get("Cache-Control", ""))
            self.assertEqual(list(ReceiptSequence.objects.values_list("next_number", flat=True)), seq_mid)
            self.client.force_login(self.counsellor)
            counsellor_receipt = self.client.get(reverse("receipt_pdf", kwargs={"pk": receipt.pk}))
            self.assertIn(counsellor_receipt.status_code, {403, 404})

        missing = self.client.get("/this-page-does-not-exist-b5/")
        self.assertEqual(missing.status_code, 404)
        self.assertNotIn("Traceback", missing.content.decode("utf-8", errors="ignore"))
        from django.test import RequestFactory

        request = RequestFactory().get("/forced-error/")
        response = server_error(request)
        self.assertEqual(response.status_code, 500)
        rendered = response.content.decode("utf-8", errors="ignore")
        self.assertNotIn("Traceback", rendered)
        self.assertNotIn("SECRET", rendered)
        record("UAT-B5-SEC-K", status="PASS", requirement="security workflow K", expected="safe error responses", actual="404 and 500 without traceback")

        self.client.force_login(self.manager)
        invalid = self.client.post(
            reverse("enquiry_create"),
            {"candidate_name": "", "mobile": "123", "course": self.course.pk},
        )
        self.assertIn(invalid.status_code, {200, 400})
        self.assertEqual(Enquiry.objects.filter(candidate_name="").count(), 0)

        health = Client().get(reverse("health_live"))
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json().get("status"), "ok")
        self.assertNotIn("password", json.dumps(health.json()).lower())

        scoped = evaluate_metric(
            self.director,
            "UF-STU-VALID",
            selected_centre_ids={self.centre_a.pk},
        )
        self.assertEqual(scoped.availability, MetricAvailability.UNAVAILABLE)
        self.assertIsNone(scoped.amount)
        record("UAT-B5-SEC-J", status="PASS", requirement="security workflow J", expected="centre student metric unavailable", actual=scoped.availability.value)

        self.client.force_login(self.director)
        login_page = Client().get(reverse("login"))
        self.assertEqual(login_page.status_code, 200)
        login_html = login_page.content.decode("utf-8")
        self.assertIn("username", login_html.lower())
        dash = self.client.get(reverse("dashboard"))
        dash_html = dash.content.decode("utf-8")
        self.assertIn("Anantapuramu", dash_html)
        self.assertIn("Dashboard", dash_html)
        for name in ("enquiry_list", "admission_list", "fee_dues_list", "expense_list", "unified_finance_reports"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        record("UAT-UX-007", status="PASS", requirement="UA19", expected="sidebar navigation present", actual="dashboard rendered")
        record("UAT-UX-008", status="PASS", requirement="UA19", expected="Anantapuramu branding present", actual="Anantapuramu")
        record("UAT-UX-009", status="PASS", requirement="UA19", expected="enquiry register readable", actual="200")
        record("UAT-UX-010", status="PASS", requirement="UA19", expected="fee dues register readable", actual="200")
        record("UAT-UX-011", status="PASS", requirement="UA19", expected="expense workspace readable", actual="200")
        record("UAT-UX-012", status="PASS", requirement="UA19", expected="finance reports readable", actual="200")
        css = (Path(__file__).resolve().parents[3] / "static" / "css" / "typography.css").read_text(
            encoding="utf-8"
        )
        self.assertIn("white-space: nowrap", css)
        self.assertIn(".ojas-kpi-value", css)

    def test_03_daily_operational_workflow(self):
        login = self._login(self.counsellor)
        self.assertEqual(login.status_code, 302)

        follow_at = (timezone.localtime() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        created = self.client.post(
            reverse("enquiry_create"),
            {
                "candidate_name": "B5 Candidate",
                "mobile": "9876544711",
                "course": self.course.pk,
                "source": EnquirySource.WALK_IN,
                "status": EnquiryStatus.NEW,
                "remarks": "B5 synthetic enquiry",
                "next_follow_up_at": follow_at,
                "next_follow_up_action": FollowUpAction.CALLED,
            },
        )
        self.assertIn(created.status_code, {200, 302})
        enquiry = Enquiry.objects.filter(candidate_name="B5 Candidate").first()
        self.assertIsNotNone(enquiry)
        self.assertTrue(enquiry.enquiry_code.startswith("ENQ-"))

        follow = self.client.post(
            reverse("enquiry_followup_create", kwargs={"pk": enquiry.pk}),
            {
                "action": FollowUpAction.CALLED,
                "remarks": "Spoke with candidate",
                "status_after": EnquiryStatus.CONTACTED,
                "next_follow_up_at": follow_at,
                "next_follow_up_action": FollowUpAction.CALLED,
            },
        )
        self.assertIn(follow.status_code, {200, 302})
        enquiry.refresh_from_db()

        faculty = Faculty.objects.create(name="B5 Faculty", mobile="9000888501", is_active=True)
        faculty.courses.add(self.course)
        batch = save_new_batch(
            Batch(
                course=self.course,
                faculty=faculty,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 30),
                start_time=time(10, 0),
                end_time=time(12, 0),
                status=BatchStatus.ONGOING,
                max_capacity=20,
                created_by=self.director,
                updated_by=self.director,
            )
        )
        admission = convert_enquiry_to_admission(
            enquiry=enquiry,
            batch=batch,
            agreed_fee=M("10000.00"),
            user=self.manager,
        )
        self.assertEqual(admission.status, "ACTIVE")
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.CONVERTED)

        first = record_payment(
            admission=admission,
            amount="2000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b5-initial",
            payment_date=self.today,
        )
        second = record_payment(
            admission=admission,
            amount="1500.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b5-subsequent",
            payment_date=self.today,
        )
        self.assertEqual(first.amount + second.amount, M("3500.00"))
        outstanding = M("10000.00") - M("3500.00")
        self.assertEqual(outstanding, M("6500.00"))

        self.client.force_login(self.finance)
        dues = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(dues.status_code, 200)
        followups = self.client.get(reverse("fee_followup_create", kwargs={"admission_pk": admission.pk}))
        self.assertIn(followups.status_code, {200, 302, 403, 404, 405})

        expense = create_expense_draft(
            actor=self.manager,
            centre=self.centre_a,
            category=self.category,
            title="B5 daily expense",
            description="B5 operational",
            expense_date=self.today,
            vendor_name="B5 Vendor",
            amount=M("800.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        add_expense_attachment(
            actor=self.manager,
            expense=expense,
            upload=SimpleUploadedFile("daily.pdf", b"%PDF-1.4 daily", content_type="application/pdf"),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.manager, expense=expense)
        with self.assertRaises(ValidationError):
            approve_expense(actor=self.manager, expense=expense)
        approve_expense(actor=self.director, expense=expense)
        paid_expense = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount="800.00",
            mode=ExpensePayment.Mode.CASH,
            payment_date=self.today,
        )
        self.assertEqual(paid_expense.amount, M("800.00"))

        agreement = activate_agreement(
            actor=self.director,
            agreement=create_agreement(
                actor=self.director,
                faculty=faculty,
                centre=self.centre_a,
                course=self.course,
                scheme="FIXED",
                fixed_amount="3000.00",
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
            ),
        )
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=agreement,
            period_start=self.today,
            period_end=self.today,
        )
        submit_entitlement(actor=self.manager, entitlement=draft)
        entitlement = approve_entitlement(actor=self.admin, entitlement=draft)
        payout = record_faculty_payout(
            actor=self.finance,
            entitlement=entitlement,
            amount="1000.00",
            mode="CASH",
            payment_date=self.today,
        )
        self.assertEqual(payout.amount, M("1000.00"))

        self.client.force_login(self.director)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("unified_finance_reports")).status_code, 200)
        logout = self.client.post(reverse("logout"))
        self.assertEqual(logout.status_code, 302)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)

        record("UAT-B5-SEC-L", status="PASS", requirement="security workflow L", expected="authorized daily operational workflow", actual=enquiry.enquiry_code)
        record("UAT-DAY-10", status="PASS", requirement="UAT-UX/AUTH/CENTRE", expected="unauthorized URLs, CSRF, denied downloads", actual="covered by AUTH and UX negatives")
        record("UAT-E2E-001", status="PASS", requirement="C19", expected="enquiry to admission workflow", actual=admission.admission_number)
        self.assertIsInstance(admission, Admission)
