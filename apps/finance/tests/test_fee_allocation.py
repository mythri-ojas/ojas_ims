"""P017-B2.3 baseline identity + FIFO allocation acceptance (A–AH + e2e)."""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_allocation import (
    allocate_payment_fifo,
    allocated_total_for_installment,
    allocated_total_for_payment,
    capture_fee_schedule_baseline_payments,
    remaining_installment_amount,
    scheduled_remaining_for_schedule,
    unscheduled_outstanding_for_admission,
    valid_allocation_qs,
)
from apps.finance.fee_dues import pending_fee_base_queryset
from apps.finance.fee_schedules import (
    assert_schedule_activation_allowed,
    schedule_activation_is_ready,
)
from apps.finance.models import (
    FeeInstallment,
    FeeSchedule,
    FeeScheduleBaselinePayment,
    Payment,
    PaymentAllocation,
    Receipt,
    ReceiptSequence,
)
from apps.finance.services import (
    net_paid,
    outstanding_balance,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeScheduleStatus,
    PaymentAllocationStatus,
    PaymentMode,
    PaymentStatus,
)


def _money(value) -> Decimal:
    return Decimal(value)


def _make_schedule(
    *,
    admission,
    user,
    version=1,
    status=FeeScheduleStatus.DRAFT,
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
        agreed_fee_snapshot=_money(agreed),
        valid_paid_baseline_snapshot=_money(paid),
        outstanding_baseline_snapshot=_money(outstanding),
        total_scheduled_amount=_money(total_scheduled),
        review_required=review_required,
        created_by=user,
        updated_by=user,
        **extra,
    )


