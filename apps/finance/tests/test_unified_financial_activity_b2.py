"""P020-B2 unified financial activity and reversal integration tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout, reverse_faculty_payout
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, Payment
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_activity import (
    monthly_activity_series,
    valid_payment_mode_breakdown_student,
)
from apps.finance.unified_financial_reporting import (
    PERIOD_CUSTOM,
    CentreScopeMode,
    MetricAvailability,
    ReasonCode,
    ZERO,
    evaluate_metric,
    list_activity_metric_ids,
    resolve_auth_context,
    resolve_date_context,
)
from common.choices import PaymentMode


class UnifiedFinanceB2Base(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="ufb2_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb2_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb2_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb2_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb2_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="U2A", name="B2 Centre A")
        self.centre_b = create_centre(actor=self.director, code="U2B", name="B2 Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B2 Cat", code="B2C")
        self.course = make_course(name="B2 Course", course_code="B2X")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B2 Student",
            mobile="9876522201",
        )
        self.faculty = Faculty.objects.create(
            name="B2 Faculty", mobile="9000888222", is_active=True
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

    def _pdf(self):
        return SimpleUploadedFile("b2.pdf", b"%PDF-1.4 b2", content_type="application/pdf")

    def _expense(self, amount, *, centre=None, title="B2 Exp", actor=None):
        centre = centre or self.centre_a
        actor = actor or (self.manager if centre.pk == self.centre_a.pk else self.admin)
        exp = create_expense_draft(
            actor=actor,
            centre=centre,
            category=self.cat,
            title=title,
            expense_date=self.today,
            vendor_name="B2 Vendor",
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
        submit_expense(actor=actor, expense=exp)
        approver = self.director if actor.pk != self.director.pk else self.admin
        return approve_expense(actor=approver, expense=exp)

    def _entitlement(self, *, offset=0):
        start = self.today + timedelta(days=offset)
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=self.agreement,
            period_start=start,
            period_end=start,
        )
        submit_entitlement(actor=self.manager, entitlement=draft)
        return approve_entitlement(actor=self.admin, entitlement=draft)

    def _seed_reconciliation(self):
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b2-stu-350k",
            payment_date=self.today,
        )
        exp = self._expense("85000.00", title="B2 recon exp")
        ep = record_expense_payment(
            actor=self.finance,
            expense=exp,
            amount="85000.00",
            mode="CASH",
            payment_date=self.today,
        )
        ent = self._entitlement(offset=0)
        fp = record_faculty_payout(
            actor=self.finance,
            entitlement=ent,
            amount="92500.00",
            mode="CASH",
            payment_date=self.today,
        )
        return ep, fp


class ActivityCatalogueTests(UnifiedFinanceB2Base):
    def test_activity_metric_ids_registered(self):
        ids = set(list_activity_metric_ids())
        for mid in (
            "UF-STU-GROSS",
            "UF-STU-VALID",
            "UF-STU-REV",
            "UF-STU-NET",
            "UF-EXP-GROSS",
            "UF-EXP-VALID",
            "UF-EXP-REV",
            "UF-EXP-NET",
            "UF-FC-GROSS",
            "UF-FC-VALID",
            "UF-FC-REV",
            "UF-FC-NET",
            "UF-OUT-VALID",
            "UF-DIFF-CO",
            "UF-DIFF-NET",
        ):
            self.assertIn(mid, ids)
        self.assertNotIn("UF-DIFF-RP", ids)

    def test_mandatory_reconciliation(self):
        self._seed_reconciliation()
        stu = evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today)
        exp = evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today)
        fc = evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today)
        out = evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today)
        diff = evaluate_metric(self.director, "UF-DIFF-CO", as_of=self.today)
        self.assertEqual(stu.amount, Decimal("350000.00"))
        self.assertEqual(exp.amount, Decimal("85000.00"))
        self.assertEqual(fc.amount, Decimal("92500.00"))
        self.assertEqual(out.amount, Decimal("177500.00"))
        self.assertEqual(diff.amount, Decimal("172500.00"))
        self.assertIsInstance(diff.amount, Decimal)

    def test_same_period_reversal_reconciliation(self):
        record_payment(
            admission=self.admission,
            amount="340000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b2-stu-340",
            payment_date=self.today,
        )
        p10 = record_payment(
            admission=self.admission,
            amount="10000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b2-stu-10",
            payment_date=self.today,
        )
        exp = self._expense("85000.00", title="B2 rev exp")
        ep80 = record_expense_payment(
            actor=self.finance, expense=exp, amount="80000.00", mode="CASH", payment_date=self.today
        )
        ep5 = record_expense_payment(
            actor=self.finance, expense=exp, amount="5000.00", mode="CASH", payment_date=self.today
        )
        ent = self._entitlement(offset=0)
        record_faculty_payout(
            actor=self.finance, entitlement=ent, amount="85000.00", mode="CASH", payment_date=self.today
        )
        fp75 = record_faculty_payout(
            actor=self.finance, entitlement=ent, amount="7500.00", mode="CASH", payment_date=self.today
        )
        reverse_payment(payment=p10, user=self.director, reason="B2 stu reverse")
        reverse_expense_payment(actor=self.director, payment=ep5, reason="B2 exp reverse 5k")
        reverse_faculty_payout(actor=self.director, payout=fp75, reason="B2 fc reverse")

        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount,
            Decimal("340000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-GROSS", as_of=self.today).amount,
            Decimal("350000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-REV", as_of=self.today).amount,
            Decimal("10000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).amount,
            Decimal("80000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-GROSS", as_of=self.today).amount,
            Decimal("85000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-REV", as_of=self.today).amount,
            Decimal("5000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today).amount,
            Decimal("85000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-GROSS", as_of=self.today).amount,
            Decimal("92500.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-REV", as_of=self.today).amount,
            Decimal("7500.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today).amount,
            Decimal("165000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-DIFF-CO", as_of=self.today).amount,
            Decimal("175000.00"),
        )
        self.assertIsNotNone(ep80.pk)


class CrossPeriodAndAvailabilityTests(UnifiedFinanceB2Base):
    def test_cross_period_reversal(self):
        nov = date(2025, 11, 15)
        dec = date(2025, 12, 15)
        # Record with service defaults, then assign synthetic Nov payment_date /
        # Dec reversed_at for isolated cross-period architecture verification.
        p = record_payment(
            admission=self.admission,
            amount="10000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b2-nov-stu",
            payment_date=self.today,
        )
        exp = self._expense("5000.00", title="Nov exp")
        ep = record_expense_payment(
            actor=self.director,
            expense=exp,
            amount="5000.00",
            mode="CASH",
            payment_date=self.today,
        )
        ent = self._entitlement(offset=0)
        fp = record_faculty_payout(
            actor=self.director,
            entitlement=ent,
            amount="7500.00",
            mode="CASH",
            payment_date=self.today,
        )
        Payment.objects.filter(pk=p.pk).update(payment_date=nov)
        type(ep).objects.filter(pk=ep.pk).update(payment_date=nov)
        type(fp).objects.filter(pk=fp.pk).update(payment_date=nov)
        reverse_payment(payment=p, user=self.director, reason="Dec reverse stu")
        reverse_expense_payment(actor=self.director, payment=ep, reason="Dec reverse exp")
        reverse_faculty_payout(actor=self.director, payout=fp, reason="Dec reverse fc")
        from django.utils import timezone
        from datetime import datetime, time
        from zoneinfo import ZoneInfo

        ist = ZoneInfo("Asia/Kolkata")
        dec_ts = timezone.make_aware(datetime.combine(dec, time(12, 0)), ist)
        Payment.objects.filter(pk=p.pk).update(reversed_at=dec_ts)
        type(ep).objects.filter(pk=ep.pk).update(reversed_at=dec_ts)
        type(fp).objects.filter(pk=fp.pk).update(reversed_at=dec_ts)

        nov_kwargs = dict(preset=PERIOD_CUSTOM, start=date(2025, 11, 1), end=date(2025, 11, 30))
        dec_kwargs = dict(preset=PERIOD_CUSTOM, start=date(2025, 12, 1), end=date(2025, 12, 31))

        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-GROSS", **nov_kwargs).amount, Decimal("10000.00")
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-VALID", **nov_kwargs).amount, ZERO
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-REV", **nov_kwargs).amount, ZERO
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-NET", **nov_kwargs).amount, Decimal("10000.00")
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-GROSS", **nov_kwargs).amount, Decimal("5000.00")
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-GROSS", **nov_kwargs).amount, Decimal("7500.00")
        )

        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-GROSS", **dec_kwargs).amount, ZERO
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-REV", **dec_kwargs).amount, Decimal("10000.00")
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-NET", **dec_kwargs).amount, Decimal("-10000.00")
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-REV", **dec_kwargs).amount, Decimal("5000.00")
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-NET", **dec_kwargs).amount, Decimal("-5000.00")
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-REV", **dec_kwargs).amount, Decimal("7500.00")
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-NET", **dec_kwargs).amount, Decimal("-7500.00")
        )
        # Combined adjusted: -10k - (-5k) - (-7.5k) wait: stu_net - exp_net - fc_net
        # = -10000 - (-5000) - (-7500) = -10000 +5000 +7500 = 2500
        self.assertEqual(
            evaluate_metric(self.director, "UF-DIFF-NET", **dec_kwargs).amount, Decimal("2500.00")
        )

    def test_unavailable_faculty_component(self):
        exp = self._expense("85000.00")
        record_expense_payment(
            actor=self.finance, expense=exp, amount="85000.00", mode="CASH", payment_date=self.today
        )
        with mock.patch(
            "apps.finance.unified_financial_activity.evaluate_faculty_activity_metric"
        ) as spy:
            # counsellor: faculty restricted without calling if short-circuit — use real counsellor
            pass
        out = evaluate_metric(self.counsellor, "UF-OUT-VALID", as_of=self.today)
        self.assertEqual(out.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(out.amount)
        exp_m = evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today)
        self.assertEqual(exp_m.amount, Decimal("85000.00"))

    def test_centre_incompatibility_for_diff_co(self):
        self._seed_reconciliation()
        # Manager: expense/faculty available; student org-level incompatible for DIFF-CO
        self.assertEqual(
            evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today).availability,
            MetricAvailability.AVAILABLE,
        )
        self.assertEqual(
            evaluate_metric(self.manager, "UF-FC-VALID", as_of=self.today).availability,
            MetricAvailability.AVAILABLE,
        )
        self.assertEqual(
            evaluate_metric(self.manager, "UF-OUT-VALID", as_of=self.today).availability,
            MetricAvailability.AVAILABLE,
        )
        diff = evaluate_metric(self.manager, "UF-DIFF-CO", as_of=self.today)
        self.assertEqual(diff.availability, MetricAvailability.UNAVAILABLE)
        self.assertIsNone(diff.amount)
        self.assertEqual(diff.reason_code, ReasonCode.INCOMPATIBLE_SCOPE)
        # Student still available as org-level for manager (payment view)
        self.assertEqual(
            evaluate_metric(self.manager, "UF-STU-VALID", as_of=self.today).centre_scope_mode,
            CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value,
        )

    def test_auth_before_agg_restricted_faculty(self):
        with mock.patch(
            "apps.finance.unified_financial_activity.faculty_activity_for_period"
        ) as spy:
            env = evaluate_metric(self.counsellor, "UF-FC-VALID", as_of=self.today)
            spy.assert_not_called()
        self.assertEqual(env.availability, MetricAvailability.RESTRICTED)

    def test_monthly_and_mode_breakdown(self):
        record_payment(
            admission=self.admission,
            amount="100.00",
            mode=PaymentMode.UPI,
            user=self.admin,
            idempotency_key="b2-mode-upi",
            payment_date=self.today,
            external_reference="UPI-B2",
        )
        dctx = resolve_date_context(as_of=self.today)
        modes = valid_payment_mode_breakdown_student(dctx)
        self.assertTrue(any(m["mode"] == PaymentMode.UPI for m in modes))
        auth = resolve_auth_context(self.director)
        series = monthly_activity_series(
            domain="student", user=self.director, auth=auth, months=6, as_of=self.today
        )
        self.assertEqual(len(series), 6)
        self.assertTrue(all("valid_amount" in row for row in series))

    def test_orm_bounded(self):
        self._seed_reconciliation()
        with CaptureQueriesContext(connection) as ctx:
            for mid in list_activity_metric_ids():
                evaluate_metric(self.director, mid, as_of=self.today)
        # Activity catalogue should not explode unboundedly.
        self.assertLessEqual(len(ctx.captured_queries), 200)
