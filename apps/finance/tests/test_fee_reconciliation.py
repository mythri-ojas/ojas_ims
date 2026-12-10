"""P017-B2.4 reconciliation acceptance (A–AZ core + BA–BZ + e2e)."""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.core.exceptions import ValidationError
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_allocation import (
    allocate_payment_fifo,
    allocated_total_for_installment,
    capture_fee_schedule_baseline_payments,
    remaining_installment_amount,
    scheduled_remaining_for_schedule,
)
from apps.finance.fee_dues import pending_fee_base_queryset, review_required_schedule_queryset
from apps.finance.fee_reconciliation import (
    build_reconciliation_summary,
    confirmed_overdue_schedule_eligible,
    temporarily_unattributed_payments_qs,
)
from apps.finance.fee_schedules import (
    draft_is_stale,
    execute_schedule_activation_transaction,
    prepare_review_replacement_schedule,
    schedule_activation_is_ready,
)
from apps.finance.models import (
    FeeInstallment,
    FeeSchedule,
    FeeScheduleBaselinePayment,
    FeeScheduleReviewEvent,
    Payment,
    PaymentAllocation,
    Receipt,
)
from apps.finance.services import (
    approve_fee_change_request,
    create_fee_change_request,
    net_paid,
    outstanding_balance,
    record_payment,
    reject_fee_change_request,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeScheduleReviewEventStatus,
    FeeScheduleReviewEventType,
    FeeScheduleStatus,
    PaymentAllocationStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)
from common.permissions import can_resolve_fee_schedule_review


def _m(v) -> Decimal:
    return Decimal(v)


def _make_schedule(*, admission, user, version=1, status=FeeScheduleStatus.DRAFT, **extra):
    defaults = dict(
        admission=admission,
        version=version,
        status=status,
        agreed_fee_snapshot=_m("15000.00"),
        valid_paid_baseline_snapshot=_m("5000.00"),
        outstanding_baseline_snapshot=_m("10000.00"),
        total_scheduled_amount=_m("9000.00"),
        created_by=user,
        updated_by=user,
    )
    defaults.update(extra)
    return FeeSchedule.objects.create(**defaults)


