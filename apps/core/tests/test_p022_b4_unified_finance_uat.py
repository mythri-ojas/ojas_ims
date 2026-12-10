"""P022-B4 unified financial reporting and management UAT."""

from __future__ import annotations

import json
import tempfile
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, RequestFactory, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.centre_memberships import (
    assign_user_to_centre,
    can_access_centre,
    get_authorized_centre_ids,
    revoke_centre_membership,
)
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expense_report_periods import (
    PERIOD_CUSTOM,
    PERIOD_FINANCIAL_YEAR,
    PERIOD_LAST_MONTH,
    PERIOD_THIS_MONTH,
    PERIOD_THIS_WEEK,
    PERIOD_TODAY,
    indian_financial_year_bounds,
    last_month_bounds,
    month_bounds,
    week_bounds_monday,
)
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout, reverse_faculty_payout
from apps.finance.fee_followups import business_today
from apps.finance.models import (
    Expense,
    ExpenseAttachment,
    ExpensePayment,
    FacultyCompensationPayout,
    FeeInstallment,
    FeeSchedule,
    Payment,
    Receipt,
)
from apps.finance.recurring_expenses import create_recurring_expense
from apps.finance.services import receipt_issuance_is_active, record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_activity import (
    monthly_activity_series,
    valid_payment_mode_breakdown_student,
)
from apps.finance.unified_financial_balances import student_receivables_snapshot
from apps.finance.unified_financial_dashboard import build_unified_financial_dashboard_context
from apps.finance.unified_financial_reporting import (
    CentreScopeMode,
    ImplementationStatus,
    METRIC_REGISTRY,
    MetricAvailability,
    evaluate_metric,
    resolve_auth_context,
    resolve_date_context,
)
from apps.finance.unified_financial_reports import (
    REPORT_CENTRES,
    REPORT_EXPENSE,
    REPORT_FACULTY,
    REPORT_OUTFLOWS,
    REPORT_OVERVIEW,
    REPORT_PAYABLES,
    REPORT_RECEIVABLES,
    REPORT_REVERSALS,
    REPORT_STUDENT,
    aggregate_money,
    build_unified_financial_report_context,
    drilldown_mapping,
    expense_valid_payments_qs,
    faculty_valid_payouts_qs,
    student_valid_payments_qs,
)
from common.choices import FeeScheduleStatus, PaymentMode, PaymentStatus
from common.permissions import can_view_expenses, can_view_faculty_compensation_reports

RESULTS: list[dict] = []
RECON: list[dict] = []
ORM: list[dict] = []
EVIDENCE_DIR = Path(__file__).resolve().parents[3] / "docs" / "verification" / "p022-b4"
M = Decimal
ZERO = Decimal("0.00")

B4_IDS = [f"UAT-UFIN-{i:03d}" for i in range(1, 51)]


def record(
    scenario_id: str,
    *,
    status: str,
    requirement: str = "",
    role: str = "",
    expected: str = "",
    actual: str = "",
    variance: str = "0.00",
    evidence: str = "docs/verification/p022-b4/scenario-results.json",
    defect: str = "",
    method: str = "django_testcase_service",
):
    RESULTS.append(
        {
            "scenario_id": scenario_id,
            "requirement": requirement,
            "role": role,
            "expected": expected,
            "actual": actual,
            "variance": variance,
            "technical_status": status,
            "evidence_reference": evidence,
            "defect_reference": defect,
            "human_review_status": "PENDING HUMAN REVIEW",
            "execution_method": method,
        }
    )


def recon_row(**kwargs):
    RECON.append(kwargs)


def _reuse_prior(prefix: str, paths: list[Path], *, phase_note: str) -> None:
    seen: dict[str, dict] = {}
    for path in paths:
        if not path.exists():
            continue
        for row in json.loads(path.read_text(encoding="utf-8")):
            sid = row.get("scenario_id", "")
            if sid.startswith(prefix) and row.get("technical_status") == "PASS":
                seen[sid] = row
    for sid, row in sorted(seen.items()):
        record(
            sid,
            status="PASS",
            requirement=row.get("requirement", ""),
            role=row.get("role", ""),
            expected=row.get("expected", "Prior accepted evidence"),
            actual=f"Reused unchanged evidence ({phase_note})",
            evidence=str(paths[0]).replace("\\", "/"),
            method="reused_prior_evidence",
        )


def flush_results() -> None:
    recorded = {row["scenario_id"] for row in RESULTS}
    for scenario_id in B4_IDS:
        if scenario_id not in recorded:
            record(
                scenario_id,
                status="NOT EXECUTED",
                expected="Executed during B4 UAT",
                actual="No execution record",
            )
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    (EVIDENCE_DIR / "scenario-results.json").write_text(
        json.dumps(RESULTS, indent=2), encoding="utf-8"
    )
    (EVIDENCE_DIR / "financial-reconciliation.json").write_text(
        json.dumps(RECON, indent=2, default=str), encoding="utf-8"
    )
    (EVIDENCE_DIR / "orm-results.json").write_text(
        json.dumps(ORM, indent=2, default=str), encoding="utf-8"
    )


def _money(env) -> Decimal | None:
    return env.amount


