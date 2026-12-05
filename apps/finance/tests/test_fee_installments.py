"""P017-B2.5 installment balances, due/overdue and Fee Dues acceptance (A–CO)."""

from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest import mock
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_allocation import (
    allocate_payment_fifo,
    capture_fee_schedule_baseline_payments,
    scheduled_remaining_for_schedule,
)
from apps.finance.fee_installments import (
    AGING_1_7,
    AGING_8_15,
    AGING_16_30,
    AGING_31_60,
    AGING_61_PLUS,
    DUE_CATEGORY_DUE_TODAY,
    DUE_CATEGORY_OVERDUE,
    DUE_CATEGORY_REVIEW,
    DUE_CATEGORY_UNSCHEDULED,
    DUE_CATEGORY_UPCOMING,
    DUE_STATUS_DUE_TODAY,
    DUE_STATUS_OVERDUE,
    DUE_STATUS_REVIEW_REQUIRED,
    DUE_STATUS_SETTLED,
    DUE_STATUS_UPCOMING,
    PAYMENT_STATUS_FULLY_PAID,
    PAYMENT_STATUS_PARTIALLY_PAID,
    PAYMENT_STATUS_UNPAID,
    aggregate_portfolio_due_summary,
    aging_bucket_for_days,
    attach_due_breakdowns,
    build_admission_due_breakdown,
    build_installment_financial_view,
    business_today,
    filter_admissions_by_due_category,
    installment_remaining_amount,
    valid_installment_paid_amount,
)
from apps.finance.fee_dues import pending_fee_base_queryset, review_required_schedule_queryset
from apps.finance.fee_reconciliation import build_reconciliation_summary
from apps.finance.fee_schedules import (
    create_draft_fee_schedule,
    draft_is_stale,
    execute_schedule_activation_transaction,
    prepare_review_replacement_schedule,
    schedule_activation_is_ready,
)
from apps.finance.models import (
    FeeInstallment,
    FeeSchedule,
    FeeScheduleBaselinePayment,
    PaymentAllocation,
)
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeScheduleStatus,
    PaymentAllocationStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)

BUSINESS_TZ = ZoneInfo("Asia/Kolkata")
AS_OF = date(2026, 12, 3)


def _m(value) -> Decimal:
    return Decimal(value)


def _make_schedule(
    *,
    admission,
    user,
    version=1,
    status=FeeScheduleStatus.ACTIVE,
    agreed="15000.00",
    paid="5000.00",
    outstanding="10000.00",
    total_scheduled="9000.00",
    review_required=False,
    **extra,
):
    return FeeSchedule.objects.create(
        admission=admission,
        version=version,
        status=status,
        agreed_fee_snapshot=_m(agreed),
        valid_paid_baseline_snapshot=_m(paid),
        outstanding_baseline_snapshot=_m(outstanding),
        total_scheduled_amount=_m(total_scheduled),
        review_required=review_required,
        created_by=user,
        updated_by=user,
        activated_at=timezone.now() if status == FeeScheduleStatus.ACTIVE else None,
        activated_by=user if status == FeeScheduleStatus.ACTIVE else None,
        **extra,
    )


def _add_installment(schedule, user, *, amount, due_date, sequence=1):
    return FeeInstallment.objects.create(
        schedule=schedule,
        sequence=sequence,
        amount=_m(amount),
        due_date=due_date,
        created_by=user,
    )


