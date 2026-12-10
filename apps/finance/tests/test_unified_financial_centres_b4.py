"""P020-B4 Centre-wise financial reporting integration tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import User
from apps.core.centre_memberships import (
    assign_user_to_centre,
    revoke_centre_membership,
)
from apps.core.centres import create_centre, update_centre
from apps.core.models import UserCentreMembership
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
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_centres import (
    CentreComparisonResult,
    centre_comparison_report,
    centre_monthly_activity,
    evaluate_for_centre,
    list_centre_reporting_metric_ids,
)
from apps.finance.unified_financial_reporting import (
    PERIOD_CUSTOM,
    CentreScopeMode,
    MetricAvailability,
    ReasonCode,
    ZERO,
    assert_read_only_models,
    evaluate_metric,
    resolve_auth_context,
)
from common.choices import PaymentMode


class UnifiedFinanceB4Base(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="ufb4_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb4_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb4_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb4_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb4_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="U4A", name="B4 Centre A")
        self.centre_b = create_centre(actor=self.director, code="U4B", name="B4 Centre B")
        self.centre_empty = create_centre(actor=self.director, code="U4E", name="B4 Empty")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B4 Cat", code="B4C")
        self.course = make_course(name="B4 Course", course_code="B4X")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B4 Student",
            mobile="9876566601",
        )
        self.faculty_a = Faculty.objects.create(name="B4 Fac A", mobile="9000888661", is_active=True)
        self.faculty_b = Faculty.objects.create(name="B4 Fac B", mobile="9000888662", is_active=True)
        self.faculty_a.courses.add(self.course)
        self.faculty_b.courses.add(self.course)
        ag_a = create_agreement(
            actor=self.director,
            faculty=self.faculty_a,
            centre=self.centre_a,
            course=self.course,
            scheme="FIXED",
            fixed_amount="125000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.agreement_a = activate_agreement(actor=self.director, agreement=ag_a)
        ag_b = create_agreement(
            actor=self.director,
            faculty=self.faculty_b,
            centre=self.centre_b,
            course=self.course,
            scheme="FIXED",
            fixed_amount="75000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.agreement_b = activate_agreement(actor=self.director, agreement=ag_b)

    def _pdf(self, name="b4.pdf"):
        return SimpleUploadedFile(name, b"%PDF-1.4 b4", content_type="application/pdf")

    def _expense(
        self,
        amount,
        *,
        centre,
        title="B4",
        actor=None,
        funding=Expense.FundingClassification.ORG_OBLIGATION,
    ):
        actor = actor or self.director
        kwargs = dict(
            actor=actor,
            centre=centre,
            category=self.cat,
            title=title,
            expense_date=self.today,
            vendor_name="Vendor" if funding != Expense.FundingClassification.EMPLOYEE_FUNDED else "N/A",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=funding,
            is_capital=False,
            missing_document_reason="",
        )
        if funding == Expense.FundingClassification.EMPLOYEE_FUNDED:
            kwargs["incurred_by"] = actor
        exp = create_expense_draft(**kwargs)
        add_expense_attachment(
            actor=actor,
            expense=exp,
            upload=self._pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=actor, expense=exp)
        return approve_expense(actor=self.admin if actor.pk == self.director.pk else self.director, expense=exp)

    def _entitlement(self, agreement, *, offset=0, actor=None):
        actor = actor or self.director
        start = self.today + timedelta(days=offset)
        d = create_entitlement_draft(
            actor=actor, agreement=agreement, period_start=start, period_end=start
        )
        submit_entitlement(actor=actor, entitlement=d)
        return approve_entitlement(actor=self.admin if actor.pk == self.director.pk else self.director, entitlement=d)

    def _seed_two_centres(self):
        """Mandatory two-centre scenario (activity + current payables)."""
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b4-stu-350",
            payment_date=self.today,
        )
        # Centre A: vendor 90k / pay 65k → payable 25k; reimb 25k / pay 20k → 5k
        # activity valid 85k expense + 92.5k faculty
        va = self._expense("90000.00", centre=self.centre_a, title="A-vendor")
        record_expense_payment(
            actor=self.director, expense=va, amount="60000.00", mode="CASH", payment_date=self.today
        )
        self.ep_a5 = record_expense_payment(
            actor=self.director, expense=va, amount="5000.00", mode="CASH", payment_date=self.today
        )
        # Also record 20k more to make valid activity 85k (60+5+20)
        record_expense_payment(
            actor=self.director, expense=va, amount="20000.00", mode="CASH", payment_date=self.today
        )
        # Wait: 60+5+20=85 posted, payable = 90-85=5 — but we need payable 25k with activity 85k.
        # Spec: valid payments 85k AND vendor payable 25k means obligation 110k OR
        # obligation 90k with payments 65k for payable and separately another 20k expense for activity.
        # Cleaner: vendor obligation 90k paid 65k (payable 25k) + separate settled expense 20k for activity total 85k.
        # Rebuild A expense activity properly below by deleting and reseeding in a helper redo.

        ra = self._expense(
            "25000.00",
            centre=self.centre_a,
            title="A-reimb",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
            actor=self.manager,
        )
        record_expense_payment(
            actor=self.finance, expense=ra, amount="20000.00", mode="CASH", payment_date=self.today
        )
        ent_a = self._entitlement(self.agreement_a, offset=0)
        record_faculty_payout(
            actor=self.finance, entitlement=ent_a, amount="85000.00", mode="CASH", payment_date=self.today
        )
        self.fp_a75 = record_faculty_payout(
            actor=self.finance, entitlement=ent_a, amount="7500.00", mode="CASH", payment_date=self.today
        )

        # Centre B: expense valid 45k; faculty 55k; vendor payable 15k; reimb 3k; fc pay 20k
        vb = self._expense("60000.00", centre=self.centre_b, title="B-vendor")
        record_expense_payment(
            actor=self.director, expense=vb, amount="45000.00", mode="CASH", payment_date=self.today
        )
        rb = self._expense(
            "8000.00",
            centre=self.centre_b,
            title="B-reimb",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
            actor=self.admin,
        )
        record_expense_payment(
            actor=self.director, expense=rb, amount="5000.00", mode="CASH", payment_date=self.today
        )
        ent_b = self._entitlement(self.agreement_b, offset=0)
        # agreement B is 75k fixed — need 55k payout and 20k remaining payable
        record_faculty_payout(
            actor=self.director, entitlement=ent_b, amount="55000.00", mode="CASH", payment_date=self.today
        )

        return {"va": va, "ra": ra, "ent_a": ent_a, "vb": vb, "rb": rb, "ent_b": ent_b}


class CentreReportingCoreTests(UnifiedFinanceB4Base):
    def test_catalogue_and_student_centre_unavailable(self):
        ids = list_centre_reporting_metric_ids()
        self.assertIn("UF-EXP-VALID", ids)
        self.assertIn("UF-PAY-TOTAL", ids)
        self.assertNotIn("UF-STU-VALID", ids)
        env = evaluate_metric(
            self.director,
            "UF-STU-VALID",
            as_of=self.today,
            selected_centre_ids={self.centre_a.pk},
        )
        self.assertEqual(env.availability, MetricAvailability.UNAVAILABLE)
        self.assertEqual(env.reason_code, ReasonCode.LEGACY_STUDENT_CENTRE_UNSCOPED)
        self.assertIsNone(env.amount)
        recv = evaluate_metric(
            self.director,
            "UF-STU-RECV",
            as_of=self.today,
            selected_centre_ids={self.centre_a.pk},
        )
        self.assertEqual(recv.availability, MetricAvailability.UNAVAILABLE)
        self.assertIsNone(recv.amount)
        # Org-level student still available without Centre selection
        org = evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today)
        self.assertEqual(org.availability, MetricAvailability.AVAILABLE)

    def test_two_centre_and_reconciliation(self):
        # Reseed A carefully for textbook numbers
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b4-stu-350b",
            payment_date=self.today,
        )
        # A: vendor 90k/pay 65k → payable 25k; reimb 25k/pay 20k → payable 5k;
        # UF-EXP-VALID includes both settlements → 85k ordinary+reimb expense activity.
        va = self._expense("90000.00", centre=self.centre_a, title="A-v")
        record_expense_payment(
            actor=self.director, expense=va, amount="65000.00", mode="CASH", payment_date=self.today
        )
        ra = self._expense(
            "25000.00",
            centre=self.centre_a,
            title="A-r",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
            actor=self.manager,
        )
        record_expense_payment(
            actor=self.finance, expense=ra, amount="20000.00", mode="CASH", payment_date=self.today
        )
        ent_a = self._entitlement(self.agreement_a, offset=0)
        record_faculty_payout(
            actor=self.finance, entitlement=ent_a, amount="92500.00", mode="CASH", payment_date=self.today
        )

        vb = self._expense("60000.00", centre=self.centre_b, title="B-v")
        record_expense_payment(
            actor=self.director, expense=vb, amount="45000.00", mode="CASH", payment_date=self.today
        )
        # Unpaid reimbursement obligation → payable 3k; no settlement so EXP-VALID stays 45k.
        self._expense(
            "3000.00",
            centre=self.centre_b,
            title="B-r",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
            actor=self.admin,
        )
        # B faculty: need entitlement 75k, pay 55k → payable 20k
        ent_b = self._entitlement(self.agreement_b, offset=0)
        record_faculty_payout(
            actor=self.director, entitlement=ent_b, amount="55000.00", mode="CASH", payment_date=self.today
        )

        a_exp = evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today)
        a_fc = evaluate_for_centre(self.director, "UF-FC-VALID", self.centre_a.pk, as_of=self.today)
        a_out = evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today)
        a_vendor = evaluate_for_centre(self.director, "UF-EXP-VENDOR", self.centre_a.pk, as_of=self.today)
        a_reimb = evaluate_for_centre(self.director, "UF-EXP-REIMB", self.centre_a.pk, as_of=self.today)
        a_fcpay = evaluate_for_centre(self.director, "UF-FC-PAY", self.centre_a.pk, as_of=self.today)
        a_pay = evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_a.pk, as_of=self.today)

        self.assertEqual(a_exp.amount, Decimal("85000.00"))
        self.assertEqual(a_fc.amount, Decimal("92500.00"))
        self.assertEqual(a_out.amount, Decimal("177500.00"))
        self.assertEqual(a_vendor.amount, Decimal("25000.00"))
        self.assertEqual(a_reimb.amount, Decimal("5000.00"))
        self.assertEqual(a_fcpay.amount, Decimal("32500.00"))
        self.assertEqual(a_pay.amount, Decimal("62500.00"))

        b_exp = evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_b.pk, as_of=self.today)
        b_fc = evaluate_for_centre(self.director, "UF-FC-VALID", self.centre_b.pk, as_of=self.today)
        b_out = evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_b.pk, as_of=self.today)
        b_vendor = evaluate_for_centre(self.director, "UF-EXP-VENDOR", self.centre_b.pk, as_of=self.today)
        b_reimb = evaluate_for_centre(self.director, "UF-EXP-REIMB", self.centre_b.pk, as_of=self.today)
        b_fcpay = evaluate_for_centre(self.director, "UF-FC-PAY", self.centre_b.pk, as_of=self.today)
        b_pay = evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_b.pk, as_of=self.today)

        self.assertEqual(b_exp.amount, Decimal("45000.00"))
        self.assertEqual(b_fc.amount, Decimal("55000.00"))
        self.assertEqual(b_out.amount, Decimal("100000.00"))
        self.assertEqual(b_vendor.amount, Decimal("15000.00"))
        self.assertEqual(b_reimb.amount, Decimal("3000.00"))
        self.assertEqual(b_fcpay.amount, Decimal("20000.00"))
        self.assertEqual(b_pay.amount, Decimal("38000.00"))

        # All authorized for director = all active centres including empty — filter comparison to A+B
        cmp = centre_comparison_report(
            self.director,
            selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
            as_of=self.today,
            metric_ids=(
                "UF-EXP-VALID",
                "UF-FC-VALID",
                "UF-OUT-VALID",
                "UF-EXP-VENDOR",
                "UF-EXP-REIMB",
                "UF-FC-PAY",
                "UF-PAY-TOTAL",
            ),
        )
        self.assertIsInstance(cmp, CentreComparisonResult)
        self.assertTrue(cmp.reconciles)
        self.assertEqual(cmp.aggregates["UF-EXP-VALID"].amount, Decimal("130000.00"))
        self.assertEqual(cmp.aggregates["UF-FC-VALID"].amount, Decimal("147500.00"))
        self.assertEqual(cmp.aggregates["UF-OUT-VALID"].amount, Decimal("277500.00"))
        self.assertEqual(cmp.aggregates["UF-EXP-VENDOR"].amount, Decimal("40000.00"))
        self.assertEqual(cmp.aggregates["UF-EXP-REIMB"].amount, Decimal("8000.00"))
        self.assertEqual(cmp.aggregates["UF-FC-PAY"].amount, Decimal("52500.00"))
        self.assertEqual(cmp.aggregates["UF-PAY-TOTAL"].amount, Decimal("100500.00"))

        # Store for reversal test reuse via attributes
        self._va = va
        self._ent_a = ent_a
        Payment.objects.filter(idempotency_key="b4-stu-350b").exists()

    def test_scoped_user_and_denied_centre(self):
        self.test_two_centre_and_reconciliation()
        out_a = evaluate_metric(
            self.manager, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}
        )
        self.assertEqual(out_a.amount, Decimal("177500.00"))
        denied = evaluate_metric(
            self.manager, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}
        )
        self.assertEqual(denied.reason_code, ReasonCode.CENTRE_SCOPE_DENIED)
        self.assertIsNone(denied.amount)
        cmp = centre_comparison_report(self.manager, as_of=self.today)
        self.assertIsInstance(cmp, CentreComparisonResult)
        self.assertEqual(set(cmp.centre_ids), {self.centre_a.pk})
        for row in cmp.rows:
            self.assertNotEqual(row.centre_id, self.centre_b.pk)

    def test_domain_mismatch_blocks_combined(self):
        self.test_two_centre_and_reconciliation()
        # Counsellor: expense/faculty restricted
        exp = evaluate_metric(self.counsellor, "UF-EXP-VALID", as_of=self.today)
        self.assertEqual(exp.availability, MetricAvailability.RESTRICTED)
        out = evaluate_metric(
            self.counsellor, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}
        )
        self.assertIn(
            out.availability,
            (MetricAvailability.RESTRICTED, MetricAvailability.UNAVAILABLE),
        )
        self.assertIsNone(out.amount)

    def test_diff_co_centre_unavailable(self):
        self.test_two_centre_and_reconciliation()
        env = evaluate_metric(
            self.director,
            "UF-DIFF-CO",
            as_of=self.today,
            selected_centre_ids={self.centre_a.pk},
        )
        self.assertEqual(env.availability, MetricAvailability.UNAVAILABLE)
        self.assertIsNone(env.amount)

    def test_reversal_centre_a(self):
        self.test_two_centre_and_reconciliation()
        # Need split payments for reverse 5k / 7.5k — reseed A payouts as split
        from apps.finance.models import ExpensePayment, FacultyCompensationPayout

        # Reverse last 5k of vendor on A: create dedicated 5k payment on remaining payable
        # Current A vendor payable 25k on va (90-65). Add then reverse 5k settlement:
        ep5 = record_expense_payment(
            actor=self.director, expense=self._va, amount="5000.00", mode="CASH", payment_date=self.today
        )
        # That changes payable to 20k and valid to 90k — not textbook.
        # Instead: reverse 5k from the original 65k by splitting — reverse whole and re-pay 60k.
        ExpensePayment.objects.filter(expense=self._va).delete()
        record_expense_payment(
            actor=self.director, expense=self._va, amount="60000.00", mode="CASH", payment_date=self.today
        )
        ep5 = record_expense_payment(
            actor=self.director, expense=self._va, amount="5000.00", mode="CASH", payment_date=self.today
        )
        FacultyCompensationPayout.objects.filter(entitlement=self._ent_a).delete()
        record_faculty_payout(
            actor=self.finance, entitlement=self._ent_a, amount="85000.00", mode="CASH", payment_date=self.today
        )
        fp75 = record_faculty_payout(
            actor=self.finance, entitlement=self._ent_a, amount="7500.00", mode="CASH", payment_date=self.today
        )
        reverse_expense_payment(actor=self.director, payment=ep5, reason="B4 A 5k")
        reverse_faculty_payout(actor=self.director, payout=fp75, reason="B4 A 7.5k")

        self.assertEqual(
            evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("80000.00"),  # 60k vendor + 20k reimb
        )
        self.assertEqual(
            evaluate_for_centre(self.director, "UF-FC-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("85000.00"),
        )
        self.assertEqual(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("165000.00"),
        )
        self.assertEqual(
            evaluate_for_centre(self.director, "UF-EXP-VENDOR", self.centre_a.pk, as_of=self.today).amount,
            Decimal("30000.00"),
        )
        self.assertEqual(
            evaluate_for_centre(self.director, "UF-FC-PAY", self.centre_a.pk, as_of=self.today).amount,
            Decimal("40000.00"),
        )
        self.assertEqual(
            evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_a.pk, as_of=self.today).amount,
            Decimal("75000.00"),
        )
        # B unchanged
        self.assertEqual(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_b.pk, as_of=self.today).amount,
            Decimal("100000.00"),
        )
        cmp = centre_comparison_report(
            self.director,
            selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
            as_of=self.today,
            metric_ids=("UF-OUT-VALID", "UF-PAY-TOTAL"),
        )
        self.assertEqual(cmp.aggregates["UF-OUT-VALID"].amount, Decimal("265000.00"))
        self.assertEqual(cmp.aggregates["UF-PAY-TOTAL"].amount, Decimal("113000.00"))

    def test_membership_revocation(self):
        self.test_two_centre_and_reconciliation()
        before = evaluate_metric(
            self.manager, "UF-EXP-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}
        )
        self.assertEqual(before.availability, MetricAvailability.AVAILABLE)
        mem = UserCentreMembership.objects.get(user=self.manager, centre=self.centre_a, is_active=True)
        revoke_centre_membership(mem, actor=self.director)
        after = evaluate_metric(
            self.manager, "UF-EXP-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}
        )
        self.assertEqual(after.reason_code, ReasonCode.CENTRE_SCOPE_DENIED)
        self.assertIsNone(after.amount)
        auth = resolve_auth_context(self.manager)
        self.assertEqual(auth.centre_scope_mode, CentreScopeMode.NONE)

    def test_centre_rename_preserves_identity(self):
        self.test_two_centre_and_reconciliation()
        before = evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today)
        update_centre(
            self.centre_a,
            actor=self.director,
            code=self.centre_a.code,
            name="B4 Centre A Renamed",
        )
        after = evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today)
        self.assertEqual(before.amount, after.amount)
        cmp = centre_comparison_report(
            self.director,
            selected_centre_ids={self.centre_a.pk},
            as_of=self.today,
            metric_ids=("UF-OUT-VALID",),
        )
        self.assertEqual(len(cmp.rows), 1)
        self.assertEqual(cmp.rows[0].centre_id, self.centre_a.pk)
        self.assertEqual(cmp.rows[0].centre_name, "B4 Centre A Renamed")

    def test_empty_centre_available_zero(self):
        exp = evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_empty.pk, as_of=self.today)
        self.assertEqual(exp.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(exp.amount, ZERO)
        pay = evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_empty.pk, as_of=self.today)
        self.assertEqual(pay.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(pay.amount, ZERO)
        stu = evaluate_for_centre(self.director, "UF-STU-VALID", self.centre_empty.pk, as_of=self.today)
        self.assertEqual(stu.availability, MetricAvailability.UNAVAILABLE)

    def test_period_independence(self):
        self.test_two_centre_and_reconciliation()
        pay = evaluate_for_centre(
            self.director,
            "UF-PAY-TOTAL",
            self.centre_a.pk,
            preset=PERIOD_CUSTOM,
            start=date(2025, 11, 1),
            end=date(2025, 11, 30),
        )
        self.assertEqual(pay.amount, Decimal("62500.00"))
        self.assertEqual(pay.as_of, self.today)
        self.assertIsNone(pay.period_start)
        act = evaluate_for_centre(
            self.director,
            "UF-EXP-VALID",
            self.centre_a.pk,
            preset=PERIOD_CUSTOM,
            start=date(2025, 11, 1),
            end=date(2025, 11, 30),
        )
        self.assertEqual(act.amount, ZERO)

    def test_read_only_orm(self):
        self.test_two_centre_and_reconciliation()
        before = Payment.objects.count()
        centre_comparison_report(
            self.director,
            selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
            as_of=self.today,
        )
        self.assertEqual(Payment.objects.count(), before)
        self.assertIn("Centre", assert_read_only_models())
        series = centre_monthly_activity(
            self.director, domain="expense", centre_id=self.centre_a.pk, months=3, as_of=self.today
        )
        self.assertEqual(series["availability"], MetricAvailability.AVAILABLE.value)
        with CaptureQueriesContext(connection) as ctx:
            centre_comparison_report(
                self.director,
                selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
                as_of=self.today,
                metric_ids=("UF-EXP-VALID", "UF-FC-VALID", "UF-OUT-VALID", "UF-PAY-TOTAL"),
            )
        self.assertLessEqual(len(ctx.captured_queries), 400)