def _add_installments(schedule, user, rows):
    today = timezone.localdate()
    out = []
    for amount, offset, sequence in rows:
        out.append(
            FeeInstallment.objects.create(
                schedule=schedule,
                sequence=sequence,
                amount=_m(amount),
                due_date=today + timedelta(days=offset),
                created_by=user,
            )
        )
    return out


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeReconciliationAcceptanceTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="rec_admin", role=User.Role.ADMIN)
        self.director = make_user(username="rec_dir", role=User.Role.DIRECTOR)
        self.counsellor = make_user(username="rec_cou", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="rec_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="rec_fin", role=User.Role.FINANCE)
        self.course = make_course(name="Recon Course", course_code="RC")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Recon Student",
            mobile="9876628001",
        )

    def _pay(self, amount, *, key=None, user=None):
        return record_payment(
            admission=self.admission,
            amount=_m(amount),
            mode=PaymentMode.CASH,
            user=user or self.admin,
            idempotency_key=key,
        )

    def _active_with_baseline(self, paid="5000.00"):
        p1 = self._pay(paid)
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m(paid),
            outstanding_baseline_snapshot=_m("15000.00") - _m(paid),
            total_scheduled_amount=_m("9000.00"),
            activated_at=timezone.now(),
            activated_by=self.admin,
            draft_basis_max_payment_id=p1.pk,
        )
        insts = _add_installments(
            schedule,
            self.admin,
            [("4000.00", 5, 1), ("3000.00", 5, 2), ("2000.00", 20, 3)],
        )
        capture_fee_schedule_baseline_payments(schedule=schedule, user=self.admin)
        return p1, schedule, insts

    def test_a_b_allocated_reversal_preserves_later_allocations(self):
        p1, schedule, insts = self._active_with_baseline()
        p2 = self._pay("5000.00")
        p3 = self._pay("4500.00")
        self.assertEqual(PaymentAllocation.objects.filter(payment=p2, status=PaymentAllocationStatus.ACTIVE).count(), 2)
        reverse_payment(payment=p2, user=self.director, reason="Reverse P2 for review")
        p2.refresh_from_db()
        self.assertEqual(p2.status, PaymentStatus.REVERSED)
        self.assertEqual(
            PaymentAllocation.objects.filter(payment=p2, status=PaymentAllocationStatus.REVERSED).count(),
            2,
        )
        self.assertEqual(
            PaymentAllocation.objects.filter(payment=p3, status=PaymentAllocationStatus.ACTIVE).count(),
            2,
        )
        self.assertEqual(net_paid(self.admission), _m("9500.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("5500.00"))
        self.assertEqual(remaining_installment_amount(insts[0]), _m("4000.00"))
        self.assertEqual(remaining_installment_amount(insts[1]), _m("1000.00"))
        self.assertEqual(remaining_installment_amount(insts[2]), _m("0.00"))
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)

    def test_c_d_baseline_reversal_preserves_identity(self):
        p1, schedule, insts = self._active_with_baseline()
        p2 = self._pay("2000.00")
        reverse_payment(payment=p1, user=self.director, reason="Reverse baseline P1")
        self.assertTrue(
            FeeScheduleBaselinePayment.objects.filter(schedule=schedule, payment=p1).exists()
        )
        self.assertEqual(
            PaymentAllocation.objects.filter(payment=p2, status=PaymentAllocationStatus.ACTIVE).count(),
            1,
        )
        self.assertEqual(net_paid(self.admission), _m("2000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("13000.00"))
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        event = FeeScheduleReviewEvent.objects.get(source_event_key=f"PAY_REV:{p1.pk}")
        self.assertEqual(event.event_type, FeeScheduleReviewEventType.BASELINE_PAYMENT_REVERSED)

    def test_e_f_partial_allocation_reversal(self):
        p1, schedule, insts = self._active_with_baseline()
        # Leave only 4000 scheduled capacity on I1 for clarity via full settle then...
        p2 = self._pay("4500.00")  # 4000 to I1 + 500 to I2
        reverse_payment(payment=p2, user=self.director, reason="Reverse partial")
        self.assertEqual(
            PaymentAllocation.objects.filter(payment=p2, status=PaymentAllocationStatus.REVERSED).count(),
            2,
        )
        self.assertEqual(outstanding_balance(self.admission), _m("10000.00"))

    def test_k_l_m_fee_change_reconciliation(self):
        p1, schedule, insts = self._active_with_baseline()
        req = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("18000.00"),
            reason="Increase for extra module",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, _m("18000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("13000.00"))
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        self.assertTrue(
            FeeScheduleReviewEvent.objects.filter(
                source_fee_change_request=req,
                event_type=FeeScheduleReviewEventType.FEE_INCREASED,
            ).exists()
        )

        req2 = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("12000.00"),
            reason="Decrease after discount",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req2, reviewer=self.admin)
        self.admission.refresh_from_db()
        self.assertEqual(outstanding_balance(self.admission), _m("7000.00"))
        recon = build_reconciliation_summary(self.admission)
        self.assertEqual(recon.excess_scheduled_commitments, _m("2000.00"))

        req3 = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("5000.00"),
            reason="Reduce to paid",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req3, reviewer=self.director)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, _m("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("0.00"))
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        self.assertFalse(pending_fee_base_queryset().filter(pk=self.admission.pk).exists())
        self.assertTrue(review_required_schedule_queryset().filter(pk=self.admission.pk).exists())

    def test_o_p_q_pending_rejected_duplicate_fee_change(self):
        p1, schedule, _ = self._active_with_baseline()
        req = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("16000.00"),
            reason="Pending only",
            user=self.counsellor,
        )
        self.assertEqual(FeeScheduleReviewEvent.objects.count(), 0)
        schedule.refresh_from_db()
        self.assertFalse(schedule.review_required)
        reject_fee_change_request(
            request_obj=req, reviewer=self.director, review_remarks="Not approved"
        )
        self.assertEqual(FeeScheduleReviewEvent.objects.count(), 0)

        req2 = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("16000.00"),
            reason="Approve once",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req2, reviewer=self.director)
        self.assertEqual(FeeScheduleReviewEvent.objects.filter(source_fee_change_request=req2).count(), 1)
        with self.assertRaises(ValidationError):
            approve_fee_change_request(request_obj=req2, reviewer=self.admin)

    def test_s_t_u_v_payment_during_review(self):
        p1, schedule, _ = self._active_with_baseline()
        p2 = self._pay("5000.00")
        reverse_payment(payment=p2, user=self.director, reason="Force review")
        p4 = self._pay("1000.00", key="during-review-1")
        self.assertEqual(PaymentAllocation.objects.filter(payment=p4).count(), 0)
        self.assertTrue(
            FeeScheduleReviewEvent.objects.filter(
                event_type=FeeScheduleReviewEventType.PAYMENT_DURING_REVIEW,
                source_payment=p4,
            ).exists()
        )
        self.assertEqual(
            temporarily_unattributed_payments_qs(admission=self.admission).count(), 1
        )
        again = self._pay("1000.00", key="during-review-1")
        self.assertEqual(again.pk, p4.pk)
        with self.assertRaises(ValidationError):
            self._pay("20000.00")

    def test_x_y_permissions(self):
        self.assertTrue(can_resolve_fee_schedule_review(self.director))
        self.assertTrue(can_resolve_fee_schedule_review(self.admin))
        self.assertFalse(can_resolve_fee_schedule_review(self.counsellor))
        self.assertFalse(can_resolve_fee_schedule_review(self.manager))
        self.assertFalse(can_resolve_fee_schedule_review(self.finance))

    def test_aa_ab_bj_bl_bp_bq_empty_and_revised_prepare(self):
        p1, schedule, _ = self._active_with_baseline()
        reverse_payment(payment=self._pay("5000.00"), user=self.director, reason="rev")
        draft = prepare_review_replacement_schedule(
            admission=self.admission,
            user=self.director,
            installments=[
                {"amount": _m("3000.00"), "due_date": timezone.localdate() + timedelta(days=10)},
                {"amount": _m("2000.00"), "due_date": timezone.localdate() + timedelta(days=20)},
            ],
            revision_reason="Rebuild after reversal",
        )
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.ACTIVE)
        self.assertTrue(schedule.review_required)

        with self.assertRaises(ValidationError):
            prepare_review_replacement_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=[],
                revision_reason="Counsellor attempt",
            )

    def test_bi_bj_bk_bn_bo_empty_zero_outstanding(self):
        p1, schedule, _ = self._active_with_baseline()
        reverse_payment(payment=p1, user=self.director, reason="flag review")
        # Restore full settlement while review remains open.
        self._pay("15000.00")
        self.assertEqual(outstanding_balance(self.admission), _m("0.00"))
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        self.assertTrue(review_required_schedule_queryset().filter(pk=self.admission.pk).exists())
        self.assertFalse(pending_fee_base_queryset().filter(pk=self.admission.pk).exists())

        empty = prepare_review_replacement_schedule(
            admission=self.admission,
            user=self.admin,
            installments=[],
            revision_reason="Empty replacement for fully paid review",
        )
        self.assertEqual(empty.total_scheduled_amount, _m("0.00"))
        self.assertEqual(empty.installments.count(), 0)
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        self.assertEqual(schedule.status, FeeScheduleStatus.ACTIVE)

        with self.assertRaises(ValidationError):
            prepare_review_replacement_schedule(
                admission=self.admission,
                user=self.director,
                installments=[
                    {"amount": _m("100.00"), "due_date": timezone.localdate() + timedelta(days=3)}
                ],
                revision_reason="Positive installment while outstanding zero",
            )

    def test_bf_bg_bh_stale_draft_guards(self):
        p1 = self._pay("5000.00")
        draft = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.DRAFT,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m("5000.00"),
            outstanding_baseline_snapshot=_m("10000.00"),
            total_scheduled_amount=_m("9000.00"),
            draft_basis_max_payment_id=p1.pk,
            draft_basis_max_fee_change_request_id=0,
            draft_basis_max_review_event_id=0,
        )
        _add_installments(draft, self.admin, [("9000.00", 5, 1)])
        self.assertFalse(draft_is_stale(draft))
        reverse_payment(payment=p1, user=self.director, reason="stale by reverse")
        draft.refresh_from_db()
        # No operational schedule — reverse with no ACTIVE schedule skips review flag
        # Re-create paid state for fee-change stale: restore via new payment
        p_new = self._pay("5000.00")
        draft.draft_basis_max_payment_id = p_new.pk
        draft.valid_paid_baseline_snapshot = _m("5000.00")
        draft.outstanding_baseline_snapshot = _m("10000.00")
        draft.agreed_fee_snapshot = _m("15000.00")
        draft.draft_basis_max_fee_change_request_id = 0
        draft.draft_basis_max_review_event_id = 0
        draft.save()
        self.assertFalse(draft_is_stale(draft))
        req = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("16000.00"),
            reason="stale fee",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        self.assertTrue(draft_is_stale(draft))

    def test_identical_final_state_stale_watermarks(self):
        """Fee up/down and payment create/reverse must stale despite matching balances."""
        p1 = self._pay("5000.00")
        draft = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.DRAFT,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m("5000.00"),
            outstanding_baseline_snapshot=_m("10000.00"),
            total_scheduled_amount=_m("9000.00"),
            draft_basis_max_payment_id=p1.pk,
            draft_basis_max_fee_change_request_id=0,
            draft_basis_max_review_event_id=0,
        )
        self.assertFalse(draft_is_stale(draft))

        p2 = self._pay("1000.00")
        self.assertTrue(draft_is_stale(draft))
        reverse_payment(payment=p2, user=self.director, reason="undo new payment")
        self.assertEqual(net_paid(self.admission), _m("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("10000.00"))
        # Payment identity beyond draft max remains — still stale.
        self.assertTrue(draft_is_stale(draft))

        # Fresh draft captures the full payment identity frontier (includes REVERSED p2).
        draft2 = _make_schedule(
            admission=self.admission,
            user=self.admin,
            version=2,
            status=FeeScheduleStatus.DRAFT,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m("5000.00"),
            outstanding_baseline_snapshot=_m("10000.00"),
            total_scheduled_amount=_m("9000.00"),
            draft_basis_max_payment_id=p2.pk,
            draft_basis_max_fee_change_request_id=0,
            draft_basis_max_review_event_id=0,
            revision_reason="fresh draft after payment round-trip",
        )
        self.assertFalse(draft_is_stale(draft2))
        req_up = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("18000.00"),
            reason="temporary increase",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req_up, reviewer=self.director)
        self.assertTrue(draft_is_stale(draft2))
        req_down = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("15000.00"),
            reason="restore original fee",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req_down, reviewer=self.director)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, _m("15000.00"))
        self.assertEqual(net_paid(self.admission), _m("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("10000.00"))
        # Identical final balances — still stale via fee-change watermark.
        self.assertTrue(draft_is_stale(draft2))

    def test_b25a_legacy_null_watermarks_fail_closed(self):
        """Pre-0009 drafts with NULL fee/review watermarks must not appear fresh."""
        p1 = self._pay("5000.00")
        draft = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.DRAFT,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m("5000.00"),
            outstanding_baseline_snapshot=_m("10000.00"),
            total_scheduled_amount=_m("9000.00"),
            draft_basis_max_payment_id=p1.pk,
            draft_basis_max_fee_change_request_id=None,
            draft_basis_max_review_event_id=None,
        )
        self.assertTrue(draft_is_stale(draft))

    def test_b25a_fee_change_frontier_pending_then_approved(self):
        """Pending request created before draft; approval afterward must stale."""
        p1 = self._pay("5000.00")
        pending = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("16000.00"),
            reason="pending before draft",
            user=self.counsellor,
        )
        draft = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.DRAFT,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m("5000.00"),
            outstanding_baseline_snapshot=_m("10000.00"),
            total_scheduled_amount=_m("9000.00"),
            draft_basis_max_payment_id=p1.pk,
            draft_basis_max_fee_change_request_id=0,
            draft_basis_max_review_event_id=0,
        )
        self.assertFalse(draft_is_stale(draft))
        # Rejected must not stale via approved watermark.
        reject_fee_change_request(
            request_obj=pending, reviewer=self.director, review_remarks="not now"
        )
        self.assertFalse(draft_is_stale(draft))
        pending2 = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("16000.00"),
            reason="approve after draft",
            user=self.counsellor,
        )
        self.assertFalse(draft_is_stale(draft))
        approve_fee_change_request(request_obj=pending2, reviewer=self.director)
        self.assertTrue(draft_is_stale(draft))

    def test_an_at_au_overdue_eligibility_and_activation_gate(self):
        p1, schedule, _ = self._active_with_baseline()
        self.assertTrue(confirmed_overdue_schedule_eligible(schedule))
        reverse_payment(payment=self._pay("1000.00"), user=self.director, reason="review")
        schedule.refresh_from_db()
        self.assertFalse(confirmed_overdue_schedule_eligible(schedule))
        self.assertFalse(schedule_activation_is_ready())

    def test_ba_bb_multiple_and_duplicate_events(self):
        p1, schedule, _ = self._active_with_baseline()
        p2 = self._pay("5000.00")
        reverse_payment(payment=p2, user=self.director, reason="First reason original")
        first = FeeScheduleReviewEvent.objects.get(source_event_key=f"PAY_REV:{p2.pk}")
        original_reason = first.reason
        with self.assertRaises(ValidationError):
            reverse_payment(payment=p2, user=self.director, reason="retry again")
        self.assertEqual(
            FeeScheduleReviewEvent.objects.filter(source_event_key=f"PAY_REV:{p2.pk}").count(),
            1,
        )
        first.refresh_from_db()
        self.assertEqual(first.reason, original_reason)
        req = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("16000.00"),
            reason="Second trigger",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        self.assertGreaterEqual(FeeScheduleReviewEvent.objects.filter(schedule=schedule).count(), 2)
        self.assertEqual(
            FeeScheduleReviewEvent.objects.get(source_event_key=f"PAY_REV:{p2.pk}").reason,
            original_reason,
        )


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=True,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=True,
)
class FeeReconciliationReceiptAndE2ETests(TestCase):
    def setUp(self):
        self.admin = make_user(username="e2e_rec_admin", role=User.Role.ADMIN)
        self.director = make_user(username="e2e_rec_dir", role=User.Role.DIRECTOR)
        self.counsellor = make_user(username="e2e_rec_cou", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="e2e_rec_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="E2E Recon", course_code="ER")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="E2E Recon",
            mobile="9876628101",
        )

    def test_end_to_end_reconciliation_and_synthetic_activation(self):
        p1 = record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
        )
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m("5000.00"),
            outstanding_baseline_snapshot=_m("10000.00"),
            total_scheduled_amount=_m("9000.00"),
            activated_at=timezone.now(),
            activated_by=self.admin,
            draft_basis_max_payment_id=p1.pk,
        )
        insts = _add_installments(
            schedule,
            self.admin,
            [("4000.00", 5, 1), ("3000.00", 5, 2), ("2000.00", 20, 3)],
        )
        capture_fee_schedule_baseline_payments(schedule=schedule, user=self.admin)

        p2 = record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.UPI,
            external_reference="UPI-E2E-P2",
            user=self.admin,
            idempotency_key="e2e-p2",
        )
        p3 = record_payment(
            admission=self.admission,
            amount=_m("4500.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
        )
        self.assertEqual(outstanding_balance(self.admission), _m("500.00"))

        reverse_payment(payment=p2, user=self.director, reason="E2E reverse P2")
        p2.refresh_from_db()
        receipt = Receipt.objects.get(payment=p2)
        self.assertEqual(receipt.status, ReceiptStatus.VOID)
        self.assertEqual(receipt.payment_amount_snapshot, _m("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("5500.00"))
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        self.assertEqual(
            PaymentAllocation.objects.filter(payment=p3, status=PaymentAllocationStatus.ACTIVE).count(),
            2,
        )

        p4 = record_payment(
            admission=self.admission,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
        )
        self.assertEqual(PaymentAllocation.objects.filter(payment=p4).count(), 0)
        self.assertEqual(outstanding_balance(self.admission), _m("4500.00"))

        req = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("16000.00"),
            reason="E2E fee increase",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, _m("16000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("5500.00"))
        self.assertEqual(
            FeeScheduleReviewEvent.objects.filter(schedule=schedule).count(),
            3,
        )

        draft = prepare_review_replacement_schedule(
            admission=self.admission,
            user=self.director,
            installments=[
                {"amount": _m("3000.00"), "due_date": timezone.localdate() + timedelta(days=7)},
                {"amount": _m("2000.00"), "due_date": timezone.localdate() + timedelta(days=14)},
            ],
            revision_reason="E2E replacement",
        )
        draft_agreed = draft.agreed_fee_snapshot
        self.assertIsNone(draft.activation_agreed_fee_snapshot)
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)

        activated = execute_schedule_activation_transaction(
            schedule=draft,
            user=self.director,
            resolution_remarks="Synthetic activation OK",
            allow_synthetic_verification=True,
        )
        activated.refresh_from_db()
        self.assertEqual(activated.status, FeeScheduleStatus.ACTIVE)
        self.assertEqual(activated.agreed_fee_snapshot, draft_agreed)
        self.assertEqual(activated.activation_agreed_fee_snapshot, _m("16000.00"))
        self.assertEqual(activated.activation_valid_paid_baseline_snapshot, _m("10500.00"))
        self.assertEqual(activated.activation_outstanding_baseline_snapshot, _m("5500.00"))
        baseline_ids = set(
            FeeScheduleBaselinePayment.objects.filter(schedule=activated).values_list(
                "payment_id", flat=True
            )
        )
        self.assertEqual(baseline_ids, {p1.pk, p3.pk, p4.pk})
        self.assertNotIn(p2.pk, baseline_ids)
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.SUPERSEDED)
        self.assertFalse(schedule.review_required)
        self.assertTrue(
            FeeScheduleReviewEvent.objects.filter(
                schedule=schedule, status=FeeScheduleReviewEventStatus.RESOLVED
            ).exists()
        )
        self.assertFalse(schedule_activation_is_ready())

    def test_ak_activation_rollback(self):
        p1 = record_payment(
            admission=self.admission, amount=_m("15000.00"), mode=PaymentMode.CASH, user=self.admin
        )
        active = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m("15000.00"),
            outstanding_baseline_snapshot=_m("0.00"),
            total_scheduled_amount=_m("0.00"),
            review_required=True,
            review_reason="seed",
            review_flagged_at=timezone.now(),
            activated_at=timezone.now(),
            activated_by=self.admin,
            draft_basis_max_payment_id=p1.pk,
        )
        capture_fee_schedule_baseline_payments(schedule=active, user=self.admin)
        FeeScheduleReviewEvent.objects.create(
            schedule=active,
            admission=self.admission,
            event_type=FeeScheduleReviewEventType.FEE_DECREASED,
            status=FeeScheduleReviewEventStatus.OPEN,
            triggered_by=self.admin,
            triggered_at=timezone.now(),
            reason="seed event",
            source_event_key="seed-event-1",
        )
        draft = prepare_review_replacement_schedule(
            admission=self.admission,
            user=self.admin,
            installments=[],
            revision_reason="Empty for rollback test",
        )
        with mock.patch(
            "apps.finance.fee_allocation.capture_fee_schedule_baseline_payments",
            side_effect=RuntimeError("baseline boom"),
        ):
            with self.assertRaises(RuntimeError):
                execute_schedule_activation_transaction(
                    schedule=draft,
                    user=self.admin,
                    allow_synthetic_verification=True,
                )
        draft.refresh_from_db()
        active.refresh_from_db()
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)
        self.assertEqual(active.status, FeeScheduleStatus.ACTIVE)
        self.assertTrue(active.review_required)
        self.assertFalse(
            FeeScheduleBaselinePayment.objects.filter(schedule=draft).exists()
        )

    def test_al_reversal_rollback_on_review_failure(self):
        p1 = record_payment(
            admission=self.admission, amount=_m("5000.00"), mode=PaymentMode.CASH, user=self.admin
        )
        schedule = _make_schedule(
            admission=self.admission,
            user=self.admin,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m("5000.00"),
            outstanding_baseline_snapshot=_m("10000.00"),
            total_scheduled_amount=_m("9000.00"),
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        _add_installments(schedule, self.admin, [("9000.00", 5, 1)])
        capture_fee_schedule_baseline_payments(schedule=schedule, user=self.admin)
        p2 = record_payment(
            admission=self.admission, amount=_m("1000.00"), mode=PaymentMode.CASH, user=self.admin
        )
        with mock.patch(
            "apps.finance.fee_reconciliation.record_review_event",
            side_effect=RuntimeError("review boom"),
        ):
            with self.assertRaises(ValidationError):
                reverse_payment(payment=p2, user=self.director, reason="should roll back")
        p2.refresh_from_db()
        self.assertEqual(p2.status, PaymentStatus.POSTED)
        self.assertEqual(
            PaymentAllocation.objects.filter(
                payment=p2, status=PaymentAllocationStatus.ACTIVE
            ).count(),
            1,
        )


class FeeReconciliationPermissionViewTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="view_rec_admin", role=User.Role.ADMIN)
        self.counsellor = make_user(username="view_rec_cou", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="view_rec_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="View Recon", course_code="VR")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="View Recon",
            mobile="9876628201",
        )

    def test_y_unauthorized_review_views(self):
        url = reverse("fee_schedule_review_detail", kwargs={"admission_pk": self.admission.pk})
        self.client.force_login(self.counsellor)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(url).status_code, 403)


class FeeReconciliationMigrationSmokeTests(TransactionTestCase):
    def test_by_tables_usable(self):
        from django.db import connection

        names = {t.lower() for t in connection.introspection.table_names()}
        self.assertIn("finance_feeschedulereviewevent", names)
        self.assertEqual(FeeScheduleReviewEvent.objects.count(), 0)