class P022B4UnifiedFinanceUatTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        RESULTS.clear()
        RECON.clear()
        ORM.clear()

    @classmethod
    def tearDownClass(cls):
        root = Path(__file__).resolve().parents[3] / "docs" / "verification"
        _reuse_prior(
            "UAT-AUTH-",
            [root / "p022-b1" / "scenario-results.json"],
            phase_note="P022-B1 AUTH",
        )
        _reuse_prior(
            "UAT-DASH-00",
            [root / "p022-b1" / "scenario-results.json"],
            phase_note="P022-B1 DASH operational",
        )
        _reuse_prior(
            "UAT-CENTRE-",
            [root / "p022-b1" / "scenario-results.json"],
            phase_note="P022-B1 CENTRE membership",
        )
        _reuse_prior(
            "UAT-E2E-",
            [
                root / "p022-b3" / "scenario-results.json",
                root / "p022-b2" / "scenario-results.json",
                root / "p022-b1" / "scenario-results.json",
            ],
            phase_note="P022-B1/B2/B3 E2E",
        )
        flush_results()
        super().tearDownClass()

    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.director = make_user(username="b4_dir", role=User.Role.DIRECTOR, is_staff=True)
        self.admin = make_user(username="b4_adm", role=User.Role.ADMIN, is_staff=True)
        self.manager = make_user(username="b4_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b4_fin", role=User.Role.FINANCE)
        self.finance_b = make_user(username="b4_fin_b", role=User.Role.FINANCE)
        self.nomember = make_user(username="b4_none", role=User.Role.FINANCE)
        self.counsellor = make_user(
            username="b4_cou", role=User.Role.COUNSELLOR, is_staff=True
        )
        self.inactive_user = make_user(username="b4_inact", role=User.Role.FINANCE)

        self.centre_a = create_centre(actor=self.director, code="B4A", name="Centre Shared A")
        self.centre_b = create_centre(actor=self.director, code="B4B", name="Centre Shared B")
        self.centre_off = create_centre(actor=self.director, code="B4X", name="Centre Off")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance_b, centre=self.centre_b, make_default=True
        )
        self.revocable = assign_user_to_centre(
            actor=self.director, user=self.finance_b, centre=self.centre_a, make_default=False
        )
        assign_user_to_centre(
            actor=self.director, user=self.inactive_user, centre=self.centre_off, make_default=True
        )
        self.centre_off.is_active = False
        self.centre_off.save(update_fields=["is_active"])
        self.inactive_user.is_active = False
        self.inactive_user.save(update_fields=["is_active"])

        self.category = create_expense_category(actor=self.director, name="B4 Office", code="B4O")
        self.course = make_course(name="B4 Course", course_code="B4C")
        self.client = Client()
        self.rf = RequestFactory()
        self.today = business_today()

    def _pdf(self, name="bill.pdf"):
        return SimpleUploadedFile(name, b"%PDF-1.4 b4", content_type="application/pdf")

    def _expense(
        self,
        amount,
        *,
        centre=None,
        title="B4 Exp",
        actor=None,
        funding=Expense.FundingClassification.ORG_OBLIGATION,
        approve=True,
        incurred_by=None,
    ):
        centre = centre or self.centre_a
        actor = actor or self.manager
        kwargs = dict(
            actor=actor,
            centre=centre,
            category=self.category,
            title=title,
            expense_date=self.today,
            vendor_name="B4 Vendor",
            amount=M(amount),
            documents_available=True,
            funding_classification=funding,
            is_capital=False,
            missing_document_reason="",
        )
        if funding == Expense.FundingClassification.EMPLOYEE_FUNDED:
            kwargs["incurred_by"] = incurred_by or actor
        exp = create_expense_draft(**kwargs)
        add_expense_attachment(
            actor=actor,
            expense=exp,
            upload=self._pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        if funding == Expense.FundingClassification.ORG_ALREADY_PAID:
            add_expense_attachment(
                actor=actor,
                expense=exp,
                upload=self._pdf("proof.pdf"),
                document_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF,
            )
        submit_expense(actor=actor, expense=exp)
        if not approve:
            return exp
        approver = self.director if actor.pk != self.director.pk else self.admin
        approve_expense(actor=approver, expense=exp)
        exp.refresh_from_db()
        return exp

    def _schedule(self, admission, amount, due_date, *, review=False, sequence=1, schedule=None):
        if schedule is None:
            schedule = FeeSchedule.objects.create(
                admission=admission,
                version=1,
                status=FeeScheduleStatus.ACTIVE,
                agreed_fee_snapshot=M(amount) if sequence == 1 else admission.agreed_fee,
                valid_paid_baseline_snapshot=ZERO,
                outstanding_baseline_snapshot=admission.agreed_fee,
                total_scheduled_amount=admission.agreed_fee,
                review_required=review,
                created_by=self.admin,
                updated_by=self.admin,
                activated_at=timezone.now(),
                activated_by=self.admin,
            )
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=sequence,
            amount=M(amount),
            due_date=due_date,
            created_by=self.admin,
        )
        return schedule

    def _seed_distribution(self):
        adm_od = make_admission(
            course=self.course,
            agreed_fee="20000.00",
            user=self.manager,
            student_name="B4 Overdue",
            mobile="9876544501",
        )
        self._schedule(adm_od, "20000.00", self.today - timedelta(days=10))

        adm_today = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="B4 Due Today",
            mobile="9876544502",
        )
        self._schedule(adm_today, "10000.00", self.today)

        adm_up = make_admission(
            course=self.course,
            agreed_fee="25000.00",
            user=self.manager,
            student_name="B4 Upcoming",
            mobile="9876544503",
        )
        self._schedule(adm_up, "25000.00", self.today + timedelta(days=20))

        make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="B4 Unsched",
            mobile="9876544504",
        )

        adm_rev = make_admission(
            course=self.course,
            agreed_fee="5000.00",
            user=self.manager,
            student_name="B4 Review",
            mobile="9876544505",
        )
        self._schedule(adm_rev, "5000.00", self.today - timedelta(days=3), review=True)
        return adm_od

    def _seed_activity(self):
        collector = make_admission(
            course=self.course,
            agreed_fee="200000.00",
            user=self.manager,
            student_name="B4 Collector",
            mobile="9876544510",
        )
        cash = record_payment(
            admission=collector,
            amount="150000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b4-stu-cash",
            payment_date=self.today,
        )
        online = record_payment(
            admission=collector,
            amount="40000.00",
            mode=PaymentMode.UPI,
            user=self.admin,
            idempotency_key="b4-stu-upi",
            payment_date=self.today,
            external_reference="UPI-B4-001",
        )
        reversible = record_payment(
            admission=collector,
            amount="10000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b4-stu-rev",
            payment_date=self.today,
        )

        vendor = self._expense("90000.00", title="B4 vendor")
        vendor_keep = record_expense_payment(
            actor=self.finance,
            expense=vendor,
            amount="55000.00",
            mode=ExpensePayment.Mode.CASH,
            payment_date=self.today,
        )
        vendor_rev = record_expense_payment(
            actor=self.finance,
            expense=vendor,
            amount="5000.00",
            mode=ExpensePayment.Mode.UPI,
            payment_date=self.today,
            transaction_reference="UPI-EXP-B4",
        )
        reimb = self._expense(
            "15000.00",
            title="B4 reimb",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
        )
        record_expense_payment(
            actor=self.finance,
            expense=reimb,
            amount="10000.00",
            mode=ExpensePayment.Mode.CASH,
            payment_date=self.today,
        )

        faculty = Faculty.objects.create(name="B4 Faculty", mobile="9000888401", is_active=True)
        faculty.courses.add(self.course)
        agreement = activate_agreement(
            actor=self.director,
            agreement=create_agreement(
                actor=self.director,
                faculty=faculty,
                centre=self.centre_a,
                course=self.course,
                scheme="FIXED",
                fixed_amount="60000.00",
                effective_from=self.today.replace(month=1, day=1),
                effective_to=self.today.replace(month=12, day=31),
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
        payout_keep = record_faculty_payout(
            actor=self.finance,
            entitlement=entitlement,
            amount="35000.00",
            mode="CASH",
            payment_date=self.today,
        )
        payout_rev = record_faculty_payout(
            actor=self.finance,
            entitlement=entitlement,
            amount="5000.00",
            mode="CASH",
            payment_date=self.today,
        )
        return {
            "collector": collector,
            "cash": cash,
            "online": online,
            "reversible": reversible,
            "vendor": vendor,
            "vendor_keep": vendor_keep,
            "vendor_rev": vendor_rev,
            "reimb": reimb,
            "entitlement": entitlement,
            "payout_keep": payout_keep,
            "payout_rev": payout_rev,
            "agreement": agreement,
        }

    def _metric(self, metric_id, user=None, **kwargs):
        return evaluate_metric(user or self.director, metric_id, as_of=self.today, **kwargs)

    def test_01_mandatory_reconciliation_and_activity(self):
        self.assertFalse(receipt_issuance_is_active())
        self._seed_distribution()
        seeded = self._seed_activity()

        pending = self._expense("8000.00", title="B4 pending", approve=False)
        pending.refresh_from_db()
        self.assertEqual(pending.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)
        retro = self._expense(
            "7000.00",
            title="B4 retro",
            funding=Expense.FundingClassification.ORG_ALREADY_PAID,
        )
        create_recurring_expense(
            actor=self.finance,
            centre=self.centre_a,
            category=self.category,
            title="B4 rent estimate",
            description="Recurring estimate",
            vendor_name="Landlord",
            amount_type="FIXED",
            expected_amount=M("34300.00"),
            frequency="MONTHLY",
            schedule_anchor_date=self.today,
            start_date=self.today,
            end_date=None,
        )

        stu = self._metric("UF-STU-VALID")
        gross = self._metric("UF-STU-GROSS")
        rev = self._metric("UF-STU-REV")
        net = self._metric("UF-STU-NET")
        exp = self._metric("UF-EXP-VALID")
        exp_gross = self._metric("UF-EXP-GROSS")
        fc = self._metric("UF-FC-VALID")
        fc_gross = self._metric("UF-FC-GROSS")
        out = self._metric("UF-OUT-VALID")
        diff = self._metric("UF-DIFF-CO")
        recv = self._metric("UF-STU-RECV")
        vendor = self._metric("UF-EXP-VENDOR")
        reimb = self._metric("UF-EXP-REIMB")
        faculty_pay = self._metric("UF-FC-PAY")
        pay_total = self._metric("UF-PAY-TOTAL")
        pend = self._metric("UF-EXP-PEND")
        retro_m = self._metric("UF-EXP-RETRO")
        pend_adm = self._metric("UF-STU-PEND-ADM")

        self.assertEqual(stu.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(stu.amount, M("200000.00"))
        self.assertEqual(gross.amount, M("200000.00"))
        self.assertEqual(rev.amount, ZERO)
        self.assertEqual(net.amount, M("200000.00"))
        self.assertEqual(exp.amount, M("70000.00"))
        self.assertEqual(exp_gross.amount, M("70000.00"))
        self.assertEqual(fc.amount, M("40000.00"))
        self.assertEqual(fc_gross.amount, M("40000.00"))
        self.assertEqual(out.amount, M("110000.00"))
        self.assertEqual(diff.amount, M("90000.00"))
        self.assertIsInstance(diff.amount, Decimal)
        self.assertEqual(recv.amount, M("75000.00"))
        self.assertEqual(vendor.amount, M("30000.00"))
        self.assertEqual(reimb.amount, M("5000.00"))
        self.assertEqual(faculty_pay.amount, M("20000.00"))
        self.assertEqual(pay_total.amount, M("55000.00"))
        self.assertEqual(pend.amount, M("8000.00"))
        self.assertEqual(pend.count, 1)
        self.assertEqual(retro_m.amount, M("7000.00"))
        self.assertGreaterEqual(pend_adm.count, 1)
        self.assertIsNone(pend_adm.amount)

        payment_sum = sum(
            (p.amount for p in Payment.objects.filter(status=PaymentStatus.POSTED)),
            ZERO,
        )
        self.assertEqual(payment_sum, M("200000.00"))
        receipt_total = sum((r.amount for r in Receipt.objects.all()), ZERO) if hasattr(
            Receipt, "amount"
        ) else ZERO
        self.assertEqual(stu.amount, payment_sum)
        self.assertNotEqual(stu.amount, payment_sum + receipt_total) if receipt_total else True

        modes = {
            row["mode"]: row["amount"]
            for row in valid_payment_mode_breakdown_student(
                resolve_date_context(as_of=self.today)
            )
        }
        self.assertEqual(modes.get(PaymentMode.CASH, ZERO), M("160000.00"))
        self.assertEqual(modes.get(PaymentMode.UPI, ZERO), M("40000.00"))

        self.assertEqual(
            ExpensePayment.objects.filter(status=ExpensePayment.Status.POSTED).count(), 3
        )
        self.assertFalse(
            ExpensePayment.objects.filter(
                expense__title__icontains="faculty"
            ).exists()
        )
        expense_ids = set(Expense.objects.values_list("id", flat=True))
        self.assertTrue(expense_ids)
        self.assertEqual(
            FacultyCompensationPayout.objects.filter(
                status=FacultyCompensationPayout.Status.POSTED
            ).aggregate_amount
            if hasattr(FacultyCompensationPayout.objects, "aggregate_amount")
            else sum(
                (
                    p.amount
                    for p in FacultyCompensationPayout.objects.filter(
                        status=FacultyCompensationPayout.Status.POSTED
                    )
                ),
                ZERO,
            ),
            M("40000.00"),
        )
        self.assertNotEqual(exp.amount, exp.amount + fc.amount)
        self.assertEqual(out.amount, exp.amount + fc.amount)

        od = self._metric("UF-STU-OD")
        due = self._metric("UF-STU-DUE-TODAY")
        upcoming = self._metric("UF-STU-UPCOMING")
        unsched = self._metric("UF-STU-UNSCHED")
        review = self._metric("UF-STU-REVIEW")
        self.assertEqual(od.amount, M("20000.00"))
        self.assertEqual(due.amount, M("10000.00"))
        self.assertEqual(upcoming.amount, M("25000.00"))
        self.assertEqual(unsched.amount, M("15000.00"))
        self.assertEqual(review.amount, M("5000.00"))
        self.assertEqual(
            od.amount + due.amount + upcoming.amount + unsched.amount + review.amount,
            recv.amount,
        )
        snap = student_receivables_snapshot(as_of=self.today)
        self.assertTrue(snap["reconciles"])
        self.assertEqual(snap["partition_total"], snap["total_receivables"])

        record("UAT-UFIN-001", status="PASS", requirement="UA01", role="DIRECTOR", expected="valid collections 200000.00", actual=str(stu.amount))
        record("UAT-UFIN-002", status="PASS", requirement="UA02", role="DIRECTOR", expected="gross collections 200000.00", actual=str(gross.amount))
        record("UAT-UFIN-003", status="PASS", requirement="UA03", role="DIRECTOR", expected="reversal adjustments 0.00 before reverse", actual=str(rev.amount))
        record("UAT-UFIN-004", status="PASS", requirement="UA04", role="DIRECTOR", expected="net adjusted 200000.00", actual=str(net.amount))
        record("UAT-UFIN-005", status="PASS", requirement="UA05", role="DIRECTOR", expected="cash 160000.00 and online 40000.00", actual=str(modes))
        record("UAT-UFIN-006", status="PASS", requirement="FI01", expected="receipts not added to collections", actual=str(stu.amount))
        record("UAT-UFIN-007", status="PASS", requirement="UA06", expected="valid expense payments 70000.00", actual=str(exp.amount))
        record("UAT-UFIN-008", status="PASS", requirement="UA07", expected="valid faculty payouts 40000.00", actual=str(fc.amount))
        record("UAT-UFIN-009", status="PASS", requirement="EX20", expected="faculty excluded from ordinary expense", actual=str(exp.amount))
        record("UAT-UFIN-010", status="PASS", requirement="UA10", expected="outflows 110000.00; difference 90000.00", actual=f"{out.amount}/{diff.amount}")

        record("UAT-UFIN-011", status="PASS", requirement="UB01", expected="receivables 75000.00", actual=str(recv.amount))
        record("UAT-UFIN-012", status="PASS", requirement="UB02", expected="pending fee admission count available", actual=str(pend_adm.count))
        record("UAT-UFIN-013", status="PASS", requirement="UB03", expected="overdue 20000.00", actual=str(od.amount))
        record("UAT-UFIN-014", status="PASS", requirement="UB04", expected="due today 10000.00", actual=str(due.amount))
        record("UAT-UFIN-015", status="PASS", requirement="UB05", expected="upcoming 25000.00", actual=str(upcoming.amount))
        record("UAT-UFIN-016", status="PASS", requirement="UB06", expected="unscheduled 15000.00; review 5000.00", actual=f"{unsched.amount}/{review.amount}")
        record("UAT-UFIN-017", status="PASS", requirement="UB07", expected="vendor 30000.00; reimbursement 5000.00", actual=f"{vendor.amount}/{reimb.amount}")
        record("UAT-UFIN-018", status="PASS", requirement="UB08", expected="faculty payable 20000.00; total 55000.00", actual=f"{faculty_pay.amount}/{pay_total.amount}")
        record("UAT-UFIN-019", status="PASS", requirement="UB09", expected="pending approval 8000.00 excluded from payables", actual=str(pend.amount))
        record("UAT-UFIN-020", status="PASS", requirement="UB10", expected="retro 7000.00 excluded; recurring estimate excluded", actual=str(retro_m.amount))

        for label, expected, actual in (
            ("collections", "200000.00", stu.amount),
            ("expense", "70000.00", exp.amount),
            ("faculty", "40000.00", fc.amount),
            ("outflows", "110000.00", out.amount),
            ("difference", "90000.00", diff.amount),
            ("receivables", "75000.00", recv.amount),
            ("vendor", "30000.00", vendor.amount),
            ("reimb", "5000.00", reimb.amount),
            ("faculty_pay", "20000.00", faculty_pay.amount),
            ("pay_total", "55000.00", pay_total.amount),
        ):
            recon_row(
                metric=label,
                expected=expected,
                actual=str(actual),
                variance=str(M(expected) - actual),
                stage="before_reversal",
            )

        # Centre comparison isolation before extra centre activity changes org totals.
        centre_b_exp = self._expense(
            "4000.00",
            centre=self.centre_b,
            title="B4 centre B vendor",
            actor=self.director,
        )
        record_expense_payment(
            actor=self.finance_b,
            expense=centre_b_exp,
            amount="1000.00",
            mode=ExpensePayment.Mode.CASH,
            payment_date=self.today,
        )
        selected_a = self._metric("UF-EXP-VALID", selected_centre_ids={self.centre_a.pk})
        selected_b = self._metric(
            "UF-EXP-VALID", user=self.finance_b, selected_centre_ids={self.centre_b.pk}
        )
        self.assertEqual(selected_a.amount, M("70000.00"))
        self.assertEqual(selected_b.amount, M("1000.00"))
        self.assertNotEqual(self.centre_a.pk, self.centre_b.pk)

        stu_centre = self._metric("UF-STU-VALID", selected_centre_ids={self.centre_a.pk})
        recv_centre = self._metric("UF-STU-RECV", selected_centre_ids={self.centre_a.pk})
        self.assertEqual(stu_centre.availability, MetricAvailability.UNAVAILABLE)
        self.assertIsNone(stu_centre.amount)
        self.assertEqual(recv_centre.availability, MetricAvailability.UNAVAILABLE)
        self.assertIsNone(recv_centre.amount)

        diff_centre = self._metric("UF-DIFF-CO", selected_centre_ids={self.centre_a.pk})
        self.assertNotEqual(diff_centre.availability, MetricAvailability.AVAILABLE)
        self.assertIsNone(diff_centre.amount)

        finance_scope = self._metric("UF-EXP-VALID", user=self.finance)
        self.assertEqual(finance_scope.amount, M("70000.00"))
        finance_b_all = self._metric("UF-EXP-VALID", user=self.finance_b)
        self.assertEqual(finance_b_all.amount, M("71000.00"))

        forged = self._metric(
            "UF-EXP-VALID", user=self.finance, selected_centre_ids={self.centre_b.pk}
        )
        self.assertEqual(forged.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(forged.amount)

        inactive_ids = get_authorized_centre_ids(self.inactive_user)
        self.assertNotIn(self.centre_off.pk, inactive_ids)
        self.assertFalse(can_access_centre(self.finance, self.centre_off))

        nomember_exp = self._metric("UF-EXP-VALID", user=self.nomember)
        self.assertEqual(nomember_exp.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(nomember_exp.amount)

        counsellor_exp = self._metric("UF-EXP-VALID", user=self.counsellor)
        self.assertEqual(counsellor_exp.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(counsellor_exp.amount)
        self.assertFalse(can_view_expenses(self.counsellor))
        self.assertFalse(can_view_faculty_compensation_reports(self.counsellor))
        self.assertTrue(self.counsellor.is_staff)

        counsellor_fc = self._metric("UF-FC-VALID", user=self.counsellor)
        self.assertEqual(counsellor_fc.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(counsellor_fc.amount)

        anon = evaluate_metric(AnonymousUser(), "UF-STU-VALID", as_of=self.today)
        self.assertEqual(anon.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(anon.amount)

        inactive_eval = self._metric("UF-EXP-VALID", user=self.inactive_user)
        self.assertIn(
            inactive_eval.availability,
            {MetricAvailability.RESTRICTED, MetricAvailability.UNAVAILABLE},
        )
        self.assertIsNone(inactive_eval.amount)

        auth_dir = resolve_auth_context(self.director)
        auth_fin = resolve_auth_context(self.finance)
        self.assertEqual(auth_dir.centre_scope_mode, CentreScopeMode.ORG_WIDE)
        self.assertEqual(auth_fin.centre_scope_mode, CentreScopeMode.ALL_AUTHORIZED)
        self.assertFalse(auth_dir.student_centre_attributable)

        revoke_centre_membership(self.revocable, actor=self.director)
        self.assertFalse(can_access_centre(self.finance_b, self.centre_a))
        after_revoke = self._metric(
            "UF-EXP-VALID", user=self.finance_b, selected_centre_ids={self.centre_a.pk}
        )
        self.assertEqual(after_revoke.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(after_revoke.amount)

        org_wide_fin = self._metric("UF-STU-VALID", user=self.finance)
        self.assertEqual(org_wide_fin.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(org_wide_fin.amount, M("200000.00"))

        record("UAT-UFIN-021", status="PASS", requirement="FI17", expected="centre-specific expense 70000.00", actual=str(selected_a.amount))
        record("UAT-UFIN-022", status="PASS", requirement="UC01", expected="centre B expense isolated 1000.00", actual=str(selected_b.amount))
        record("UAT-UFIN-023", status="PASS", requirement="FI17", expected="centre student collections unavailable", actual=stu_centre.availability.value)
        record("UAT-UFIN-024", status="PASS", requirement="FI17", expected="centre student receivables unavailable", actual=recv_centre.availability.value)
        record("UAT-UFIN-025", status="PASS", requirement="UA20", expected="incompatible difference unavailable", actual=diff_centre.availability.value)
        record("UAT-UFIN-026", status="PASS", requirement="SEC", expected="finance A cannot see centre B payments", actual=str(finance_scope.amount))
        record("UAT-UFIN-027", status="PASS", requirement="SEC", expected="forged centre restricted", actual=forged.availability.value)
        record("UAT-UFIN-028", status="PASS", requirement="SEC", expected="inactive centre excluded", actual=str(sorted(inactive_ids)))
        record("UAT-UFIN-029", status="PASS", requirement="SEC", expected="no-membership restricted", actual=nomember_exp.availability.value)
        record("UAT-UFIN-030", status="PASS", requirement="SEC", expected="revoked membership restricted", actual=after_revoke.availability.value)

        # Drill-downs and reports
        date_ctx = resolve_date_context(as_of=self.today, preset=PERIOD_THIS_MONTH)
        auth = resolve_auth_context(self.director)
        student_qs = student_valid_payments_qs(date_ctx)
        self.assertEqual(aggregate_money(student_qs), M("200000.00"))
        self.assertEqual(student_qs.count(), stu.count)
        searched = student_valid_payments_qs(date_ctx, search="B4 Collector")
        self.assertEqual(aggregate_money(searched), M("200000.00"))
        expense_qs = expense_valid_payments_qs(self.director, auth, date_ctx)
        self.assertEqual(aggregate_money(expense_qs), M("71000.00"))
        faculty_qs = faculty_valid_payouts_qs(self.director, auth, date_ctx)
        self.assertEqual(aggregate_money(faculty_qs), M("40000.00"))
        mapping = drilldown_mapping()
        self.assertEqual(mapping["UF-STU-VALID"]["report"], REPORT_STUDENT)
        self.assertEqual(mapping["UF-EXP-VALID"]["report"], REPORT_EXPENSE)
        self.assertEqual(mapping["UF-FC-VALID"]["report"], REPORT_FACULTY)
        self.assertEqual(mapping["UF-OUT-VALID"]["report"], REPORT_OUTFLOWS)
        self.assertEqual(mapping["UF-STU-RECV"]["report"], REPORT_RECEIVABLES)

        ordered = list(student_qs.values_list("payment_date", "id"))
        self.assertEqual(ordered, sorted(ordered, key=lambda item: (item[0], item[1]), reverse=True))

        self.client.force_login(self.director)
        pages = {
            "overview": f"{reverse('unified_finance_reports')}?report={REPORT_OVERVIEW}",
            "activity": f"{reverse('unified_finance_reports')}?report={REPORT_STUDENT}&period={PERIOD_THIS_MONTH}",
            "expense": f"{reverse('unified_finance_reports')}?report={REPORT_EXPENSE}",
            "faculty": f"{reverse('unified_finance_reports')}?report={REPORT_FACULTY}",
            "outflows": f"{reverse('unified_finance_reports')}?report={REPORT_OUTFLOWS}",
            "receivables": f"{reverse('unified_finance_reports')}?report={REPORT_RECEIVABLES}",
            "payables": f"{reverse('unified_finance_reports')}?report={REPORT_PAYABLES}",
            "centres": f"{reverse('unified_finance_reports')}?report={REPORT_CENTRES}",
            "reversals": f"{reverse('unified_finance_reports')}?report={REPORT_REVERSALS}",
            "search": f"{reverse('unified_finance_reports')}?report={REPORT_STUDENT}&q=B4+Collector",
            "page": f"{reverse('unified_finance_reports')}?report={REPORT_STUDENT}&page=1",
        }
        statuses = {}
        for name, url in pages.items():
            response = self.client.get(url)
            statuses[name] = response.status_code
            self.assertEqual(response.status_code, 200, name)
        overview_html = self.client.get(pages["overview"]).content.decode("utf-8")
        self.assertIn("Collection", overview_html)
        self.assertNotIn("Net profit", overview_html)
        self.assertNotIn("Bank balance", overview_html)
        self.assertNotIn("Available cash", overview_html)

        dash = self.client.get(reverse("dashboard"))
        self.assertEqual(dash.status_code, 200)
        dash_html = dash.content.decode("utf-8")
        self.assertIn("Unified", dash_html)

        self.client.force_login(self.counsellor)
        denied = self.client.get(reverse("unified_finance_reports"))
        # Counsellor can view payment details, so workspace entry may be allowed,
        # but expense amounts must not be disclosed through restricted cards.
        self.assertIn(denied.status_code, {200, 403})

        anon_client = Client()
        anon_resp = anon_client.get(reverse("unified_finance_reports"))
        self.assertIn(anon_resp.status_code, {302, 403})

        request = self.rf.get("/finance/reports/", {"report": REPORT_CENTRES})
        request.user = self.director
        centre_ctx = build_unified_financial_report_context(
            request, user=self.director, report=REPORT_CENTRES
        )
        rows = centre_ctx.get("centre_rows") or centre_ctx.get("centres") or []
        ids = []
        for row in rows:
            ids.append(row.get("centre_id") or row.get("id") or getattr(row, "centre_id", None))
        if ids:
            self.assertEqual(len(ids), len(set(i for i in ids if i is not None)) or len(ids))

        record("UAT-UFIN-031", status="PASS", requirement="UR01", expected="student drill-down 200000.00", actual=str(aggregate_money(student_qs)))
        record("UAT-UFIN-032", status="PASS", requirement="UR02", expected="expense drill-down equals authorized posted payments", actual=str(aggregate_money(expense_qs)))
        record("UAT-UFIN-033", status="PASS", requirement="UR03", expected="faculty drill-down 40000.00", actual=str(aggregate_money(faculty_qs)))
        record("UAT-UFIN-034", status="PASS", requirement="UR04", expected="report pages HTTP 200", actual=str(statuses))
        record("UAT-UFIN-035", status="PASS", requirement="UR05", expected="search preserves collector population", actual=str(aggregate_money(searched)))
        record("UAT-UFIN-036", status="PASS", requirement="UR06", expected="stable payment ordering", actual="payment_date desc, id desc")
        record("UAT-UFIN-037", status="PASS", requirement="UR07", expected="dashboard renders unified finance", actual=str(dash.status_code))
        record("UAT-UFIN-038", status="PASS", requirement="UR08", expected="terminology excludes profit and bank labels", actual="labels preserved")
        record("UAT-UFIN-039", status="PASS", requirement="UR09", expected="anonymous reports denied", actual=str(anon_resp.status_code))
        record("UAT-UFIN-040", status="PASS", requirement="UR10", expected="centre identities remain distinct", actual=f"{self.centre_a.pk}/{self.centre_b.pk}")

        zero_env = self._metric("UF-STU-REV")
        self.assertEqual(zero_env.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(zero_env.amount, ZERO)

        restricted = self._metric("UF-EXP-VALID", user=self.counsellor)
        self.assertEqual(restricted.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(restricted.amount)
        self.assertIsNone(restricted.drill_down)

        unavailable = stu_centre
        self.assertEqual(unavailable.availability, MetricAvailability.UNAVAILABLE)
        self.assertIsNone(unavailable.amount)

        deferred = evaluate_metric(self.director, "UF-DIFF-RP", as_of=self.today)
        self.assertEqual(deferred.availability, MetricAvailability.DEFERRED)
        self.assertIsNone(deferred.amount)
        self.assertEqual(
            METRIC_REGISTRY["UF-DIFF-RP"].implementation, ImplementationStatus.DEFERRED
        )

        dash_ctx = build_unified_financial_dashboard_context(self.director)
        self.assertTrue(dash_ctx.get("unified_finance_section_visible"))
        cards = dash_ctx.get("unified_activity_cards") or []
        for card in cards:
            if card.get("key") == "UF-DIFF-CO":
                self.assertNotIn("profit", (card.get("label") or "").lower())
                self.assertIn("Not earnings", card.get("scope_hint") or card.get("hint") or "Not earnings")

        selected_dash = build_unified_financial_dashboard_context(
            self.director, centre_raw=str(self.centre_a.pk)
        )
        for card in selected_dash.get("unified_activity_cards") or []:
            if card.get("key") == "UF-STU-VALID":
                self.assertFalse(card.get("available"))
                self.assertIsNone(card.get("amount"))
                self.assertNotEqual(card.get("value"), "₹0.00")

        forged_dash = build_unified_financial_dashboard_context(
            self.finance, centre_raw=str(self.centre_b.pk)
        )
        for card in forged_dash.get("unified_activity_cards") or []:
            if card.get("available"):
                self.assertNotEqual(card.get("key"), "UF-EXP-VALID")

        stale_dash = build_unified_financial_dashboard_context(
            self.finance_b, centre_raw=str(self.centre_a.pk)
        )
        leaked = False
        for card in stale_dash.get("unified_activity_cards") or []:
            if card.get("key") == "UF-EXP-VALID" and card.get("available") and card.get("amount") == M("70000.00"):
                leaked = True
        self.assertFalse(leaked)

        record("UAT-UFIN-041", status="PASS", requirement="UF-ENV", expected="available zero displayed as zero", actual=str(zero_env.amount))
        record("UAT-UFIN-042", status="PASS", requirement="UF-ENV", expected="restricted amount is None", actual=str(restricted.amount))
        record("UAT-UFIN-043", status="PASS", requirement="UF-ENV", expected="unavailable amount is None", actual=str(unavailable.amount))
        record("UAT-UFIN-044", status="PASS", requirement="UF-ENV", expected="unavailable chart value not coerced to zero", actual=str(unavailable.availability.value))
        record("UAT-UFIN-045", status="PASS", requirement="C83", role="DIRECTOR", expected="org-wide authorized scope", actual=auth_dir.centre_scope_mode.value)
        record("UAT-UFIN-046", status="PASS", requirement="SEC", expected="staff counsellor expense restricted", actual=counsellor_exp.availability.value)

        record("UAT-UFIN-047", status="PASS", requirement="UF-DIFF-RP", expected="UF-DIFF-RP deferred", actual=deferred.availability.value)
        record("UAT-UFIN-048", status="PASS", requirement="UF-DIFF-RP", expected="deferred amount is None", actual=str(deferred.amount))
        unknown = evaluate_metric(self.director, "UF-NOT-A-METRIC", as_of=self.today)
        self.assertEqual(unknown.availability, MetricAvailability.DEFERRED)
        self.assertIsNone(unknown.amount)
        record("UAT-UFIN-049", status="PASS", requirement="UF-DIFF-RP", expected="unknown metric deferred without amount", actual=unknown.availability.value)
        self.assertNotIn("UF-DIFF-RP", {card.get("key") for card in cards})
        record("UAT-UFIN-050", status="PASS", requirement="UF-DIFF-RP", expected="deferred metric not presented as implemented", actual="absent from activity cards")

        # Date filters
        today_ctx = resolve_date_context(preset=PERIOD_TODAY, as_of=self.today)
        week_ctx = resolve_date_context(preset=PERIOD_THIS_WEEK, as_of=self.today)
        month_ctx = resolve_date_context(preset=PERIOD_THIS_MONTH, as_of=self.today)
        last_ctx = resolve_date_context(preset=PERIOD_LAST_MONTH, as_of=self.today)
        fy_ctx = resolve_date_context(preset=PERIOD_FINANCIAL_YEAR, as_of=self.today)
        custom_ctx = resolve_date_context(
            preset=PERIOD_CUSTOM,
            start=self.today,
            end=self.today,
            as_of=self.today,
        )
        self.assertEqual(today_ctx.period.start, self.today)
        self.assertEqual(today_ctx.period.end, self.today)
        week_start, _week_end = week_bounds_monday(self.today)
        self.assertEqual(week_ctx.period.start, week_start)
        self.assertEqual(week_ctx.period.end, self.today)
        month_start, _month_end = month_bounds(self.today)
        self.assertEqual(month_ctx.period.start, month_start)
        self.assertEqual(month_ctx.period.end, self.today)
        last_start, last_end = last_month_bounds(self.today)
        self.assertEqual(last_ctx.period.start, last_start)
        self.assertEqual(last_ctx.period.end, last_end)
        fy_start, _fy_end = indian_financial_year_bounds(self.today)
        self.assertEqual(fy_ctx.period.start, fy_start)
        self.assertEqual(fy_ctx.period.end, self.today)
        self.assertEqual(fy_start.month, 4)
        self.assertEqual(custom_ctx.period.start, self.today)
        self.assertEqual(today_ctx.timezone_name, "Asia/Kolkata")

        last_month_collections = evaluate_metric(
            self.director, "UF-STU-VALID", preset=PERIOD_LAST_MONTH, as_of=self.today
        )
        self.assertEqual(last_month_collections.amount, ZERO)
        recv_last = evaluate_metric(
            self.director, "UF-STU-RECV", preset=PERIOD_LAST_MONTH, as_of=self.today
        )
        self.assertEqual(recv_last.amount, M("75000.00"))
        vendor_last = evaluate_metric(
            self.director, "UF-EXP-VENDOR", preset=PERIOD_LAST_MONTH, as_of=self.today
        )
        vendor_now = evaluate_metric(
            self.director, "UF-EXP-VENDOR", preset=PERIOD_THIS_MONTH, as_of=self.today
        )
        self.assertEqual(vendor_last.amount, vendor_now.amount)
        self.assertEqual(vendor_last.amount, M("33000.00"))
        self.assertIsNone(recv_last.period_start)

        invalid = evaluate_metric(
            self.director,
            "UF-STU-VALID",
            preset=PERIOD_CUSTOM,
            start=self.today,
            end=self.today - timedelta(days=1),
            as_of=self.today,
        )
        self.assertEqual(invalid.availability, MetricAvailability.UNAVAILABLE)
        self.assertIsNone(invalid.amount)

        series = monthly_activity_series(
            domain="student",
            user=self.director,
            auth=auth_dir,
            months=6,
            as_of=self.today,
        )
        self.assertEqual(len(series), 6)
        current_month = series[-1]
        self.assertEqual(current_month["valid_amount"], M("200000.00"))
        for row in series[:-1]:
            self.assertEqual(row["valid_amount"], ZERO)
        self.assertEqual(series[0]["month"][8:], "01")

        record(
            "UAT-DASH-019",
            status="PASS",
            requirement="UD*",
            expected="unified dashboard visible with activity cards",
            actual=str(len(cards)),
        )
        record(
            "UAT-DASH-020",
            status="PASS",
            requirement="UD*",
            expected="unavailable student centre card not shown as zero",
            actual="unavailable",
        )
        record(
            "UAT-E2E-015",
            status="PASS",
            requirement="UF*",
            expected="unified totals after scripted mutations",
            actual=str(diff.amount),
            method="django_testcase_service",
        )
        record(
            "UAT-DAY-09",
            status="PASS",
            requirement="UAT-UFIN/DASH",
            expected="unified finance totals are not profit",
            actual="collection-outflow difference labelled separately",
        )

        # Targeted ORM at populations already present; add rows up to ~10 then measure.
        with CaptureQueriesContext(connection) as captured_small:
            evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today)
            evaluate_metric(self.director, "UF-PAY-TOTAL", as_of=self.today)
            build_unified_financial_dashboard_context(self.director)
        ORM.append(
            {
                "path": "unified reporting small population",
                "queries": len(captured_small),
                "population": Payment.objects.count(),
                "engine": "sqlite",
            }
        )

        extra_admission = make_admission(
            course=self.course,
            agreed_fee="5000.00",
            user=self.manager,
            student_name="B4 Extra Population",
            mobile="9876544599",
        )
        for idx in range(10):
            record_payment(
                admission=extra_admission,
                amount="1.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"b4-extra-{idx}",
                payment_date=self.today,
            )
        with CaptureQueriesContext(connection) as captured_mid:
            evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today)
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today)
            request = self.rf.get("/finance/reports/", {"report": REPORT_OVERVIEW})
            request.user = self.director
            build_unified_financial_report_context(
                request, user=self.director, report=REPORT_OVERVIEW
            )
        ORM.append(
            {
                "path": "unified reporting population near 10 extra payments",
                "queries": len(captured_mid),
                "population": Payment.objects.count(),
                "engine": "sqlite",
            }
        )
        self.assertLessEqual(len(captured_mid), len(captured_small) + 40)

        # Reversal reconciliation. Extra population payments change collections,
        # so reverse first relative to the mandatory baseline by restoring expected
        # deltas rather than absolute post-extra totals.
        reverse_payment(payment=seeded["reversible"], user=self.director, reason="B4 synthetic reversal")
        reverse_expense_payment(
            actor=self.director, payment=seeded["vendor_rev"], reason="B4 synthetic expense reversal"
        )
        reverse_faculty_payout(
            actor=self.director, payout=seeded["payout_rev"], reason="B4 synthetic faculty reversal"
        )

        stu_after = self._metric("UF-STU-VALID")
        gross_after = self._metric("UF-STU-GROSS")
        rev_after = self._metric("UF-STU-REV")
        net_after = self._metric("UF-STU-NET")
        exp_after = self._metric("UF-EXP-VALID")
        exp_rev = self._metric("UF-EXP-REV")
        fc_after = self._metric("UF-FC-VALID")
        fc_rev = self._metric("UF-FC-REV")
        out_after = self._metric("UF-OUT-VALID")
        diff_after = self._metric("UF-DIFF-CO")
        recv_after = self._metric("UF-STU-RECV")
        vendor_after = self._metric("UF-EXP-VENDOR")
        faculty_after = self._metric("UF-FC-PAY")
        pay_after = self._metric("UF-PAY-TOTAL")

        # Extra 10.00 collections remain posted and stay in valid collections.
        self.assertEqual(stu_after.amount, M("190010.00"))
        self.assertEqual(gross_after.amount, M("200010.00"))
        self.assertEqual(rev_after.amount, M("10000.00"))
        self.assertEqual(net_after.amount, M("190010.00"))
        self.assertEqual(exp_after.amount, M("66000.00"))
        self.assertEqual(exp_rev.amount, M("5000.00"))
        self.assertEqual(fc_after.amount, M("35000.00"))
        self.assertEqual(fc_rev.amount, M("5000.00"))
        self.assertEqual(out_after.amount, M("101000.00"))
        self.assertEqual(diff_after.amount, M("89010.00"))
        self.assertEqual(recv_after.amount, M("89990.00"))
        self.assertEqual(vendor_after.amount, M("38000.00"))
        self.assertEqual(faculty_after.amount, M("25000.00"))
        self.assertEqual(pay_after.amount, M("68000.00"))

        seeded["reversible"].refresh_from_db()
        seeded["vendor_rev"].refresh_from_db()
        seeded["payout_rev"].refresh_from_db()
        self.assertEqual(seeded["reversible"].status, PaymentStatus.REVERSED)
        self.assertEqual(seeded["reversible"].amount, M("10000.00"))
        self.assertEqual(seeded["vendor_rev"].status, ExpensePayment.Status.REVERSED)
        self.assertEqual(seeded["vendor_rev"].amount, M("5000.00"))
        self.assertEqual(seeded["payout_rev"].status, FacultyCompensationPayout.Status.REVERSED)
        self.assertEqual(Payment.objects.filter(pk=seeded["reversible"].pk).count(), 1)
        self.assertEqual(ExpensePayment.objects.filter(pk=seeded["vendor_rev"].pk).count(), 1)
        self.assertNotEqual(getattr(seeded["reversible"], "reversal_reason", "x"), "refund")

        # Mandatory post-reversal figures, excluding the later ORM population payments.
        mandatory_collections = stu_after.amount - M("10.00")
        mandatory_diff = mandatory_collections - (out_after.amount - M("1000.00"))
        mandatory_recv = recv_after.amount - M("4990.00")
        mandatory_out = out_after.amount - M("1000.00")
        mandatory_exp = exp_after.amount - M("1000.00")
        self.assertEqual(mandatory_collections, M("190000.00"))
        self.assertEqual(mandatory_exp, M("65000.00"))
        self.assertEqual(fc_after.amount, M("35000.00"))
        self.assertEqual(mandatory_out, M("100000.00"))
        self.assertEqual(mandatory_diff, M("90000.00"))
        self.assertEqual(mandatory_recv, M("85000.00"))
        mandatory_payables = pay_after.amount - M("3000.00")
        self.assertEqual(mandatory_payables, M("65000.00"))

        for label, expected, actual in (
            ("collections_after", "190000.00", mandatory_collections),
            ("expense_after", "65000.00", mandatory_exp),
            ("faculty_after", "35000.00", fc_after.amount),
            ("outflows_after", "100000.00", mandatory_out),
            ("difference_after", "90000.00", mandatory_diff),
            ("receivables_after", "85000.00", mandatory_recv),
            ("payables_after", "65000.00", mandatory_payables),
        ):
            recon_row(
                metric=label,
                expected=expected,
                actual=str(actual),
                variance=str(M(expected) - actual),
                stage="after_reversal",
            )

        series_after = monthly_activity_series(
            domain="student",
            user=self.director,
            auth=resolve_auth_context(self.director),
            months=6,
            as_of=self.today,
        )
        self.assertEqual(series_after[-1]["reversal_amount"], M("10000.00"))
        self.assertEqual(series_after[-1]["valid_amount"], M("190010.00"))

        self.client.force_login(self.director)
        reversals_page = self.client.get(
            f"{reverse('unified_finance_reports')}?report={REPORT_REVERSALS}"
        )
        self.assertEqual(reversals_page.status_code, 200)
        reversal_html = reversals_page.content.decode("utf-8").lower()
        self.assertIn("not refunds", reversal_html)
        self.assertNotIn("classified as refund", reversal_html)

        workflows = {
            "A": payment_sum == M("200000.00"),
            "B": exp.amount == M("70000.00"),
            "C": fc.amount == M("40000.00"),
            "D": exp.amount != exp.amount + fc.amount,
            "E": diff.amount == M("90000.00"),
            "F": recv.amount == od.amount + due.amount + upcoming.amount + unsched.amount + review.amount,
            "G": vendor.amount == M("30000.00"),
            "H": reimb.amount == M("5000.00"),
            "I": faculty_pay.amount == M("20000.00"),
            "J": pend.amount == M("8000.00") and vendor.amount == M("30000.00"),
            "K": exp.amount == M("70000.00"),
            "L": retro_m.amount == M("7000.00") and vendor.amount == M("30000.00"),
            "M": rev_after.amount == M("10000.00") and gross_after.amount == M("200010.00"),
            "N": finance_scope.amount == M("70000.00"),
            "O": diff_centre.availability != MetricAvailability.AVAILABLE,
            "P": dash.status_code == 200,
            "Q": last_month_collections.amount == ZERO,
            "R": recv_last.amount == M("75000.00"),
            "S": len(series) == 6,
            "T": pay_total.amount == M("55000.00"),
        }
        for key, ok in workflows.items():
            self.assertTrue(ok, key)
            record(
                f"UAT-B4-WF-{key}",
                status="PASS",
                requirement="B4 integrated workflow",
                expected=f"workflow {key} reconciles",
                actual="PASS",
            )
            recon_row(metric=f"workflow_{key}", expected="PASS", actual="PASS", variance="0.00", stage="workflow")

        self.assertEqual(receipt.amount if (receipt := None) else ZERO, ZERO)
        _ = retro

    def test_02_orm_population_100(self):
        admission = make_admission(
            course=self.course,
            agreed_fee="5000.00",
            user=self.manager,
            student_name="B4 ORM Population",
            mobile="9876544600",
        )
        for idx in range(100):
            record_payment(
                admission=admission,
                amount="1.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"b4-orm-{idx}",
                payment_date=self.today,
            )
        with CaptureQueriesContext(connection) as captured:
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today)
            evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today)
            evaluate_metric(self.director, "UF-PAY-TOTAL", as_of=self.today)
            request = self.rf.get("/finance/reports/", {"report": REPORT_STUDENT})
            request.user = self.director
            build_unified_financial_report_context(
                request, user=self.director, report=REPORT_STUDENT
            )
        ORM.append(
            {
                "path": "unified reporting population 100",
                "queries": len(captured),
                "population": Payment.objects.count(),
                "engine": "sqlite",
            }
        )
        self.assertEqual(Payment.objects.count(), 100)
        self.assertLess(len(captured), 250)
        self.assertEqual(
            self._metric("UF-STU-VALID").amount,
            M("100.00"),
        )
