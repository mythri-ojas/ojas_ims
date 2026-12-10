"""P020-B3 unified current receivables and payables integration tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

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
from apps.finance.models import (
    Expense,
    ExpenseAttachment,
    FeeInstallment,
    FeeSchedule,
    Payment,
)
from apps.finance.recurring_expenses import create_recurring_expense
from apps.finance.services import (
    approve_fee_change_request,
    create_fee_change_request,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_balances import BALANCE_METRIC_IDS, student_receivables_snapshot
from apps.finance.unified_financial_reporting import (
    PERIOD_CUSTOM,
    CentreScopeMode,
    ImplementationStatus,
    METRIC_REGISTRY,
    MetricAvailability,
    ReasonCode,
    ZERO,
    assert_read_only_models,
    evaluate_metric,
    list_balance_metric_ids,
    resolve_auth_context,
)
from common.choices import FeeScheduleStatus, PaymentMode


def _m(v) -> Decimal:
    return Decimal(v)


class UnifiedFinanceB3Base(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="ufb3_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb3_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb3_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb3_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb3_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="U3A", name="B3 Centre A")
        self.centre_b = create_centre(actor=self.director, code="U3B", name="B3 Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B3 Cat", code="B3C")
        self.course = make_course(name="B3 Course", course_code="B3X")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B3 Student",
            mobile="9876544401",
        )
        self.faculty = Faculty.objects.create(
            name="B3 Faculty", mobile="9000888444", is_active=True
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
        return SimpleUploadedFile("b3.pdf", b"%PDF-1.4 b3", content_type="application/pdf")

    def _expense(
        self,
        amount,
        *,
        centre=None,
        title="B3 Exp",
        actor=None,
        funding=Expense.FundingClassification.ORG_OBLIGATION,
        approve=True,
    ):
        centre = centre or self.centre_a
        actor = actor or (self.manager if centre.pk == self.centre_a.pk else self.admin)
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
        if funding == Expense.FundingClassification.ORG_ALREADY_PAID:
            add_expense_attachment(
                actor=actor,
                expense=exp,
                upload=SimpleUploadedFile(
                    "b3-proof.pdf", b"%PDF-1.4 proof", content_type="application/pdf"
                ),
                document_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF,
            )
        submit_expense(actor=actor, expense=exp)
        if not approve:
            return exp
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

    def _seed_baseline(self):
        """Mandatory baseline: RECV 150k; vendor 25k; reimb 5k; FC 32.5k; PAY-TOTAL 62.5k."""
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b3-stu-350k",
            payment_date=self.today,
        )
        vendor = self._expense("90000.00", title="B3 vendor")
        ep_v = record_expense_payment(
            actor=self.finance,
            expense=vendor,
            amount="65000.00",
            mode="CASH",
            payment_date=self.today,
        )
        reimb = self._expense(
            "25000.00",
            title="B3 reimb",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
        )
        ep_r = record_expense_payment(
            actor=self.finance,
            expense=reimb,
            amount="20000.00",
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
        return {
            "vendor": vendor,
            "ep_v": ep_v,
            "reimb": reimb,
            "ep_r": ep_r,
            "ent": ent,
            "fp": fp,
        }


class BalanceCatalogueTests(UnifiedFinanceB3Base):
    def test_balance_metric_ids_registered(self):
        ids = set(list_balance_metric_ids())
        expected = {
            "UF-STU-RECV",
            "UF-STU-PEND-ADM",
            "UF-STU-OD",
            "UF-STU-DUE-TODAY",
            "UF-STU-UPCOMING",
            "UF-STU-UNSCHED",
            "UF-STU-REVIEW",
            "UF-EXP-VENDOR",
            "UF-EXP-REIMB",
            "UF-EXP-PEND",
            "UF-EXP-RETRO",
            "UF-FC-PAY",
            "UF-FC-PEND",
            "UF-FC-UNPAID",
            "UF-FC-PARTIAL",
            "UF-PAY-TOTAL",
        }
        self.assertEqual(ids, expected)
        self.assertEqual(ids, set(BALANCE_METRIC_IDS))
        self.assertNotIn("UF-DIFF-RP", ids)
        self.assertEqual(
            METRIC_REGISTRY["UF-DIFF-RP"].implementation, ImplementationStatus.DEFERRED
        )

    def test_mandatory_baseline_balances(self):
        self._seed_baseline()
        recv = evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today)
        vendor = evaluate_metric(self.director, "UF-EXP-VENDOR", as_of=self.today)
        reimb = evaluate_metric(self.director, "UF-EXP-REIMB", as_of=self.today)
        fc = evaluate_metric(self.director, "UF-FC-PAY", as_of=self.today)
        total = evaluate_metric(self.director, "UF-PAY-TOTAL", as_of=self.today)
        self.assertEqual(recv.amount, _m("150000.00"))
        self.assertEqual(vendor.amount, _m("25000.00"))
        self.assertEqual(reimb.amount, _m("5000.00"))
        self.assertEqual(fc.amount, _m("32500.00"))
        self.assertEqual(total.amount, _m("62500.00"))
        self.assertIsInstance(total.amount, Decimal)
        self.assertEqual(recv.as_of, self.today)
        self.assertTrue(recv.extra.get("current_balance"))
        self.assertIsNone(recv.period_start)
        self.assertIsNone(recv.period_end)

    def test_pending_fee_admission_count(self):
        self._seed_baseline()
        pend = evaluate_metric(self.director, "UF-STU-PEND-ADM", as_of=self.today)
        self.assertEqual(pend.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(pend.count, 1)
        self.assertIsNone(pend.amount)
        self.assertEqual(pend.unit, "count")


class ReceivablesDistributionTests(UnifiedFinanceB3Base):
    def test_schedule_partition_reconciles(self):
        """₹1,50,000 = OD 45k + today 15k + upcoming 55k + unsch 25k + review 10k."""
        as_of = self.today
        # Scheduled admission: 115k outstanding partitioned across OD/today/upcoming
        adm_sched = make_admission(
            course=self.course,
            agreed_fee="115000.00",
            user=self.manager,
            student_name="B3 Sched",
            mobile="9876544411",
        )
        sched = FeeSchedule.objects.create(
            admission=adm_sched,
            version=1,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("115000.00"),
            valid_paid_baseline_snapshot=ZERO,
            outstanding_baseline_snapshot=_m("115000.00"),
            total_scheduled_amount=_m("115000.00"),
            review_required=False,
            created_by=self.admin,
            updated_by=self.admin,
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        FeeInstallment.objects.create(
            schedule=sched,
            sequence=1,
            amount=_m("45000.00"),
            due_date=as_of - timedelta(days=10),
            created_by=self.admin,
        )
        FeeInstallment.objects.create(
            schedule=sched,
            sequence=2,
            amount=_m("15000.00"),
            due_date=as_of,
            created_by=self.admin,
        )
        FeeInstallment.objects.create(
            schedule=sched,
            sequence=3,
            amount=_m("55000.00"),
            due_date=as_of + timedelta(days=20),
            created_by=self.admin,
        )

        adm_un = make_admission(
            course=self.course,
            agreed_fee="25000.00",
            user=self.manager,
            student_name="B3 Unsched",
            mobile="9876544412",
        )
        adm_rev = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="B3 Review",
            mobile="9876544413",
        )
        FeeSchedule.objects.create(
            admission=adm_rev,
            version=1,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("10000.00"),
            valid_paid_baseline_snapshot=ZERO,
            outstanding_baseline_snapshot=_m("10000.00"),
            total_scheduled_amount=_m("10000.00"),
            review_required=True,
            created_by=self.admin,
            updated_by=self.admin,
            activated_at=timezone.now(),
            activated_by=self.admin,
        )

        with mock.patch("apps.finance.fee_installments.business_today", return_value=as_of):
            with mock.patch("apps.finance.fee_followups.business_today", return_value=as_of):
                snap = student_receivables_snapshot(as_of=as_of)
                od = evaluate_metric(self.director, "UF-STU-OD", as_of=as_of)
                due = evaluate_metric(self.director, "UF-STU-DUE-TODAY", as_of=as_of)
                up = evaluate_metric(self.director, "UF-STU-UPCOMING", as_of=as_of)
                un = evaluate_metric(self.director, "UF-STU-UNSCHED", as_of=as_of)
                rev = evaluate_metric(self.director, "UF-STU-REVIEW", as_of=as_of)
                recv = evaluate_metric(self.director, "UF-STU-RECV", as_of=as_of)

        # Include baseline admission (500k unpaid) if present — wipe it for clean partition.
        # Our setUp creates unpaid 500k admission; settle or ignore by paying fully.
        # Pay the setUp admission to remove it from pending.
        # (Done below after asserts on relative partition for the three admissions.)
        # Force: pay setUp admission fully so only synthetic population remains.
        self.assertGreaterEqual(snap["total_receivables"], _m("150000.00"))

        # Isolate: pay setUp admission then re-evaluate
        record_payment(
            admission=self.admission,
            amount="500000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b3-clear-setup",
            payment_date=as_of,
        )
        with mock.patch("apps.finance.fee_installments.business_today", return_value=as_of):
            with mock.patch("apps.finance.fee_followups.business_today", return_value=as_of):
                od = evaluate_metric(self.director, "UF-STU-OD", as_of=as_of)
                due = evaluate_metric(self.director, "UF-STU-DUE-TODAY", as_of=as_of)
                up = evaluate_metric(self.director, "UF-STU-UPCOMING", as_of=as_of)
                un = evaluate_metric(self.director, "UF-STU-UNSCHED", as_of=as_of)
                rev = evaluate_metric(self.director, "UF-STU-REVIEW", as_of=as_of)
                recv = evaluate_metric(self.director, "UF-STU-RECV", as_of=as_of)
                snap = student_receivables_snapshot(as_of=as_of)

        self.assertEqual(od.amount, _m("45000.00"))
        self.assertEqual(due.amount, _m("15000.00"))
        self.assertEqual(up.amount, _m("55000.00"))
        self.assertEqual(un.amount, _m("25000.00"))
        self.assertEqual(rev.amount, _m("10000.00"))
        self.assertEqual(recv.amount, _m("150000.00"))
        self.assertTrue(snap["reconciles"])
        self.assertEqual(
            od.amount + due.amount + up.amount + un.amount + rev.amount,
            recv.amount,
        )


class ReversalAndApprovalTests(UnifiedFinanceB3Base):
    def test_reversal_increases_outstanding(self):
        """Baseline then reverse ₹10k student / ₹5k vendor / ₹7.5k faculty."""
        # Student: 340k + 10k posted (=350k) so reverse of 10k → RECV 160k
        record_payment(
            admission=self.admission,
            amount="340000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b3-stu-340k",
            payment_date=self.today,
        )
        p10 = record_payment(
            admission=self.admission,
            amount="10000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b3-stu-10k",
            payment_date=self.today,
        )
        vendor = self._expense("90000.00", title="B3 vendor rev")
        record_expense_payment(
            actor=self.finance,
            expense=vendor,
            amount="60000.00",
            mode="CASH",
            payment_date=self.today,
        )
        ep5 = record_expense_payment(
            actor=self.finance,
            expense=vendor,
            amount="5000.00",
            mode="CASH",
            payment_date=self.today,
        )
        reimb = self._expense(
            "25000.00",
            title="B3 reimb rev",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
        )
        record_expense_payment(
            actor=self.finance,
            expense=reimb,
            amount="20000.00",
            mode="CASH",
            payment_date=self.today,
        )
        ent = self._entitlement(offset=0)
        record_faculty_payout(
            actor=self.finance,
            entitlement=ent,
            amount="85000.00",
            mode="CASH",
            payment_date=self.today,
        )
        fp75 = record_faculty_payout(
            actor=self.finance,
            entitlement=ent,
            amount="7500.00",
            mode="CASH",
            payment_date=self.today,
        )

        reverse_payment(payment=p10, user=self.director, reason="B3 stu reverse 10k")
        reverse_expense_payment(actor=self.director, payment=ep5, reason="B3 vendor 5k")
        reverse_faculty_payout(actor=self.director, payout=fp75, reason="B3 fc 7.5k")

        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today).amount,
            _m("160000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-VENDOR", as_of=self.today).amount,
            _m("30000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-REIMB", as_of=self.today).amount,
            _m("5000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-PAY", as_of=self.today).amount,
            _m("40000.00"),
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-PAY-TOTAL", as_of=self.today).amount,
            _m("75000.00"),
        )

    def test_pending_and_retro_excluded_from_payables(self):
        self._seed_baseline()
        before_v = evaluate_metric(self.director, "UF-EXP-VENDOR", as_of=self.today).amount
        before_r = evaluate_metric(self.director, "UF-EXP-REIMB", as_of=self.today).amount
        before_f = evaluate_metric(self.director, "UF-FC-PAY", as_of=self.today).amount
        before_t = evaluate_metric(self.director, "UF-PAY-TOTAL", as_of=self.today).amount

        self._expense("12000.00", title="pend exp", approve=False)
        # Pending faculty entitlement
        start = self.today + timedelta(days=5)
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=self.agreement,
            period_start=start,
            period_end=start,
        )
        submit_entitlement(actor=self.manager, entitlement=draft)
        # Force calculated amount path — draft/submit should have amount from agreement
        draft.refresh_from_db()
        # Retro pending 4k
        self._expense(
            "4000.00",
            title="retro",
            funding=Expense.FundingClassification.ORG_ALREADY_PAID,
        )
        from apps.finance.models import RecurringExpense

        create_recurring_expense(
            actor=self.director,
            centre=self.centre_a,
            category=self.cat,
            title="B3 recurring",
            description="Estimate exclusion",
            vendor_name="Landlord",
            vendor_contact="",
            amount_type=RecurringExpense.AmountType.FIXED,
            expected_amount=Decimal("34300.00"),
            frequency=RecurringExpense.Frequency.MONTHLY,
            schedule_anchor_date=self.today.replace(day=1),
            start_date=self.today - timedelta(days=40),
            end_date=None,
        )

        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-VENDOR", as_of=self.today).amount, before_v
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-REIMB", as_of=self.today).amount, before_r
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-PAY", as_of=self.today).amount, before_f
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-PAY-TOTAL", as_of=self.today).amount, before_t
        )
        pend = evaluate_metric(self.director, "UF-EXP-PEND", as_of=self.today)
        self.assertEqual(pend.amount, _m("12000.00"))
        self.assertEqual(pend.count, 1)
        fc_pend = evaluate_metric(self.director, "UF-FC-PEND", as_of=self.today)
        self.assertEqual(fc_pend.availability, MetricAvailability.AVAILABLE)
        self.assertGreater(fc_pend.amount, ZERO)
        retro = evaluate_metric(self.director, "UF-EXP-RETRO", as_of=self.today)
        self.assertEqual(retro.amount, _m("4000.00"))


class FeeChangeAndSettlementTests(UnifiedFinanceB3Base):
    def test_fee_change_updates_receivables(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="20000.00",
            user=self.manager,
            student_name="FeeChange Stu",
            mobile="9876544420",
        )
        record_payment(
            admission=adm,
            amount="12000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b3-fc-12k",
            payment_date=self.today,
        )
        # Clear setUp admission noise
        record_payment(
            admission=self.admission,
            amount="500000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b3-fc-clear",
            payment_date=self.today,
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today).amount,
            _m("8000.00"),
        )
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee="22000.00",
            reason="Increase after counselling",
            user=self.counsellor,
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today).amount,
            _m("8000.00"),
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today).amount,
            _m("10000.00"),
        )
        req2 = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee="18000.00",
            reason="Decrease approved adjustment",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req2, reviewer=self.director)
        self.assertEqual(
            evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today).amount,
            _m("6000.00"),
        )

    def test_full_settlement_genuine_zero(self):
        seeded = self._seed_baseline()
        # Settle remaining student 150k
        record_payment(
            admission=self.admission,
            amount="150000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b3-settle-stu",
            payment_date=self.today,
        )
        record_expense_payment(
            actor=self.finance,
            expense=seeded["vendor"],
            amount="25000.00",
            mode="CASH",
            payment_date=self.today,
        )
        record_expense_payment(
            actor=self.finance,
            expense=seeded["reimb"],
            amount="5000.00",
            mode="CASH",
            payment_date=self.today,
        )
        record_faculty_payout(
            actor=self.finance,
            entitlement=seeded["ent"],
            amount="32500.00",
            mode="CASH",
            payment_date=self.today,
        )
        recv = evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today)
        vendor = evaluate_metric(self.director, "UF-EXP-VENDOR", as_of=self.today)
        reimb = evaluate_metric(self.director, "UF-EXP-REIMB", as_of=self.today)
        fc = evaluate_metric(self.director, "UF-FC-PAY", as_of=self.today)
        total = evaluate_metric(self.director, "UF-PAY-TOTAL", as_of=self.today)
        self.assertEqual(recv.amount, ZERO)
        self.assertEqual(recv.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(vendor.amount, ZERO)
        self.assertEqual(reimb.amount, ZERO)
        self.assertEqual(fc.amount, ZERO)
        self.assertEqual(total.amount, ZERO)
        pend = evaluate_metric(self.director, "UF-STU-PEND-ADM", as_of=self.today)
        self.assertEqual(pend.count, 0)


class ScopeAndSecurityTests(UnifiedFinanceB3Base):
    def test_period_independence(self):
        self._seed_baseline()
        nov_kwargs = dict(
            preset=PERIOD_CUSTOM, start=date(2025, 11, 1), end=date(2025, 11, 30)
        )
        # Activity for November may be empty; current balances still December as_of
        recv = evaluate_metric(self.director, "UF-STU-RECV", **nov_kwargs)
        vendor = evaluate_metric(self.director, "UF-EXP-VENDOR", **nov_kwargs)
        self.assertEqual(recv.amount, _m("150000.00"))
        self.assertEqual(vendor.amount, _m("25000.00"))
        self.assertEqual(recv.as_of, self.today)
        self.assertIsNone(recv.period_start)
        # Activity metric still period-bound
        stu_valid = evaluate_metric(self.director, "UF-STU-VALID", **nov_kwargs)
        self.assertEqual(stu_valid.amount, ZERO)
        self.assertEqual(stu_valid.period_start, date(2025, 11, 1))

    def test_scope_incompatibility_and_legacy_student(self):
        self._seed_baseline()
        recv = evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today)
        self.assertEqual(
            recv.centre_scope_mode, CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value
        )
        vendor_a = evaluate_metric(
            self.manager,
            "UF-EXP-VENDOR",
            as_of=self.today,
            selected_centre_ids={self.centre_a.pk},
        )
        self.assertEqual(vendor_a.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(vendor_a.amount, _m("25000.00"))
        # UF-DIFF-RP remains deferred
        rp = evaluate_metric(self.director, "UF-DIFF-RP", as_of=self.today)
        self.assertEqual(rp.availability, MetricAvailability.DEFERRED)
        self.assertIsNone(rp.amount)
        # Manager PAY-TOTAL available (expense+faculty compatible)
        pay = evaluate_metric(self.manager, "UF-PAY-TOTAL", as_of=self.today)
        self.assertEqual(pay.availability, MetricAvailability.AVAILABLE)
        self.assertEqual(pay.amount, _m("62500.00"))

    def test_restricted_faculty_blocks_pay_total(self):
        self._seed_baseline()
        # Counsellor: student ok, expense/faculty restricted
        vendor = evaluate_metric(self.counsellor, "UF-EXP-VENDOR", as_of=self.today)
        self.assertEqual(vendor.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(vendor.amount)
        fc = evaluate_metric(self.counsellor, "UF-FC-PAY", as_of=self.today)
        self.assertEqual(fc.availability, MetricAvailability.RESTRICTED)
        pay = evaluate_metric(self.counsellor, "UF-PAY-TOTAL", as_of=self.today)
        self.assertEqual(pay.availability, MetricAvailability.RESTRICTED)
        self.assertIsNone(pay.amount)
        # Expense-only path: finance user has expense+faculty typically
        # Anonymous
        anon = evaluate_metric(None, "UF-STU-RECV", as_of=self.today)
        self.assertEqual(anon.availability, MetricAvailability.RESTRICTED)

    def test_read_only_and_ex20(self):
        self._seed_baseline()
        before_p = Payment.objects.count()
        before_e = Expense.objects.count()
        evaluate_metric(self.director, "UF-PAY-TOTAL", as_of=self.today)
        evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today)
        self.assertEqual(Payment.objects.count(), before_p)
        self.assertEqual(Expense.objects.count(), before_e)
        self.assertIn("FeeChangeRequest", assert_read_only_models())
        # EX20: faculty payables not in expense vendor
        vendor = evaluate_metric(self.director, "UF-EXP-VENDOR", as_of=self.today).amount
        fc = evaluate_metric(self.director, "UF-FC-PAY", as_of=self.today).amount
        self.assertNotEqual(vendor, fc)
        self.assertEqual(
            evaluate_metric(self.director, "UF-EXP-VENDOR", as_of=self.today).domain.value,
            "EXPENSE",
        )
        self.assertEqual(
            evaluate_metric(self.director, "UF-FC-PAY", as_of=self.today).domain.value,
            "FACULTY",
        )

    def test_orm_bounded(self):
        self._seed_baseline()
        with CaptureQueriesContext(connection) as ctx:
            for mid in sorted(BALANCE_METRIC_IDS):
                evaluate_metric(self.director, mid, as_of=self.today)
        self.assertLessEqual(len(ctx.captured_queries), 200)

    def test_unauthorized_centre_selection(self):
        self._seed_baseline()
        env = evaluate_metric(
            self.manager,
            "UF-EXP-VENDOR",
            as_of=self.today,
            selected_centre_ids={self.centre_b.pk},
        )
        self.assertEqual(env.reason_code, ReasonCode.CENTRE_SCOPE_DENIED)
        self.assertIsNone(env.amount)