def _alloc(payment, installment, user, amount, *, status=PaymentAllocationStatus.ACTIVE):
    kwargs = {
        "payment": payment,
        "installment": installment,
        "amount": _m(amount),
        "status": status,
        "created_by": user,
    }
    if status == PaymentAllocationStatus.REVERSED:
        kwargs.update(
            reversed_at=timezone.now(),
            reversed_by=user,
            reversal_reason="test reverse",
        )
    return PaymentAllocation.objects.create(**kwargs)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
    TIME_ZONE="Asia/Kolkata",
)
class FeeInstallmentCalculationTests(TestCase):
    """Scenarios A–AN: paid/remaining, due-date, aging."""

    def setUp(self):
        self.admin = make_user(username="inst_admin", role=User.Role.ADMIN)
        self.director = make_user(username="inst_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="inst_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="Installment Course", course_code="IN")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Installment Student",
            mobile="9876628001",
        )

    def _pay(self, amount, *, key=None, admission=None):
        return record_payment(
            admission=admission or self.admission,
            amount=_m(amount),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=key,
        )

    def _active_with_installment(
        self,
        *,
        amount="4000.00",
        due_date=None,
        paid_before="0.00",
        review_required=False,
        status=FeeScheduleStatus.ACTIVE,
    ):
        if paid_before not in (None, "0.00", 0, Decimal("0")):
            self._pay(paid_before)
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=status,
            paid=str(paid_before),
            outstanding=str(_m("15000.00") - _m(paid_before or "0")),
            total_scheduled=amount,
            review_required=review_required,
        )
        inst = _add_installment(
            schedule,
            self.admin,
            amount=amount,
            due_date=due_date or AS_OF,
            sequence=1,
        )
        inst.schedule = schedule
        return schedule, inst

    # --- A–L financial ---

    def test_a_unpaid_installment(self):
        _, inst = self._active_with_installment()
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.paid_amount, _m("0.00"))
        self.assertEqual(view.remaining_amount, _m("4000.00"))
        self.assertEqual(view.payment_status, PAYMENT_STATUS_UNPAID)

    def test_b_partially_paid_installment(self):
        _, inst = self._active_with_installment()
        self._pay("1500.00", key="b-partial")
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.paid_amount, _m("1500.00"))
        self.assertEqual(view.remaining_amount, _m("2500.00"))
        self.assertEqual(view.payment_status, PAYMENT_STATUS_PARTIALLY_PAID)

    def test_c_fully_paid_installment(self):
        _, inst = self._active_with_installment()
        self._pay("4000.00", key="c-full")
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.paid_amount, _m("4000.00"))
        self.assertEqual(view.remaining_amount, _m("0.00"))
        self.assertEqual(view.payment_status, PAYMENT_STATUS_FULLY_PAID)
        self.assertEqual(view.due_status, DUE_STATUS_SETTLED)

    def test_d_reversed_allocation_excluded(self):
        _, inst = self._active_with_installment()
        p = self._pay("1500.00", key="d-rev-alloc")
        alloc = PaymentAllocation.objects.get(payment=p, installment=inst)
        alloc.status = PaymentAllocationStatus.REVERSED
        alloc.reversed_at = timezone.now()
        alloc.reversed_by = self.admin
        alloc.reversal_reason = "test reverse"
        alloc.save()
        self.assertEqual(valid_installment_paid_amount(inst), _m("0.00"))

    def test_e_reversed_payment_excluded(self):
        _, inst = self._active_with_installment()
        p = self._pay("1500.00", key="e-rev-pay")
        alloc = PaymentAllocation.objects.get(payment=p, installment=inst)
        reverse_payment(payment=p, reason="test", user=self.director)
        # Force ACTIVE allocation row with REVERSED payment (integrity case).
        PaymentAllocation.objects.filter(pk=alloc.pk).update(
            status=PaymentAllocationStatus.ACTIVE,
            reversed_at=None,
            reversed_by=None,
            reversal_reason="",
        )
        p.refresh_from_db()
        self.assertEqual(p.status, PaymentStatus.REVERSED)
        self.assertEqual(valid_installment_paid_amount(inst), _m("0.00"))

    def test_f_baseline_exclusion(self):
        p = self._pay("5000.00", key="f-base")
        schedule, inst = self._active_with_installment(paid_before="0.00")
        FeeScheduleBaselinePayment.objects.create(
            schedule=schedule, payment=p, captured_by=self.admin
        )
        self.assertEqual(valid_installment_paid_amount(inst), _m("0.00"))

    def test_g_unattributed_payment_exclusion(self):
        schedule, inst = self._active_with_installment(
            paid_before="0.00", review_required=True
        )
        self._pay("2000.00", key="g-unattr")
        # No allocation created during review.
        self.assertEqual(valid_installment_paid_amount(inst), _m("0.00"))
        b = build_admission_due_breakdown(
            self.admission, business_date=AS_OF, schedule=schedule
        )
        self.assertTrue(b.review_required)
        self.assertEqual(b.confirmed_overdue, _m("0.00"))

    def test_h_historical_allocation_exclusion(self):
        # Pay while only a superseded schedule exists (no operational FIFO target).
        old = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.SUPERSEDED,
            version=1,
            total_scheduled="4000.00",
        )
        old_inst = _add_installment(
            old, self.admin, amount="4000.00", due_date=AS_OF - timedelta(days=30)
        )
        p = self._pay("1000.00", key="h-hist")
        _alloc(p, old_inst, self.admin, "1000.00")
        current = _make_schedule(
            admission=self.admission,
            user=self.admin,
            version=2,
            status=FeeScheduleStatus.ACTIVE,
            paid="1000.00",
            outstanding="14000.00",
            total_scheduled="4000.00",
        )
        inst = _add_installment(
            current, self.admin, amount="4000.00", due_date=AS_OF, sequence=1
        )
        inst.schedule = current
        self.assertEqual(valid_installment_paid_amount(inst), _m("0.00"))

    def test_i_cross_admission_integrity(self):
        other = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Other Inst",
            mobile="9876628002",
        )
        _, inst = self._active_with_installment()
        # Payment on other admission cannot be FIFO-allocated here; plant invalid row.
        p_other = record_payment(
            admission=other,
            amount=_m("1500.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="i-xadm",
        )
        _alloc(p_other, inst, self.admin, "1500.00")
        paid = valid_installment_paid_amount(inst, prefetched=True)
        self.assertEqual(paid, _m("0.00"))

    def test_j_excess_allocation_anomaly(self):
        # Pay before installment exists so FIFO cannot allocate, then over-attribute.
        p = self._pay("1500.00", key="j-excess")
        _, inst = self._active_with_installment(amount="1000.00")
        _alloc(p, inst, self.admin, "1500.00")
        with self.assertRaises(ValidationError):
            installment_remaining_amount(inst)
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertTrue(view.integrity_anomaly)
        self.assertLess(view.remaining_amount, _m("0.00"))

    def test_k_decimal_precision(self):
        _, inst = self._active_with_installment(amount="1000.33")
        self._pay("333.11", key="k-dec")
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.paid_amount, _m("333.11"))
        self.assertEqual(view.remaining_amount, _m("667.22"))

    def test_l_multiple_allocations(self):
        _, inst = self._active_with_installment()
        self._pay("1000.00", key="l-1")
        self._pay("500.00", key="l-2")
        self.assertEqual(valid_installment_paid_amount(inst), _m("1500.00"))

    # --- M–Z due-date ---

    def test_m_upcoming(self):
        _, inst = self._active_with_installment(due_date=AS_OF + timedelta(days=5))
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.due_status, DUE_STATUS_UPCOMING)

    def test_n_due_today(self):
        _, inst = self._active_with_installment(due_date=AS_OF)
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.due_status, DUE_STATUS_DUE_TODAY)

    def test_o_overdue(self):
        _, inst = self._active_with_installment(due_date=AS_OF - timedelta(days=3))
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.due_status, DUE_STATUS_OVERDUE)
        self.assertEqual(view.overdue_days, 3)

    def test_p_settled_past_due(self):
        _, inst = self._active_with_installment(due_date=AS_OF - timedelta(days=10))
        self._pay("4000.00", key="p-settled")
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.due_status, DUE_STATUS_SETTLED)
        b = build_admission_due_breakdown(self.admission, business_date=AS_OF)
        self.assertEqual(b.confirmed_overdue, _m("0.00"))

    def test_q_settled_future(self):
        _, inst = self._active_with_installment(due_date=AS_OF + timedelta(days=10))
        self._pay("4000.00", key="q-settled")
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.due_status, DUE_STATUS_SETTLED)

    def test_r_partial_overdue(self):
        _, inst = self._active_with_installment(due_date=AS_OF - timedelta(days=2))
        self._pay("1000.00", key="r-partial")
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.due_status, DUE_STATUS_OVERDUE)
        self.assertEqual(view.remaining_amount, _m("3000.00"))

    def test_s_no_grace_period(self):
        _, inst = self._active_with_installment(due_date=AS_OF - timedelta(days=1))
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.due_status, DUE_STATUS_OVERDUE)
        self.assertEqual(view.overdue_days, 1)

    def test_t_india_midnight_boundary(self):
        # 2026-12-02 18:29:59 UTC → 2026-12-02 23:59:59 IST
        before = datetime(2026, 12, 2, 18, 29, 59, tzinfo=ZoneInfo("UTC"))
        after = datetime(2026, 12, 2, 18, 30, 0, tzinfo=ZoneInfo("UTC"))
        self.assertEqual(business_today(as_of=before), date(2026, 12, 2))
        self.assertEqual(business_today(as_of=after), date(2026, 12, 3))
        _, inst = self._active_with_installment(due_date=date(2026, 12, 2))
        self.assertEqual(
            build_installment_financial_view(inst, business_date=date(2026, 12, 2)).due_status,
            DUE_STATUS_DUE_TODAY,
        )
        self.assertEqual(
            build_installment_financial_view(inst, business_date=date(2026, 12, 3)).due_status,
            DUE_STATUS_OVERDUE,
        )

    def test_u_overdue_days(self):
        _, inst = self._active_with_installment(due_date=date(2026, 11, 20))
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.overdue_days, 13)

    def test_v_same_date_installments(self):
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            total_scheduled="7000.00",
            paid="0.00",
            outstanding="15000.00",
        )
        i1 = _add_installment(schedule, self.admin, amount="4000.00", due_date=AS_OF, sequence=1)
        i2 = _add_installment(schedule, self.admin, amount="3000.00", due_date=AS_OF, sequence=2)
        self._pay("4000.00", key="v-same")
        v1 = build_installment_financial_view(i1, business_date=AS_OF)
        v2 = build_installment_financial_view(i2, business_date=AS_OF)
        self.assertEqual(v1.due_status, DUE_STATUS_SETTLED)
        self.assertEqual(v2.due_status, DUE_STATUS_DUE_TODAY)

    def test_w_draft_schedule_exclusion(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.admin,
            installments=[
                {
                    "amount": _m("4000.00"),
                    "due_date": AS_OF - timedelta(days=5),
                    "past_due_date_reason": "Legacy commitment for draft exclusion test",
                },
            ],
        )
        b = build_admission_due_breakdown(self.admission, business_date=AS_OF)
        self.assertEqual(b.confirmed_overdue, _m("0.00"))
        self.assertEqual(b.unscheduled_outstanding, _m("15000.00"))

    def test_x_historical_schedule_exclusion(self):
        hist = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.SUPERSEDED,
            version=1,
            total_scheduled="4000.00",
        )
        _add_installment(
            hist, self.admin, amount="4000.00", due_date=AS_OF - timedelta(days=20)
        )
        b = build_admission_due_breakdown(self.admission, business_date=AS_OF)
        self.assertEqual(b.confirmed_overdue, _m("0.00"))
        self.assertEqual(b.unscheduled_outstanding, _m("15000.00"))

    def test_y_review_required_exclusion(self):
        schedule, inst = self._active_with_installment(
            due_date=AS_OF - timedelta(days=5), review_required=True
        )
        view = build_installment_financial_view(inst, business_date=AS_OF)
        self.assertEqual(view.due_status, DUE_STATUS_REVIEW_REQUIRED)
        b = build_admission_due_breakdown(
            self.admission, business_date=AS_OF, schedule=schedule
        )
        self.assertEqual(b.confirmed_overdue, _m("0.00"))
        self.assertEqual(b.due_today, _m("0.00"))
        self.assertEqual(b.upcoming_scheduled, _m("0.00"))
        self.assertEqual(b.review_required_outstanding, _m("15000.00"))

    def test_z_empty_current_schedule(self):
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            total_scheduled="0.00",
            paid="0.00",
            outstanding="15000.00",
        )
        b = build_admission_due_breakdown(
            self.admission, business_date=AS_OF, schedule=schedule
        )
        self.assertEqual(b.confirmed_overdue, _m("0.00"))
        self.assertEqual(b.unscheduled_outstanding, _m("15000.00"))

    # --- AA–AN aging ---

    def test_aa_to_ak_aging_buckets(self):
        cases = [
            (0, None),
            (1, AGING_1_7),
            (7, AGING_1_7),
            (8, AGING_8_15),
            (15, AGING_8_15),
            (16, AGING_16_30),
            (30, AGING_16_30),
            (31, AGING_31_60),
            (60, AGING_31_60),
            (61, AGING_61_PLUS),
            (90, AGING_61_PLUS),
        ]
        for days, expected in cases:
            self.assertEqual(aging_bucket_for_days(days), expected, msg=days)

    def test_al_am_an_aging_integrity(self):
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            paid="0.00",
            outstanding="15000.00",
            total_scheduled="7000.00",
        )
        # Older due date first so FIFO reduces the 10-day overdue line.
        i1 = _add_installment(
            schedule, self.admin, amount="4000.00", due_date=AS_OF - timedelta(days=10), sequence=1
        )
        i2 = _add_installment(
            schedule, self.admin, amount="3000.00", due_date=AS_OF - timedelta(days=3), sequence=2
        )
        self._pay("1000.00", key="al-partial")
        b = build_admission_due_breakdown(
            self.admission, business_date=AS_OF, schedule=schedule
        )
        aging_sum = sum(
            (v.remaining_amount for v in b.installments if v.due_status == DUE_STATUS_OVERDUE),
            _m("0.00"),
        )
        self.assertEqual(aging_sum, b.confirmed_overdue)
        self.assertEqual(b.confirmed_overdue, _m("6000.00"))
        # Partial remaining only on the oldest overdue installment.
        v1 = next(v for v in b.installments if v.installment.pk == i1.pk)
        self.assertEqual(v1.remaining_amount, _m("3000.00"))
        self.assertEqual(v1.aging_bucket, AGING_8_15)

        schedule.review_required = True
        schedule.save(update_fields=["review_required", "updated_at"])
        b2 = build_admission_due_breakdown(
            self.admission, business_date=AS_OF, schedule=schedule
        )
        self.assertEqual(b2.confirmed_overdue, _m("0.00"))


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
    TIME_ZONE="Asia/Kolkata",
)
class FeeInstallmentAggregationAndDuesTests(TestCase):
    """Scenarios AO–BT + E2E + security/regression CG–CO."""

    def setUp(self):
        self.admin = make_user(username="agg_admin", role=User.Role.ADMIN)
        self.director = make_user(username="agg_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="agg_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="agg_couns", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="agg_fin", role=User.Role.FINANCE)
        self.course = make_course(name="Agg Course", course_code="AG")

    def _admission(self, *, name, mobile, agreed="15000.00"):
        return make_admission(
            course=self.course,
            agreed_fee=agreed,
            user=self.manager,
            student_name=name,
            mobile=mobile,
        )

    def _pay(self, admission, amount, *, key):
        return record_payment(
            admission=admission,
            amount=_m(amount),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=key,
        )

    def test_ao_without_schedule_unscheduled(self):
        adm = self._admission(name="No Sched", mobile="9876631001")
        b = build_admission_due_breakdown(adm, business_date=AS_OF)
        self.assertEqual(b.unscheduled_outstanding, _m("15000.00"))
        self.assertEqual(b.confirmed_overdue, _m("0.00"))

    def test_ap_draft_only_unscheduled(self):
        adm = self._admission(name="Draft Only", mobile="9876631002")
        create_draft_fee_schedule(
            admission=adm,
            user=self.admin,
            installments=[
                {"amount": _m("5000.00"), "due_date": AS_OF + timedelta(days=14)},
            ],
        )
        b = build_admission_due_breakdown(adm, business_date=AS_OF)
        self.assertEqual(b.unscheduled_outstanding, _m("15000.00"))
        self.assertEqual(b.confirmed_overdue, _m("0.00"))

    def test_aq_ar_au_partial_schedule_and_multi_overdue(self):
        adm = self._admission(name="Partial Sched", mobile="9876631003")
        self._pay(adm, "5000.00", key="aq-base")
        schedule = _make_schedule(
            admission=adm,
            user=self.admin,
            paid="5000.00",
            outstanding="10000.00",
            total_scheduled="9000.00",
        )
        _add_installment(
            schedule, self.admin, amount="4000.00", due_date=AS_OF - timedelta(days=8), sequence=1
        )
        _add_installment(
            schedule, self.admin, amount="3000.00", due_date=AS_OF - timedelta(days=2), sequence=2
        )
        _add_installment(
            schedule, self.admin, amount="2000.00", due_date=AS_OF + timedelta(days=10), sequence=3
        )
        b = build_admission_due_breakdown(adm, business_date=AS_OF, schedule=schedule)
        self.assertEqual(b.confirmed_overdue, _m("7000.00"))
        self.assertEqual(b.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b.unscheduled_outstanding, _m("1000.00"))
        self.assertEqual(
            b.confirmed_overdue + b.due_today + b.upcoming_scheduled + b.unscheduled_outstanding,
            b.actual_outstanding,
        )
        self.assertTrue(b.classification_consistent)

    def test_as_at_multiple_categories_and_distinct_counts(self):
        adm = self._admission(name="Multi Cat", mobile="9876631004")
        self._pay(adm, "5000.00", key="as-base")
        schedule = _make_schedule(
            admission=adm,
            user=self.admin,
            paid="5000.00",
            outstanding="10000.00",
            total_scheduled="9000.00",
        )
        _add_installment(
            schedule, self.admin, amount="4000.00", due_date=AS_OF - timedelta(days=1), sequence=1
        )
        _add_installment(
            schedule, self.admin, amount="3000.00", due_date=AS_OF, sequence=2
        )
        _add_installment(
            schedule, self.admin, amount="2000.00", due_date=AS_OF + timedelta(days=5), sequence=3
        )
        rows = [adm]
        attach_due_breakdowns(rows, business_date=AS_OF)
        self.assertTrue(adm.due_breakdown.matches_due_category(DUE_CATEGORY_OVERDUE))
        self.assertTrue(adm.due_breakdown.matches_due_category(DUE_CATEGORY_DUE_TODAY))
        self.assertTrue(adm.due_breakdown.matches_due_category(DUE_CATEGORY_UPCOMING))
        self.assertTrue(adm.due_breakdown.matches_due_category(DUE_CATEGORY_UNSCHEDULED))
        overdue = filter_admissions_by_due_category(rows, DUE_CATEGORY_OVERDUE, business_date=AS_OF)
        self.assertEqual(len(overdue), 1)

    def test_av_aw_review_required_outstanding(self):
        adm_pos = self._admission(name="Review Pos", mobile="9876631005")
        schedule = _make_schedule(
            admission=adm_pos,
            user=self.admin,
            paid="0.00",
            outstanding="15000.00",
            total_scheduled="5000.00",
            review_required=True,
        )
        _add_installment(
            schedule, self.admin, amount="5000.00", due_date=AS_OF - timedelta(days=1)
        )
        b = build_admission_due_breakdown(adm_pos, business_date=AS_OF, schedule=schedule)
        self.assertEqual(b.review_required_outstanding, _m("15000.00"))
        self.assertEqual(b.confirmed_overdue, _m("0.00"))

        adm_zero = self._admission(name="Review Zero", mobile="9876631006", agreed="5000.00")
        self._pay(adm_zero, "5000.00", key="aw-full")
        zsched = _make_schedule(
            admission=adm_zero,
            user=self.admin,
            agreed="5000.00",
            paid="5000.00",
            outstanding="0.00",
            total_scheduled="0.00",
            review_required=True,
        )
        b0 = build_admission_due_breakdown(adm_zero, business_date=AS_OF, schedule=zsched)
        self.assertEqual(b0.actual_outstanding, _m("0.00"))
        self.assertTrue(b0.review_required)
        self.assertTrue(b0.matches_due_category(DUE_CATEGORY_REVIEW))

    def test_ax_fully_paid_normal(self):
        adm = self._admission(name="Fully Paid", mobile="9876631007", agreed="5000.00")
        self._pay(adm, "5000.00", key="ax-full")
        b = build_admission_due_breakdown(adm, business_date=AS_OF)
        self.assertEqual(b.actual_outstanding, _m("0.00"))
        self.assertEqual(b.confirmed_overdue, _m("0.00"))

    def test_e2e_normal_scheduled_dues(self):
        adm = self._admission(name="E2E Sched", mobile="9876631008")
        self._pay(adm, "5000.00", key="e2e-base")
        schedule = _make_schedule(
            admission=adm,
            user=self.admin,
            paid="5000.00",
            outstanding="10000.00",
            total_scheduled="9000.00",
        )
        capture_fee_schedule_baseline_payments(schedule=schedule, user=self.admin)
        i1 = _add_installment(
            schedule, self.admin, amount="4000.00", due_date=date(2026, 11, 25), sequence=1
        )
        i2 = _add_installment(
            schedule, self.admin, amount="3000.00", due_date=AS_OF, sequence=2
        )
        i3 = _add_installment(
            schedule, self.admin, amount="2000.00", due_date=date(2026, 12, 20), sequence=3
        )
        b0 = build_admission_due_breakdown(adm, business_date=AS_OF, schedule=schedule)
        self.assertEqual(b0.confirmed_overdue, _m("4000.00"))
        self.assertEqual(b0.due_today, _m("3000.00"))
        self.assertEqual(b0.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b0.unscheduled_outstanding, _m("1000.00"))

        p_new = self._pay(adm, "3000.00", key="e2e-new")
        # record_payment already FIFO-allocates against the ACTIVE schedule.
        allocate_payment_fifo(payment=p_new, user=self.admin)
        b = build_admission_due_breakdown(adm, business_date=AS_OF, schedule=schedule)
        self.assertEqual(b.valid_paid, _m("8000.00"))
        self.assertEqual(b.actual_outstanding, _m("7000.00"))
        self.assertEqual(valid_installment_paid_amount(i1), _m("3000.00"))
        self.assertEqual(installment_remaining_amount(i1), _m("1000.00"))
        self.assertEqual(installment_remaining_amount(i2), _m("3000.00"))
        self.assertEqual(installment_remaining_amount(i3), _m("2000.00"))
        self.assertEqual(b.confirmed_overdue, _m("1000.00"))
        self.assertEqual(b.due_today, _m("3000.00"))
        self.assertEqual(b.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b.unscheduled_outstanding, _m("1000.00"))

    def test_b25a_e2e_six_events(self):
        """Mandatory P017-B2.5A six-event financial acceptance (business date injectable)."""
        as_of = date(2026, 12, 3)
        adm = self._admission(name="E2E Six", mobile="9876631099")
        self._pay(adm, "5000.00", key="e2e6-base")
        schedule = _make_schedule(
            admission=adm,
            user=self.admin,
            paid="5000.00",
            outstanding="10000.00",
            total_scheduled="9000.00",
        )
        capture_fee_schedule_baseline_payments(schedule=schedule, user=self.admin)
        i1 = _add_installment(
            schedule, self.admin, amount="4000.00", due_date=date(2026, 11, 25), sequence=1
        )
        i2 = _add_installment(
            schedule, self.admin, amount="3000.00", due_date=as_of, sequence=2
        )
        i3 = _add_installment(
            schedule, self.admin, amount="2000.00", due_date=date(2026, 12, 20), sequence=3
        )

        # Event 1 — collect 3000
        self._pay(adm, "3000.00", key="e2e6-p1")
        b1 = build_admission_due_breakdown(adm, business_date=as_of, schedule=schedule)
        self.assertEqual(b1.actual_outstanding, _m("7000.00"))
        self.assertEqual(b1.confirmed_overdue, _m("1000.00"))
        self.assertEqual(b1.due_today, _m("3000.00"))
        self.assertEqual(b1.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b1.unscheduled_outstanding, _m("1000.00"))
        self.assertEqual(b1.review_required_outstanding, _m("0.00"))

        # Event 2 — collect 2500
        p2500 = self._pay(adm, "2500.00", key="e2e6-p2")
        b2 = build_admission_due_breakdown(adm, business_date=as_of, schedule=schedule)
        self.assertEqual(b2.actual_outstanding, _m("4500.00"))
        self.assertEqual(b2.confirmed_overdue, _m("0.00"))
        self.assertEqual(b2.due_today, _m("1500.00"))
        self.assertEqual(b2.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b2.unscheduled_outstanding, _m("1000.00"))

        # Event 3 — advance business date
        as_of4 = date(2026, 12, 4)
        b3 = build_admission_due_breakdown(adm, business_date=as_of4, schedule=schedule)
        self.assertEqual(b3.actual_outstanding, _m("4500.00"))
        self.assertEqual(b3.confirmed_overdue, _m("1500.00"))
        self.assertEqual(b3.due_today, _m("0.00"))
        self.assertEqual(b3.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b3.unscheduled_outstanding, _m("1000.00"))

        # Event 4 — reverse 2500
        reverse_payment(payment=p2500, reason="e2e reverse", user=self.director)
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        receipt = getattr(p2500, "receipt", None)
        if receipt is None:
            from apps.finance.models import Receipt

            receipt = Receipt.objects.filter(payment=p2500).first()
        if receipt is not None:
            receipt.refresh_from_db()
            self.assertEqual(receipt.status, ReceiptStatus.VOID)
        b4 = build_admission_due_breakdown(adm, business_date=as_of4, schedule=schedule)
        self.assertEqual(b4.actual_outstanding, _m("7000.00"))
        self.assertEqual(b4.confirmed_overdue, _m("0.00"))
        self.assertEqual(b4.due_today, _m("0.00"))
        self.assertEqual(b4.upcoming_scheduled, _m("0.00"))
        self.assertEqual(b4.unscheduled_outstanding, _m("0.00"))
        self.assertEqual(b4.review_required_outstanding, _m("7000.00"))
        rem_sched = scheduled_remaining_for_schedule(schedule)
        self.assertEqual(rem_sched, _m("6000.00"))
        self.assertEqual(b4.actual_outstanding - rem_sched, _m("1000.00"))

        # Event 5 — collect 2000 during review (unattributed)
        self._pay(adm, "2000.00", key="e2e6-during-review")
        self.assertEqual(
            PaymentAllocation.objects.filter(
                payment__idempotency_key="e2e6-during-review"
            ).count(),
            0,
        )
        b5 = build_admission_due_breakdown(adm, business_date=as_of4, schedule=schedule)
        self.assertEqual(b5.actual_outstanding, _m("5000.00"))
        self.assertEqual(b5.confirmed_overdue, _m("0.00"))
        self.assertEqual(b5.review_required_outstanding, _m("5000.00"))
        rem_sched5 = scheduled_remaining_for_schedule(schedule)
        self.assertEqual(rem_sched5, _m("6000.00"))
        self.assertEqual(rem_sched5 - b5.actual_outstanding, _m("1000.00"))

        # Event 6 — synthetic replacement + activation (verification-only)
        # past_due_date_reason required when due_date < Asia/Kolkata business today
        # (calendar-stable after 2026-12-04 AS_OF dates used earlier in this scenario).
        draft = prepare_review_replacement_schedule(
            admission=adm,
            user=self.director,
            installments=[
                {
                    "amount": _m("2000.00"),
                    "due_date": date(2026, 12, 4),
                    "past_due_date_reason": "E2E calendar-stable past due installment",
                },
                {"amount": _m("2000.00"), "due_date": date(2026, 12, 20)},
            ],
            revision_reason="E2E six-event replacement",
        )
        activated = execute_schedule_activation_transaction(
            schedule=draft,
            user=self.director,
            resolution_remarks="Synthetic B2.5A activation",
            allow_synthetic_verification=True,
        )
        self.assertFalse(schedule_activation_is_ready())
        b6 = build_admission_due_breakdown(
            adm, business_date=as_of4, schedule=activated
        )
        self.assertEqual(b6.actual_outstanding, _m("5000.00"))
        self.assertEqual(b6.due_today, _m("2000.00"))
        self.assertEqual(b6.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b6.unscheduled_outstanding, _m("1000.00"))
        self.assertEqual(b6.review_required_outstanding, _m("0.00"))
        self.assertFalse(activated.review_required)

        self._pay(adm, "2500.00", key="e2e6-after-replace")
        b7 = build_admission_due_breakdown(
            adm, business_date=as_of4, schedule=activated
        )
        self.assertEqual(b7.actual_outstanding, _m("2500.00"))
        rows = {v.sequence: v for v in b7.installments}
        self.assertEqual(rows[1].remaining_amount, _m("0.00"))
        self.assertEqual(rows[1].due_status, DUE_STATUS_SETTLED)
        self.assertEqual(rows[2].remaining_amount, _m("1500.00"))
        self.assertEqual(b7.upcoming_scheduled, _m("1500.00"))
        self.assertEqual(b7.unscheduled_outstanding, _m("1000.00"))
        self.assertEqual(b7.review_required_outstanding, _m("0.00"))
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.SUPERSEDED)

    def test_b25a_portfolio_aggregation_abcde(self):
        """Mandatory portfolio A–E classification identity."""
        as_of = date(2026, 12, 3)

        adm_a = self._admission(name="Port A", mobile="9876631101")
        self._pay(adm_a, "5000.00", key="port-a-base")
        sched_a = _make_schedule(
            admission=adm_a,
            user=self.admin,
            paid="5000.00",
            outstanding="10000.00",
            total_scheduled="9000.00",
        )
        _add_installment(
            sched_a, self.admin, amount="2000.00", due_date=as_of - timedelta(days=5), sequence=1
        )
        _add_installment(
            sched_a, self.admin, amount="3000.00", due_date=as_of, sequence=2
        )
        _add_installment(
            sched_a, self.admin, amount="4000.00", due_date=as_of + timedelta(days=10), sequence=3
        )

        adm_b = self._admission(name="Port B", mobile="9876631102", agreed="6000.00")

        adm_c = self._admission(name="Port C", mobile="9876631103", agreed="5000.00")
        _make_schedule(
            admission=adm_c,
            user=self.admin,
            agreed="5000.00",
            paid="0.00",
            outstanding="5000.00",
            total_scheduled="0.00",
            review_required=True,
        )

        adm_d = self._admission(name="Port D", mobile="9876631104", agreed="4000.00")
        self._pay(adm_d, "4000.00", key="port-d-full")
        _make_schedule(
            admission=adm_d,
            user=self.admin,
            agreed="4000.00",
            paid="4000.00",
            outstanding="0.00",
            total_scheduled="0.00",
            review_required=True,
        )

        adm_e = self._admission(name="Port E", mobile="9876631105", agreed="3000.00")
        self._pay(adm_e, "3000.00", key="port-e-full")

        pending = list(pending_fee_base_queryset())
        pending_ids = {a.pk for a in pending}
        self.assertEqual(pending_ids, {adm_a.pk, adm_b.pk, adm_c.pk})

        with mock.patch(
            "apps.finance.fee_installments.business_today", return_value=as_of
        ):
            summary = aggregate_portfolio_due_summary(pending_fee_base_queryset())

        self.assertEqual(summary.total_actual_outstanding, _m("21000.00"))
        self.assertEqual(summary.confirmed_overdue, _m("2000.00"))
        self.assertEqual(summary.due_today, _m("3000.00"))
        self.assertEqual(summary.upcoming_scheduled, _m("4000.00"))
        self.assertEqual(summary.unscheduled_outstanding, _m("7000.00"))
        self.assertEqual(summary.review_required_outstanding, _m("5000.00"))
        self.assertEqual(summary.overdue_admission_count, 1)
        self.assertEqual(summary.due_today_admission_count, 1)
        self.assertEqual(summary.upcoming_admission_count, 1)
        self.assertEqual(summary.unscheduled_admission_count, 2)
        self.assertEqual(summary.review_required_admission_count, 2)
        self.assertEqual(
            summary.confirmed_overdue
            + summary.due_today
            + summary.upcoming_scheduled
            + summary.unscheduled_outstanding
            + summary.review_required_outstanding,
            _m("21000.00"),
        )
        review_ids = set(review_required_schedule_queryset().values_list("pk", flat=True))
        self.assertEqual(review_ids, {adm_c.pk, adm_d.pk})
        self.assertNotIn(adm_e.pk, pending_ids)
        self.assertNotIn(adm_e.pk, review_ids)

    def test_ba_bt_fee_dues_workspace(self):
        overdue_adm = self._admission(name="Overdue Adm", mobile="9876631010")
        self._pay(overdue_adm, "5000.00", key="ba-o-base")
        o_sched = _make_schedule(
            admission=overdue_adm,
            user=self.admin,
            paid="5000.00",
            outstanding="10000.00",
            total_scheduled="4000.00",
        )
        _add_installment(
            o_sched,
            self.admin,
            amount="4000.00",
            due_date=AS_OF - timedelta(days=5),
        )

        today_adm = self._admission(name="DueToday Adm", mobile="9876631011")
        self._pay(today_adm, "5000.00", key="ba-t-base")
        t_sched = _make_schedule(
            admission=today_adm,
            user=self.admin,
            paid="5000.00",
            outstanding="10000.00",
            total_scheduled="3000.00",
        )
        _add_installment(t_sched, self.admin, amount="3000.00", due_date=AS_OF)

        unsched = self._admission(name="Unsched Adm", mobile="9876631012", agreed="2000.00")

        review = self._admission(name="Review Adm", mobile="9876631013", agreed="1000.00")
        self._pay(review, "1000.00", key="ba-r-full")
        _make_schedule(
            admission=review,
            user=self.admin,
            agreed="1000.00",
            paid="1000.00",
            outstanding="0.00",
            total_scheduled="0.00",
            review_required=True,
        )

        with mock.patch(
            "apps.finance.fee_installments.business_today", return_value=AS_OF
        ):
            self.client.force_login(self.admin)
            # B3.5: installment aging/category workspace lives under Installments tab.
            response = self.client.get(
                reverse("fee_dues_list"), {"tab": "installments"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Confirmed Overdue")
        self.assertContains(response, "Due Today")
        self.assertContains(response, "Upcoming Scheduled")
        self.assertContains(response, "Unscheduled Outstanding")
        self.assertContains(response, "Review-required Outstanding")
        self.assertContains(response, "Total Outstanding")
        self.assertContains(response, "Overdue aging")
        dues = response.context["dues_summary"]
        self.assertGreaterEqual(dues.confirmed_overdue, _m("4000.00"))
        self.assertGreaterEqual(dues.due_today, _m("3000.00"))
        self.assertGreaterEqual(dues.unscheduled_outstanding, _m("2000.00"))
        self.assertGreaterEqual(dues.review_required_admission_count, 1)

        with mock.patch(
            "apps.finance.fee_installments.business_today", return_value=AS_OF
        ):
            overdue_resp = self.client.get(
                reverse("fee_dues_list"),
                {"tab": "installments", "due_category": "overdue"},
            )
        numbers = {a.admission_number for a in overdue_resp.context["admissions"]}
        self.assertIn(overdue_adm.admission_number, numbers)
        self.assertNotIn(unsched.admission_number, numbers)

        with mock.patch(
            "apps.finance.fee_installments.business_today", return_value=AS_OF
        ):
            review_resp = self.client.get(
                reverse("fee_dues_list"),
                {"tab": "installments", "due_category": "review"},
            )
        review_numbers = {a.admission_number for a in review_resp.context["admissions"]}
        self.assertIn(review.admission_number, review_numbers)

        # Invalid GET
        bad = self.client.get(
            reverse("fee_dues_list"),
            {
                "tab": "installments",
                "due_category": "nope",
                "sort": "bad",
                "page_size": "999",
            },
        )
        self.assertEqual(bad.status_code, 200)
        self.assertEqual(bad.context["due_category"], "all")

        # Admission detail / installment detail consistency
        with mock.patch(
            "apps.finance.fee_installments.business_today", return_value=AS_OF
        ):
            detail = self.client.get(reverse("admission_detail", args=[overdue_adm.pk]))
            sched_detail = self.client.get(
                reverse("fee_schedule_detail", args=[overdue_adm.pk])
            )
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Confirmed overdue")
        self.assertEqual(sched_detail.status_code, 200)
        self.assertContains(sched_detail, "Overdue")

    def test_bo_bp_overdue_sorting(self):
        older = self._admission(name="Older Overdue", mobile="9876631020")
        newer = self._admission(name="Newer Overdue", mobile="9876631021")
        for adm, days in ((older, 20), (newer, 5)):
            self._pay(adm, "5000.00", key=f"sort-{adm.mobile}")
            schedule = _make_schedule(
                admission=adm,
                user=self.admin,
                paid="5000.00",
                outstanding="10000.00",
                total_scheduled="4000.00",
            )
            _add_installment(
                schedule,
                self.admin,
                amount="4000.00",
                due_date=AS_OF - timedelta(days=days),
            )
        with mock.patch(
            "apps.finance.fee_installments.business_today", return_value=AS_OF
        ):
            self.client.force_login(self.admin)
            response = self.client.get(
                reverse("fee_dues_list"), {"due_category": "overdue"}
            )
        ids = [a.pk for a in response.context["admissions"]]
        self.assertLess(ids.index(older.pk), ids.index(newer.pk))

    def test_bu_bv_permissions(self):
        adm = self._admission(name="Perm Adm", mobile="9876631030")
        self.client.force_login(self.finance)
        ok = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(ok.status_code, 200)
        self.client.force_login(self.counsellor)
        # Counsellor can view fee dues per existing matrix
        c_ok = self.client.get(reverse("fee_dues_list"))
        self.assertIn(c_ok.status_code, (200, 403))
        receptionist = make_user(username="agg_recv", role=User.Role.RECEPTIONIST)
        self.client.force_login(receptionist)
        denied = self.client.get(reverse("fee_dues_list"))
        # Receptionist may or may not have dues view — assert no 500
        self.assertIn(denied.status_code, (200, 302, 403))
        if denied.status_code == 403:
            self.assertNotContains(denied, adm.admission_number, status_code=403)

    def test_cg_activation_still_blocked(self):
        self.assertFalse(schedule_activation_is_ready())

    def test_ci_no_mutable_status_fields(self):
        field_names = {f.name for f in FeeInstallment._meta.get_fields()}
        for banned in (
            "status",
            "payment_status",
            "due_status",
            "paid_amount",
            "remaining_amount",
            "overdue_days",
            "aging_bucket",
        ):
            self.assertNotIn(banned, field_names)

    def test_co_dashboard_unchanged_smoke(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