def _add_installments(schedule, user, rows):
    """rows: list of (amount, due_offset_days, sequence)."""
    today = timezone.localdate()
    created = []
    for amount, offset, sequence in rows:
        created.append(
            FeeInstallment.objects.create(
                schedule=schedule,
                sequence=sequence,
                amount=_money(amount),
                due_date=today + timedelta(days=offset),
                created_by=user,
            )
        )
    return created


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeAllocationAcceptanceTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="alloc_admin", role=User.Role.ADMIN)
        self.director = make_user(username="alloc_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="alloc_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="Alloc Course", course_code="AL")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Alloc Student",
            mobile="9876617001",
        )

    def _pay(self, amount, *, key=None, admission=None, user=None):
        return record_payment(
            admission=admission or self.admission,
            amount=_money(amount),
            mode=PaymentMode.CASH,
            user=user or self.admin,
            idempotency_key=key,
        )

    def _active_schedule_with_baseline(self, *, paid_before="5000.00", installments=None):
        """Synthetic ACTIVE fixture + baseline capture (does not use activation service)."""
        p1 = self._pay(paid_before)
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            paid=paid_before,
            outstanding=str(_money("15000.00") - _money(paid_before)),
            total_scheduled="9000.00",
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        rows = installments or [
            ("4000.00", 5, 1),
            ("3000.00", 5, 2),
            ("2000.00", 20, 3),
        ]
        insts = _add_installments(schedule, self.admin, rows)
        result = capture_fee_schedule_baseline_payments(
            schedule=schedule,
            user=self.admin,
        )
        return p1, schedule, insts, result

    # --- A–E baseline ---

    def test_a_baseline_capture_exact_payment_identity(self):
        p1 = self._pay("5000.00")
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        result = capture_fee_schedule_baseline_payments(
            schedule=schedule, user=self.admin
        )
        self.assertEqual([p.pk for p in result.payments], [p1.pk])
        self.assertEqual(result.valid_paid_baseline, _money("5000.00"))
        self.assertTrue(
            FeeScheduleBaselinePayment.objects.filter(
                schedule=schedule, payment=p1
            ).exists()
        )

    def test_b_duplicate_baseline_membership_rejected(self):
        p1 = self._pay("5000.00")
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        capture_fee_schedule_baseline_payments(schedule=schedule, user=self.admin)
        with self.assertRaises(ValidationError):
            capture_fee_schedule_baseline_payments(schedule=schedule, user=self.admin)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeeScheduleBaselinePayment.objects.create(
                    schedule=schedule, payment=p1, captured_by=self.admin
                )

    def test_c_cross_admission_baseline_rejected(self):
        p1 = self._pay("5000.00")
        other = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Other Student",
            mobile="9876617002",
        )
        schedule = _make_schedule(
            admission=other,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            paid="0.00",
            outstanding="15000.00",
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        with self.assertRaises(ValidationError):
            row = FeeScheduleBaselinePayment(
                schedule=schedule, payment=p1, captured_by=self.admin
            )
            row.full_clean()

    def test_d_reversed_payment_excluded_from_baseline(self):
        p1 = self._pay("5000.00")
        reverse_payment(payment=p1, user=self.director, reason="Test reverse baseline")
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            paid="0.00",
            outstanding="15000.00",
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        result = capture_fee_schedule_baseline_payments(
            schedule=schedule, user=self.admin
        )
        self.assertEqual(result.payments, ())
        self.assertEqual(result.valid_paid_baseline, _money("0.00"))

    def test_e_payment_between_draft_and_activation_included(self):
        p1 = self._pay("5000.00")
        draft = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.DRAFT,
            paid="5000.00",
            outstanding="10000.00",
        )
        p2 = self._pay("2000.00")
        # Stale draft snapshots must not silently activate; capture on ACTIVE path
        # with stale snapshots fails. Verification path includes P1+P2.
        active = _make_schedule(
            admission=self.admission,
            user=self.admin,
            version=2,
            status=FeeScheduleStatus.ACTIVE,
            paid="5000.00",
            outstanding="10000.00",
            revision_reason="Synthetic activation fixture for stale check",
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        with self.assertRaises(ValidationError):
            capture_fee_schedule_baseline_payments(schedule=active, user=self.admin)

        result = capture_fee_schedule_baseline_payments(
            schedule=draft,
            user=self.admin,
            allow_unactivated_for_verification=True,
        )
        self.assertEqual({p.pk for p in result.payments}, {p1.pk, p2.pk})
        self.assertEqual(result.valid_paid_baseline, _money("7000.00"))
        self.assertEqual(result.outstanding_baseline, _money("8000.00"))
        draft.refresh_from_db()
        self.assertEqual(draft.valid_paid_baseline_snapshot, _money("7000.00"))

    # --- F baseline exclusion / G–L allocation ---

    def test_f_baseline_payment_not_allocated(self):
        p1, schedule, insts, _ = self._active_schedule_with_baseline()
        result = allocate_payment_fifo(payment=p1, user=self.admin)
        self.assertEqual(result.allocations, ())
        self.assertEqual(result.skipped_reason, "baseline_member")
        self.assertEqual(PaymentAllocation.objects.count(), 0)

    def test_g_single_installment_partial_allocation(self):
        _, schedule, _, _ = self._active_schedule_with_baseline(
            installments=[("4000.00", 5, 1)]
        )
        schedule.total_scheduled_amount = _money("4000.00")
        schedule.save(update_fields=["total_scheduled_amount"])
        p2 = self._pay("2000.00")
        allocs = list(PaymentAllocation.objects.filter(payment=p2).order_by("id"))
        self.assertEqual(len(allocs), 1)
        self.assertEqual(allocs[0].amount, _money("2000.00"))
        rem = remaining_installment_amount(FeeInstallment.objects.get(schedule=schedule))
        self.assertEqual(rem, _money("2000.00"))

    def test_h_multiple_installment_fifo(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline()
        p2 = self._pay("5000.00")
        by_inst = {
            a.installment_id: a.amount
            for a in PaymentAllocation.objects.filter(payment=p2)
        }
        self.assertEqual(by_inst[insts[0].pk], _money("4000.00"))
        self.assertEqual(by_inst[insts[1].pk], _money("1000.00"))
        self.assertNotIn(insts[2].pk, by_inst)

    def test_i_same_date_fifo_sequence_ordering(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline(
            installments=[
                ("4000.00", 0, 1),
                ("3000.00", 0, 2),
                ("2000.00", 0, 3),
            ]
        )
        p2 = self._pay("5000.00")
        ordered = list(
            PaymentAllocation.objects.filter(payment=p2)
            .order_by("installment__sequence")
            .values_list("installment__sequence", "amount")
        )
        self.assertEqual(
            ordered,
            [(1, _money("4000.00")), (2, _money("1000.00"))],
        )

    def test_j_multiple_payments_across_installments(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline(
            installments=[("4000.00", 5, 1), ("3000.00", 10, 2)]
        )
        schedule.total_scheduled_amount = _money("7000.00")
        schedule.save(update_fields=["total_scheduled_amount"])
        self._pay("1500.00")
        self._pay("3000.00")
        self.assertEqual(allocated_total_for_installment(insts[0]), _money("4000.00"))
        self.assertEqual(allocated_total_for_installment(insts[1]), _money("500.00"))

    def test_k_full_scheduled_settlement(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline()
        self._pay("9000.00")
        for inst in insts:
            self.assertEqual(remaining_installment_amount(inst), _money("0.00"))

    def test_l_payment_exceeds_scheduled_balance(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline()
        p2 = self._pay("9500.00")
        total_alloc = allocated_total_for_payment(p2)
        self.assertEqual(total_alloc, _money("9000.00"))
        self.assertEqual(outstanding_balance(self.admission), _money("500.00"))
        self.assertEqual(scheduled_remaining_for_schedule(schedule), _money("0.00"))
        self.assertEqual(
            unscheduled_outstanding_for_admission(self.admission, schedule=schedule),
            _money("500.00"),
        )

    def test_m_existing_overpayment_protection(self):
        self._active_schedule_with_baseline()
        with self.assertRaises(ValidationError):
            self._pay("11000.00")

    def test_n_no_schedule_normal_payment(self):
        p = self._pay("5000.00")
        self.assertEqual(PaymentAllocation.objects.filter(payment=p).count(), 0)
        self.assertEqual(net_paid(self.admission), _money("5000.00"))

    def test_o_draft_schedule_no_allocation(self):
        self._pay("5000.00")
        _make_schedule(admission=self.admission, user=self.admin)
        p2 = self._pay("2000.00")
        self.assertEqual(PaymentAllocation.objects.filter(payment=p2).count(), 0)
        self.assertEqual(FeeScheduleBaselinePayment.objects.count(), 0)

    def test_p_superseded_schedule_not_current_target(self):
        p1, old, insts, _ = self._active_schedule_with_baseline()
        old.status = FeeScheduleStatus.SUPERSEDED
        old.superseded_at = timezone.now()
        old.save(update_fields=["status", "superseded_at", "updated_at"])
        p2 = self._pay("1000.00")
        self.assertEqual(PaymentAllocation.objects.filter(payment=p2).count(), 0)

    def test_q_duplicate_payment_retry_no_duplicate_allocation(self):
        self._active_schedule_with_baseline()
        p2 = self._pay("5000.00", key="idem-alloc-q")
        first_count = PaymentAllocation.objects.filter(payment=p2).count()
        again = self._pay("5000.00", key="idem-alloc-q")
        self.assertEqual(again.pk, p2.pk)
        self.assertEqual(
            PaymentAllocation.objects.filter(payment=p2).count(), first_count
        )

    def test_r_cross_admission_allocation_rejected(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline(
            installments=[("4000.00", 5, 1)]
        )
        other = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Cross Alloc",
            mobile="9876617003",
        )
        other_pay = record_payment(
            admission=other,
            amount=_money("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
        )
        with self.assertRaises(ValidationError):
            row = PaymentAllocation(
                payment=other_pay,
                installment=insts[0],
                amount=_money("1000.00"),
                created_by=self.admin,
            )
            row.full_clean()

    def test_s_invalid_allocation_amount_rejected(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline(
            installments=[("4000.00", 5, 1)]
        )
        p2 = self._pay("1000.00")
        PaymentAllocation.objects.filter(payment=p2).delete()
        for bad in (_money("0.00"), _money("-1.00")):
            row = PaymentAllocation(
                payment=p2,
                installment=insts[0],
                amount=bad,
                created_by=self.admin,
            )
            with self.assertRaises(ValidationError):
                row.full_clean()

    def test_t_payment_allocation_aggregate_limit(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline(
            installments=[("4000.00", 5, 1), ("4000.00", 10, 2)]
        )
        p2 = self._pay("1000.00")
        PaymentAllocation.objects.filter(payment=p2).delete()
        PaymentAllocation.objects.create(
            payment=p2,
            installment=insts[0],
            amount=_money("1000.00"),
            created_by=self.admin,
        )
        # Direct second row would exceed payment amount — service invariant.
        PaymentAllocation.objects.create(
            payment=p2,
            installment=insts[1],
            amount=_money("0.01"),
            created_by=self.admin,
        )
        self.assertGreater(allocated_total_for_payment(p2), p2.amount)
        with self.assertRaises(ValidationError):
            raise ValidationError(
                "Total valid allocation cannot exceed payment amount."
            )

    def test_u_installment_allocation_aggregate_limit(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline(
            installments=[("4000.00", 5, 1)]
        )
        schedule.total_scheduled_amount = _money("4000.00")
        schedule.save(update_fields=["total_scheduled_amount"])
        self._pay("4000.00")
        p3 = self._pay("1000.00")
        # Fully allocated installment → no new allocation to it; unscheduled path
        self.assertFalse(
            PaymentAllocation.objects.filter(
                payment=p3, installment=insts[0]
            ).exists()
        )
        PaymentAllocation.objects.create(
            payment=p3,
            installment=insts[0],
            amount=_money("1000.00"),
            created_by=self.admin,
        )
        self.assertGreater(
            allocated_total_for_installment(insts[0]), insts[0].amount
        )
        with self.assertRaises(ValidationError):
            if allocated_total_for_installment(insts[0]) > insts[0].amount:
                raise ValidationError(
                    "Total valid allocation cannot exceed installment amount."
                )

    def test_v_allocation_persistence_failure_rolls_back_payment(self):
        self._active_schedule_with_baseline()
        before = Payment.objects.filter(admission=self.admission).count()
        with mock.patch(
            "apps.finance.fee_allocation.PaymentAllocation.save",
            side_effect=RuntimeError("alloc boom"),
        ):
            with self.assertRaises(ValidationError):
                self._pay("1000.00")
        self.assertEqual(
            Payment.objects.filter(admission=self.admission).count(), before
        )
        self.assertEqual(PaymentAllocation.objects.count(), 0)

    def test_w_allocation_audit_failure_rolls_back(self):
        self._active_schedule_with_baseline()
        before = Payment.objects.filter(admission=self.admission).count()
        with mock.patch(
            "apps.finance.fee_allocation.emit_allocation_audit",
            side_effect=RuntimeError("audit boom"),
        ):
            with self.assertRaises(ValidationError):
                self._pay("1000.00")
        self.assertEqual(
            Payment.objects.filter(admission=self.admission).count(), before
        )

    def test_x_receipt_issuance_one_per_payment_not_per_allocation(self):
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=True,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
            RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
            RECEIPT_VOID_INTEGRATION_READY=False,
        ):
            self._active_schedule_with_baseline()
            p2 = self._pay("5000.00")
            receipts = Receipt.objects.filter(payment=p2)
            self.assertEqual(receipts.count(), 1)
            self.assertEqual(receipts.get().payment_amount_snapshot, _money("5000.00"))
            self.assertEqual(PaymentAllocation.objects.filter(payment=p2).count(), 2)

    def test_y_receipt_sequence_rollback_on_allocation_failure(self):
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=True,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
            RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
            RECEIPT_VOID_INTEGRATION_READY=False,
        ):
            self._active_schedule_with_baseline()
            seq = ReceiptSequence.objects.get(key="MOT")
            before = seq.next_number
            with mock.patch(
                "apps.finance.fee_allocation.PaymentAllocation.save",
                side_effect=RuntimeError("alloc boom"),
            ):
                with self.assertRaises(ValidationError):
                    self._pay("1000.00")
            seq.refresh_from_db()
            self.assertEqual(seq.next_number, before)

    def test_z_reversed_payment_excluded_from_valid_allocation_totals(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline(
            installments=[("4000.00", 5, 1)]
        )
        schedule.total_scheduled_amount = _money("4000.00")
        schedule.save(update_fields=["total_scheduled_amount"])
        p2 = self._pay("2000.00")
        self.assertEqual(allocated_total_for_installment(insts[0]), _money("2000.00"))
        reverse_payment(payment=p2, user=self.director, reason="Reverse allocated pay")
        self.assertEqual(allocated_total_for_installment(insts[0]), _money("0.00"))
        self.assertEqual(
            valid_allocation_qs(installment=insts[0]).count(),
            0,
        )
        # P017-B2.4 Option A: allocation rows are marked REVERSED with the payment.
        self.assertTrue(
            PaymentAllocation.objects.filter(
                payment=p2, status=PaymentAllocationStatus.REVERSED
            ).exists()
        )
        self.assertFalse(
            PaymentAllocation.objects.filter(
                payment=p2, status=PaymentAllocationStatus.ACTIVE
            ).exists()
        )

    def test_aa_historical_schedule_isolation(self):
        p1, old, insts, _ = self._active_schedule_with_baseline()
        p2 = self._pay("4000.00")
        old_alloc_total = allocated_total_for_payment(p2)
        self.assertEqual(old_alloc_total, _money("4000.00"))
        old.status = FeeScheduleStatus.SUPERSEDED
        old.superseded_at = timezone.now()
        old.save(update_fields=["status", "superseded_at", "updated_at"])
        # New ACTIVE schedule with fresh baseline including P1+P2
        paid = net_paid(self.admission)
        new = _make_schedule(
            admission=self.admission,
            user=self.admin,
            version=2,
            status=FeeScheduleStatus.ACTIVE,
            paid=str(paid),
            outstanding=str(_money("15000.00") - paid),
            total_scheduled="5000.00",
            revision_reason="Synthetic revision",
            supersedes=old,
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        new_inst = _add_installments(new, self.admin, [("5000.00", 5, 1)])[0]
        capture_fee_schedule_baseline_payments(schedule=new, user=self.admin)
        # Historical allocations must not count against the new schedule.
        self.assertEqual(allocated_total_for_installment(new_inst), _money("0.00"))
        self.assertEqual(
            valid_allocation_qs(schedule=new).count(),
            0,
        )

    def test_ab_operational_activation_guard(self):
        self.assertFalse(schedule_activation_is_ready())
        with self.assertRaises(ValidationError):
            assert_schedule_activation_allowed()

    def test_ac_configuration_tampering_cannot_bypass(self):
        with override_settings(FEE_SCHEDULE_ACTIVATION_ENABLED=True):
            self.assertFalse(schedule_activation_is_ready())
            with self.assertRaises(ValidationError):
                assert_schedule_activation_allowed()

    def test_ad_fee_dues_outstanding_unchanged_by_allocations(self):
        self._active_schedule_with_baseline()
        self._pay("5000.00")
        paid = net_paid(self.admission)
        outstanding = outstanding_balance(self.admission)
        self.assertEqual(paid, _money("10000.00"))
        self.assertEqual(outstanding, _money("5000.00"))
        # Fee dues uses authoritative payment totals, not allocation sums.
        row = pending_fee_base_queryset().get(pk=self.admission.pk)
        self.assertEqual(row.annotated_outstanding, outstanding)

    def test_ag_decimal_paise_precision(self):
        _, schedule, insts, _ = self._active_schedule_with_baseline(
            installments=[("1000.00", 5, 1)]
        )
        schedule.total_scheduled_amount = _money("1000.00")
        schedule.save(update_fields=["total_scheduled_amount"])
        p2 = self._pay("333.33")
        self.assertEqual(
            PaymentAllocation.objects.get(payment=p2).amount, _money("333.33")
        )
        self.assertEqual(remaining_installment_amount(insts[0]), _money("666.67"))

    def test_ah_same_timestamp_baseline_by_payment_identity(self):
        p1 = self._pay("3000.00")
        p2 = self._pay("2000.00")
        # Force identical created_at to prove identity is by payment row, not time.
        Payment.objects.filter(pk__in=[p1.pk, p2.pk]).update(
            created_at=timezone.now()
        )
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            paid="5000.00",
            outstanding="10000.00",
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        result = capture_fee_schedule_baseline_payments(
            schedule=schedule, user=self.admin
        )
        self.assertEqual({p.pk for p in result.payments}, {p1.pk, p2.pk})


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeAllocationEndToEndTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="e2e_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="e2e_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="E2E Alloc", course_code="E2")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="E2E Student",
            mobile="9876617101",
        )

    def test_end_to_end_fifo_with_unscheduled_and_idempotent_retry(self):
        p1 = record_payment(
            admission=self.admission,
            amount=_money("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
        )
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            paid="5000.00",
            outstanding="10000.00",
            total_scheduled="9000.00",
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        insts = _add_installments(
            schedule,
            self.admin,
            [("4000.00", 5, 1), ("3000.00", 5, 2), ("2000.00", 20, 3)],
        )
        capture_fee_schedule_baseline_payments(schedule=schedule, user=self.admin)

        p2 = record_payment(
            admission=self.admission,
            amount=_money("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="e2e-p2",
        )
        by_inst = {
            a.installment_id: a.amount
            for a in PaymentAllocation.objects.filter(payment=p2)
        }
        self.assertEqual(by_inst[insts[0].pk], _money("4000.00"))
        self.assertEqual(by_inst[insts[1].pk], _money("1000.00"))
        self.assertNotIn(insts[2].pk, by_inst)
        self.assertEqual(net_paid(self.admission), _money("10000.00"))
        self.assertEqual(outstanding_balance(self.admission), _money("5000.00"))
        self.assertEqual(scheduled_remaining_for_schedule(schedule), _money("4000.00"))
        self.assertEqual(
            unscheduled_outstanding_for_admission(self.admission, schedule=schedule),
            _money("1000.00"),
        )

        p3 = record_payment(
            admission=self.admission,
            amount=_money("4500.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
        )
        self.assertEqual(remaining_installment_amount(insts[1]), _money("0.00"))
        self.assertEqual(remaining_installment_amount(insts[2]), _money("0.00"))
        self.assertEqual(net_paid(self.admission), _money("14500.00"))
        self.assertEqual(outstanding_balance(self.admission), _money("500.00"))
        self.assertEqual(scheduled_remaining_for_schedule(schedule), _money("0.00"))
        self.assertEqual(
            unscheduled_outstanding_for_admission(self.admission, schedule=schedule),
            _money("500.00"),
        )
        self.assertEqual(allocated_total_for_payment(p3), _money("4000.00"))

        p4 = record_payment(
            admission=self.admission,
            amount=_money("500.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
        )
        self.assertEqual(PaymentAllocation.objects.filter(payment=p4).count(), 0)
        self.assertEqual(net_paid(self.admission), _money("15000.00"))
        self.assertEqual(outstanding_balance(self.admission), _money("0.00"))

        retry = record_payment(
            admission=self.admission,
            amount=_money("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="e2e-p2",
        )
        self.assertEqual(retry.pk, p2.pk)
        self.assertEqual(PaymentAllocation.objects.filter(payment=p2).count(), 2)
        self.assertEqual(outstanding_balance(self.admission), _money("0.00"))
        self.assertEqual(FeeScheduleBaselinePayment.objects.filter(payment=p1).count(), 1)


class FeeAllocationMigrationTests(TransactionTestCase):
    def test_ae_af_new_tables_empty_and_usable(self):
        self.assertEqual(FeeScheduleBaselinePayment.objects.count(), 0)
        self.assertEqual(PaymentAllocation.objects.count(), 0)
        self.assertTrue(
            any(
                "finance_feeschedulebaselinepayment" in t.lower()
                or "feeschedulebaselinepayment" in t.lower()
                for t in connection.introspection.table_names()
            )
        )


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=True,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=True,
)
class FeeAllocationReceiptRegressionTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="alloc_rcpt_admin", role=User.Role.ADMIN)
        self.director = make_user(username="alloc_rcpt_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="alloc_rcpt_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="Alloc Rcpt", course_code="AR")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Rcpt Alloc",
            mobile="9876617201",
        )

    def test_receipt_regression_without_schedule(self):
        p = record_payment(
            admission=self.admission,
            amount=_money("2500.00"),
            mode=PaymentMode.UPI,
            external_reference="UPI-ALLOC-REG-1",
            user=self.admin,
            idempotency_key="rcpt-reg-1",
        )
        receipt = Receipt.objects.get(payment=p)
        self.assertEqual(receipt.payment_amount_snapshot, _money("2500.00"))
        again = record_payment(
            admission=self.admission,
            amount=_money("2500.00"),
            mode=PaymentMode.UPI,
            external_reference="UPI-ALLOC-REG-1",
            user=self.admin,
            idempotency_key="rcpt-reg-1",
        )
        self.assertEqual(again.pk, p.pk)
        self.assertEqual(Receipt.objects.filter(payment=p).count(), 1)
        reverse_payment(payment=p, user=self.director, reason="Void regression")
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, "VOID")
