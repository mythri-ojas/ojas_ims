"""P020-B1 unified financial reporting foundation — core service tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre, revoke_centre_membership
from apps.core.centres import create_centre
from apps.core.models import UserCentreMembership
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expense_reports import payment_activity_for_period
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from django.core.files.uploadedfile import SimpleUploadedFile
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import (
    record_faculty_payout,
    reverse_faculty_payout,
)
from apps.finance.faculty_compensation_reports import payout_activity_for_period
from apps.finance.fee_followups import business_today
from apps.finance.models import (
    Expense,
    ExpenseAttachment,
    ExpensePayment,
    FacultyCompensationPayout,
    Payment,
)
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_reporting import (
    DEFAULT_PERIOD,
    PERIOD_CUSTOM,
    PERIOD_FINANCIAL_YEAR,
    PERIOD_LAST_MONTH,
    PERIOD_THIS_MONTH,
    PERIOD_THIS_WEEK,
    PERIOD_TODAY,
    CentreScopeMode,
    FinancialDomain,
    MetricAvailability,
    ReasonCode,
    ZERO,
    assert_read_only_models,
    evaluate_foundation_metrics,
    evaluate_metric,
    evaluate_scope_compatibility,
    list_foundation_metric_ids,
    resolve_auth_context,
    resolve_date_context,
)
from common.choices import PaymentMode


class UnifiedFinanceB1Base(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="ufb1_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb1_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb1_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb1_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb1_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="UFA", name="UF Centre A")
        self.centre_b = create_centre(actor=self.director, code="UFB", name="UF Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="UF Rent", code="UFR")
        self.course = make_course(name="UF Course", course_code="UFC")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="UF Student",
            mobile="9876510001",
        )
        self.faculty = Faculty.objects.create(
            name="UF Faculty", mobile="9000888001", is_active=True
        )
        self.faculty.courses.add(self.course)
        ag = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course,
            scheme="FIXED",
            fixed_amount="125000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.agreement = activate_agreement(actor=self.director, agreement=ag)

    def _pdf(self, name="uf.pdf"):
        return SimpleUploadedFile(name, b"%PDF-1.4 uf", content_type="application/pdf")

    def _approved_expense(self, *, amount, centre=None, title="UF Expense", actor=None):
        centre = centre or self.centre_a
        actor = actor or (
            self.manager if centre_id_eq(centre, self.centre_a) else self.admin
        )
        exp = create_expense_draft(
            actor=actor,
            centre=centre,
            category=self.cat,
            title=title,
            expense_date=self.today,
            vendor_name="UF Vendor",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        add_expense_attachment(
            actor=actor,
            expense=exp,
            upload=self._pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        pending = submit_expense(actor=actor, expense=exp)
        approver = self.director if actor.pk != self.director.pk else self.admin
        return approve_expense(actor=approver, expense=pending)

    def _approved_entitlement(self, *, period_offset=0):
        start = self.today + timedelta(days=period_offset)
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=self.agreement,
            period_start=start,
            period_end=start,
        )
        pending = submit_entitlement(actor=self.manager, entitlement=draft)
        return approve_entitlement(actor=self.admin, entitlement=pending)


def centre_id_eq(centre, other) -> bool:
    return getattr(centre, "pk", None) == getattr(other, "pk", None)


class AuthAndDateContextTests(UnifiedFinanceB1Base):
    def test_auth_director_org_wide(self):
        auth = resolve_auth_context(self.director)
        self.assertTrue(auth.org_wide_centre_access)
        self.assertEqual(auth.centre_scope_mode, CentreScopeMode.ORG_WIDE)
        self.assertTrue(auth.can_view_student_finance)
        self.assertTrue(auth.can_view_expense_finance)
        self.assertTrue(auth.can_view_faculty_finance)
        self.assertFalse(auth.student_centre_attributable)

    def test_auth_counsellor_student_only(self):
        auth = resolve_auth_context(self.counsellor)
        self.assertTrue(auth.can_view_student_finance)
        self.assertFalse(auth.can_view_expense_finance)
        self.assertFalse(auth.can_view_faculty_finance)

    def test_auth_unauthenticated(self):
        auth = resolve_auth_context(None)
        self.assertFalse(auth.is_authenticated)
        self.assertFalse(auth.can_view_student_finance)

    def test_auth_inactive_user(self):
        self.finance.is_active = False
        self.finance.save(update_fields=["is_active"])
        auth = resolve_auth_context(self.finance)
        self.assertFalse(auth.is_authenticated and auth.is_active)
        self.assertFalse(auth.can_view_expense_finance)

    def test_unauthorized_centre_selection_denied(self):
        auth = resolve_auth_context(
            self.manager, selected_centre_ids={self.centre_b.pk}
        )
        self.assertEqual(auth.centre_scope_mode, CentreScopeMode.NONE)
        env = evaluate_metric(
            self.manager,
            "UF-EXP-VALID",
            selected_centre_ids={self.centre_b.pk},
            as_of=self.today,
        )
        self.assertEqual(env.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(env.amount)
        self.assertEqual(env.reason_code, ReasonCode.CENTRE_SCOPE_DENIED)

    def test_date_presets_and_custom(self):
        d = resolve_date_context(preset=PERIOD_THIS_MONTH, as_of=self.today)
        self.assertEqual(d.timezone_name, "Asia/Kolkata")
        self.assertEqual(d.period.preset, PERIOD_THIS_MONTH)
        self.assertLessEqual(d.period.end, self.today)
        self.assertEqual(d.aware_start.tzinfo.key, "Asia/Kolkata")

        week = resolve_date_context(preset=PERIOD_THIS_WEEK, as_of=self.today)
        self.assertEqual(week.period.start.weekday(), 0)

        fy = resolve_date_context(preset=PERIOD_FINANCIAL_YEAR, as_of=date(2026, 5, 15))
        self.assertEqual(fy.fy_start, date(2026, 4, 1))
        self.assertEqual(fy.fy_end, date(2027, 3, 31))

        leap = resolve_date_context(preset=PERIOD_CUSTOM, start=date(2024, 2, 29), end=date(2024, 2, 29))
        self.assertEqual(leap.period.start, date(2024, 2, 29))

        with self.assertRaises(ValidationError):
            resolve_date_context(preset=PERIOD_CUSTOM, start=date(2026, 3, 1), end=date(2026, 2, 1))

        with self.assertRaises(ValidationError):
            resolve_date_context(preset=PERIOD_CUSTOM, start=None, end=None)

    def test_march_april_fy_boundary(self):
        mar = resolve_date_context(preset=PERIOD_FINANCIAL_YEAR, as_of=date(2026, 3, 31))
        self.assertEqual(mar.fy_start, date(2025, 4, 1))
        apr = resolve_date_context(preset=PERIOD_FINANCIAL_YEAR, as_of=date(2026, 4, 1))
        self.assertEqual(apr.fy_start, date(2026, 4, 1))

    def test_last_month_and_today(self):
        today_p = resolve_date_context(preset=PERIOD_TODAY, as_of=self.today)
        self.assertEqual(today_p.period.start, self.today)
        last = resolve_date_context(preset=PERIOD_LAST_MONTH, as_of=date(2026, 4, 15))
        self.assertEqual(last.period.start, date(2026, 3, 1))
        self.assertEqual(last.period.end, date(2026, 3, 31))


class AvailabilityEnvelopeTests(UnifiedFinanceB1Base):
    def test_available_zero_authorized_empty(self):
        env = evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today)
        self.assertEqual(env.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(env.amount, ZERO)
        self.assertIsInstance(env.amount, Decimal)
        self.assertEqual(env.amount, Decimal("0.00"))

    def test_restricted_no_amount_counsellor_expense(self):
        with mock.patch(
            "apps.finance.unified_financial_reporting.expense_payment_activity"
        ) as spy:
            env = evaluate_metric(self.counsellor, "UF-EXP-VALID", as_of=self.today)
            spy.assert_not_called()
        self.assertEqual(env.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(env.amount)
        self.assertIsNone(env.drill_down)
        self.assertEqual(env.reason_code, ReasonCode.DOMAIN_PERMISSION_DENIED)

    def test_deferred_uf_diff_rp(self):
        env = evaluate_metric(self.director, "UF-DIFF-RP", as_of=self.today)
        self.assertEqual(env.availability, MetricAvailability.DEFERRED)
        self.assertIsNone(env.amount)
        self.assertEqual(env.reason_code, ReasonCode.METRIC_DEFERRED)

    def test_combined_outflow_deferred_when_compatible(self):
        env = evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today)
        self.assertEqual(env.availability, MetricAvailability.DEFERRED)
        self.assertIsNone(env.amount)
        self.assertTrue(env.extra.get("compatibility_ok"))

    def test_combined_diff_incompatible_for_scoped_manager(self):
        env = evaluate_metric(self.manager, "UF-DIFF-CO", as_of=self.today)
        self.assertIn(
            env.availability,
            (MetricAvailability.UNAVAILABLE, MetricAvailability.DEFERRED),
        )
        self.assertIsNone(env.amount)
        self.assertEqual(env.reason_code, ReasonCode.INCOMPATIBLE_SCOPE)


class DomainAdapterTests(UnifiedFinanceB1Base):
    def test_representative_amounts_match_helpers(self):
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="ufb1-stu-1",
            payment_date=self.today,
        )
        exp = self._approved_expense(amount="115000.00")
        record_expense_payment(
            actor=self.finance,
            expense=exp,
            amount="85000.00",
            mode="CASH",
            payment_date=self.today,
        )
        ent = self._approved_entitlement(period_offset=0)
        record_faculty_payout(
            actor=self.finance,
            entitlement=ent,
            amount="92500.00",
            mode="CASH",
            payment_date=self.today,
        )

        stu = evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today)
        exp_env = evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today)
        fc = evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today)

        period = resolve_date_context(preset=PERIOD_THIS_MONTH, as_of=self.today).period
        exp_snap = payment_activity_for_period(self.director, period)
        fc_snap = payout_activity_for_period(self.director, period)

        self.assertEqual(stu.amount, Decimal("350000.00"))
        self.assertEqual(exp_env.amount, exp_snap.valid_posted_amount)
        self.assertEqual(exp_env.amount, Decimal("85000.00"))
        self.assertEqual(fc.amount, fc_snap.valid_posted_amount)
        self.assertEqual(fc.amount, Decimal("92500.00"))
        self.assertEqual(stu.centre_scope_mode, CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value)

    def test_reversals_excluded_from_valid(self):
        p = record_payment(
            admission=self.admission,
            amount="10000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="ufb1-rev-stu",
            payment_date=self.today,
        )
        reverse_payment(payment=p, user=self.director, reason="UF B1 reverse student")
        stu = evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today)
        self.assertEqual(stu.amount, ZERO)

        exp = self._approved_expense(amount="5000.00", title="UF Rev Exp")
        ep = record_expense_payment(
            actor=self.finance,
            expense=exp,
            amount="5000.00",
            mode="CASH",
            payment_date=self.today,
        )
        reverse_expense_payment(
            actor=self.director, payment=ep, reason="UF B1 reverse expense"
        )
        exp_env = evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today)
        self.assertEqual(exp_env.amount, ZERO)

        ent = self._approved_entitlement(period_offset=1)
        fp = record_faculty_payout(
            actor=self.finance,
            entitlement=ent,
            amount="7500.00",
            mode="CASH",
            payment_date=self.today,
        )
        reverse_faculty_payout(
            actor=self.director, payout=fp, reason="UF B1 reverse faculty"
        )
        fc = evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today)
        self.assertEqual(fc.amount, ZERO)
        self.assertTrue(
            Payment.objects.filter(pk=p.pk, status="REVERSED").exists()
        )
        self.assertTrue(
            ExpensePayment.objects.filter(pk=ep.pk, status="REVERSED").exists()
        )
        self.assertTrue(
            FacultyCompensationPayout.objects.filter(pk=fp.pk, status="REVERSED").exists()
        )

    def test_ex20_expense_helper_excludes_faculty_payout(self):
        ent = self._approved_entitlement(period_offset=2)
        record_faculty_payout(
            actor=self.finance,
            entitlement=ent,
            amount="1000.00",
            mode="CASH",
            payment_date=self.today,
        )
        exp_env = evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today)
        fc = evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today)
        self.assertEqual(exp_env.amount, ZERO)
        self.assertEqual(fc.amount, Decimal("1000.00"))

    def test_centre_scoped_finance_isolation(self):
        exp_a = self._approved_expense(amount="1000.00", centre=self.centre_a, title="A")
        exp_b = self._approved_expense(
            amount="2000.00", centre=self.centre_b, title="B", actor=self.admin
        )
        record_expense_payment(
            actor=self.director, expense=exp_a, amount="1000.00", mode="CASH", payment_date=self.today
        )
        record_expense_payment(
            actor=self.director, expense=exp_b, amount="2000.00", mode="CASH", payment_date=self.today
        )
        mgr = evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today)
        self.assertEqual(mgr.amount, Decimal("1000.00"))
        dir_all = evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today)
        self.assertEqual(dir_all.amount, Decimal("3000.00"))
        dir_a = evaluate_metric(
            self.director,
            "UF-EXP-VALID",
            as_of=self.today,
            selected_centre_ids={self.centre_a.pk},
        )
        self.assertEqual(dir_a.amount, Decimal("1000.00"))

    def test_membership_revocation(self):
        exp = self._approved_expense(amount="500.00")
        record_expense_payment(
            actor=self.finance, expense=exp, amount="500.00", mode="CASH", payment_date=self.today
        )
        membership = UserCentreMembership.objects.get(
            user=self.finance, centre=self.centre_a, is_active=True
        )
        revoke_centre_membership(membership, actor=self.director)
        env = evaluate_metric(self.finance, "UF-EXP-VALID", as_of=self.today)
        self.assertEqual(env.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(env.amount)

    def test_read_only_models_list(self):
        names = assert_read_only_models()
        self.assertIn("Payment", names)
        self.assertIn("FacultyCompensationPayout", names)

    def test_foundation_metric_ids(self):
        ids = list_foundation_metric_ids()
        self.assertEqual(set(ids), {"UF-STU-VALID", "UF-EXP-VALID", "UF-FC-VALID"})


class CompatibilityAndOrmTests(UnifiedFinanceB1Base):
    def test_expense_faculty_compatible_without_student(self):
        auth = resolve_auth_context(self.director)
        compat = evaluate_scope_compatibility(
            auth, domains=(FinancialDomain.EXPENSE, FinancialDomain.FACULTY)
        )
        self.assertTrue(compat.compatible)
        self.assertTrue(compat.centre_comparable)

    def test_orm_foundation_request_bounded(self):
        with CaptureQueriesContext(connection) as ctx0:
            evaluate_foundation_metrics(self.director, as_of=self.today)
        baseline = len(ctx0.captured_queries)

        for i in range(10):
            record_payment(
                admission=self.admission,
                amount="10.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"ufb1-orm-{i}",
                payment_date=self.today,
            )
        with CaptureQueriesContext(connection) as ctx10:
            evaluate_foundation_metrics(self.director, as_of=self.today)
        # Foundation must not grow unboundedly with row count (no N+1 per payment).
        self.assertLessEqual(len(ctx10.captured_queries), baseline + 15)

    def test_restricted_skips_student_queryset(self):
        # Anonymous — student adapter must not run aggregation meaningfully
        with mock.patch(
            "apps.finance.unified_financial_reporting.Payment.objects.filter"
        ) as spy:
            env = evaluate_metric(None, "UF-STU-VALID", as_of=self.today)
            spy.assert_not_called()
        self.assertEqual(env.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(env.amount)

    def test_default_period_this_month(self):
        self.assertEqual(DEFAULT_PERIOD, PERIOD_THIS_MONTH)
        results = evaluate_foundation_metrics(self.director, as_of=self.today)
        self.assertIn("UF-STU-VALID", results)
        self.assertIn("UF-DIFF-RP", results)
