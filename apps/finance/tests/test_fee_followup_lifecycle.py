"""P017-B3.4 fee follow-up closure and reopen lifecycle services."""

import uuid
from datetime import date
from decimal import Decimal
from unittest import mock

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followup_interactions import (
    get_current_payment_promise,
    latest_interaction_id,
    record_fee_followup_interaction,
)
from apps.finance.fee_followup_lifecycle import (
    approve_fee_followup_closure,
    payment_reversal_source_identity,
    reject_fee_followup_closure,
    request_fee_followup_closure,
    resolve_reopened_outstanding_review_existing_followup,
    resolve_reopened_outstanding_review_new_followup,
    resolve_reopened_outstanding_review_without_followup,
    withdraw_fee_followup_closure_request,
)
from apps.finance.fee_followups import create_fee_followup, latest_assignment_history_id
from apps.finance.models import (
    FeeFollowUp,
    FeeFollowUpClosureRequest,
    FeeFollowUpPaymentPromise,
    FeeFollowUpReopenReview,
    Payment,
)
from apps.finance.services import (
    approve_fee_change_request,
    create_fee_change_request,
    net_paid,
    outstanding_balance,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpClosureType,
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPaymentPromiseLifecycle,
    FeeFollowUpPriority,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpReopenResolutionType,
    FeeFollowUpStatus,
    PaymentMode,
)


def _m(v) -> Decimal:
    return Decimal(v)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeFollowUpLifecycleTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b34_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b34_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b34_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b34_cou", role=User.Role.COUNSELLOR)
        self.course = make_course(name="B34 Course", course_code="B4")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Lifecycle Student",
            mobile="9876623401",
        )
        record_payment(
            admission=self.admission,
            amount=_m("10000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b34-pay-1",
        )
        self.follow_up = create_fee_followup(
            admission=self.admission,
            actor=self.manager,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 12),
        )

    def test_manual_closure_approval_with_positive_outstanding(self):
        req = request_fee_followup_closure(
            follow_up=self.follow_up,
            actor=self.counsellor,
            reason="Student shifted abroad; stop active follow-up.",
        )
        closed = approve_fee_followup_closure(
            closure_request=req,
            actor=self.manager,
        )
        req.refresh_from_db()
        closed.refresh_from_db()
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.APPROVED)
        self.assertEqual(closed.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(closed.closure_type, FeeFollowUpClosureType.MANUAL_APPROVED)
        self.assertEqual(closed.outstanding_at_closure, _m("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("5000.00"))
        self.assertEqual(closed.closed_by_id, self.manager.pk)

    def test_self_approval_rejected(self):
        req = request_fee_followup_closure(
            follow_up=self.follow_up,
            actor=self.manager,
            reason="Manager requests closure for workload reasons.",
        )
        with self.assertRaises(ValidationError):
            approve_fee_followup_closure(closure_request=req, actor=self.manager)

    def test_reject_own_request_rejected_withdraw_instead(self):
        req = request_fee_followup_closure(
            follow_up=self.follow_up,
            actor=self.counsellor,
            reason="Need closure while away.",
        )
        with self.assertRaises(ValidationError):
            reject_fee_followup_closure(
                closure_request=req,
                actor=self.counsellor,
                decision_reason="Changed mind",
            )
        withdrawn = withdraw_fee_followup_closure_request(
            closure_request=req,
            actor=self.counsellor,
            withdrawal_reason="Situation changed; continue collection.",
        )
        self.assertEqual(withdrawn.status, FeeFollowUpClosureRequestStatus.WITHDRAWN)
        self.follow_up.refresh_from_db()
        self.assertEqual(self.follow_up.status, FeeFollowUpStatus.OPEN)

    def test_automatic_settlement_closes_and_supersedes_pending_request(self):
        req = request_fee_followup_closure(
            follow_up=self.follow_up,
            actor=self.counsellor,
            reason="Pending while collecting final installment.",
        )
        record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b34-pay-final",
        )
        self.follow_up.refresh_from_db()
        req.refresh_from_db()
        self.assertEqual(self.follow_up.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(
            self.follow_up.closure_type, FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT
        )
        self.assertEqual(self.follow_up.outstanding_at_closure, _m("0.00"))
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT)

    def test_reversal_after_settlement_creates_reopen_review(self):
        record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b34-pay-close",
        )
        self.follow_up.refresh_from_db()
        self.assertEqual(self.follow_up.status, FeeFollowUpStatus.CLOSED)
        payment = self.admission.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Wrong amount posted.")
        review = FeeFollowUpReopenReview.objects.get(admission=self.admission)
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.PENDING)
        self.assertEqual(review.outstanding_before_snapshot, _m("0.00"))
        self.assertEqual(review.outstanding_after_snapshot, _m("5000.00"))

    def test_fee_increase_after_settlement_creates_review(self):
        record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b34-pay-settle",
        )
        fcr = create_fee_change_request(
            admission=self.admission,
            proposed_agreed_fee=_m("18000.00"),
            reason="Added certification module fee.",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=fcr, reviewer=self.director)
        review = FeeFollowUpReopenReview.objects.get(admission=self.admission)
        self.assertEqual(review.outstanding_after_snapshot, _m("3000.00"))
        self.assertTrue(
            FeeFollowUpReopenReview.objects.filter(admission=self.admission).count(),
            1,
        )

    def test_evaluate_settlement_resolves_pending_reopen_review(self):
        record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b34-cycle-1",
        )
        payment = self.admission.payments.order_by("-id").first()
        reverse_payment(
            payment=payment,
            user=self.director,
            reason="Reversal for reopen cycle test.",
        )
        review = FeeFollowUpReopenReview.objects.get(admission=self.admission)
        record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b34-cycle-2",
        )
        review.refresh_from_db()
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.RESOLVED)
        self.assertEqual(
            review.resolution_type, FeeFollowUpReopenResolutionType.AUTOMATICALLY_SETTLED
        )

    def test_settlement_without_open_followup_still_resolves_reopen_review(self):
        record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b34-no-open-resolve",
        )
        payment = self.admission.payments.order_by("-id").first()
        reverse_payment(
            payment=payment,
            user=self.director,
            reason="Reverse to leave review pending without open follow-up.",
        )
        review = FeeFollowUpReopenReview.objects.get(admission=self.admission)
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.PENDING)
        self.assertFalse(
            FeeFollowUp.objects.filter(
                admission=self.admission, status=FeeFollowUpStatus.OPEN
            ).exists()
        )
        record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b34-no-open-resolve-pay",
        )
        review.refresh_from_db()
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.RESOLVED)


BUSINESS_DATE = date(2026, 12, 4)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeFollowUpLifecycleE2ETests(TestCase):
    """E2E scenarios A–N (P017-B3.4)."""

    def setUp(self):
        self.admin = make_user(username="b34e_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b34e_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b34e_mgr", role=User.Role.MANAGER)
        self.manager_b = make_user(username="b34e_mgr2", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b34e_cou", role=User.Role.COUNSELLOR)
        self.course = make_course(name="B34E Course", course_code="BE")
        self._mobile = 9876640000

    def _mobile_next(self):
        self._mobile += 1
        return str(self._mobile)

    def _adm(self, *, agreed="15000.00", paid="10000.00", name="E2E Student"):
        adm = make_admission(
            course=self.course,
            agreed_fee=agreed,
            user=self.manager,
            student_name=name,
            mobile=self._mobile_next(),
        )
        if Decimal(paid) > 0:
            record_payment(
                admission=adm,
                amount=_m(paid),
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"b34e-{uuid.uuid4().hex[:10]}",
            )
        return adm

    def _fu(self, adm, owner=None):
        return create_fee_followup(
            admission=adm,
            actor=self.manager,
            assigned_to=owner or self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 12),
            business_date=BUSINESS_DATE,
        )

    def _record_promise(self, fu, *, amount=None):
        record_fee_followup_interaction(
            follow_up=fu,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.WHATSAPP,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Promise for E2E settlement.",
            next_follow_up_date=date(2026, 12, 13),
            promised_payment_date=date(2026, 12, 13),
            promised_payment_amount=_m(amount) if amount else None,
            business_date=BUSINESS_DATE,
            idempotency_key=uuid.uuid4().hex,
            expected_assignment_history_id=latest_assignment_history_id(fu),
            expected_latest_interaction_id=latest_interaction_id(fu),
        )

    def _promise_recorded(self, fu, amount="5000.00"):
        self._record_promise(fu, amount=amount)
        return FeeFollowUpPaymentPromise.objects.get(
            follow_up=fu,
            lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT,
        )

    def _open_then_settle_reverse(self, adm):
        fu = self._fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-rv-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="E2E reversal.")
        return fu

    def test_e2e_a_manual_closure_request(self):
        adm = self._adm(paid="10000.00")
        fu = self._fu(adm)
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Student shifted abroad; stop active follow-up.",
        )
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        record_fee_followup_interaction(
            follow_up=fu,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.PHONE,
            outcome=FeeFollowUpInteractionOutcome.CONTACTED,
            remarks="Follow-up call while closure pending.",
            next_follow_up_date=date(2026, 12, 12),
            business_date=BUSINESS_DATE,
            idempotency_key=uuid.uuid4().hex,
            expected_assignment_history_id=latest_assignment_history_id(fu),
            expected_latest_interaction_id=latest_interaction_id(fu),
        )
        req.refresh_from_db()
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

    def test_e2e_b_approval_positive_outstanding_new_followup(self):
        adm = self._adm(paid="10000.00")
        fu = self._fu(adm)
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Manual closure with outstanding noted.",
        )
        closed = approve_fee_followup_closure(closure_request=req, actor=self.manager)
        self.assertEqual(closed.outstanding_at_closure, _m("5000.00"))
        self.assertEqual(outstanding_balance(adm), _m("5000.00"))
        self.assertIsNone(get_current_payment_promise(closed))
        fu2 = create_fee_followup(
            admission=adm,
            actor=self.counsellor,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=date(2026, 12, 15),
            business_date=BUSINESS_DATE,
        )
        self.assertNotEqual(fu2.follow_up_number, closed.follow_up_number)
        closed.refresh_from_db()
        self.assertEqual(closed.status, FeeFollowUpStatus.CLOSED)

    def test_e2e_c_self_approval_reject_withdraw(self):
        adm = self._adm()
        fu = self._fu(adm)
        req_a = request_fee_followup_closure(
            follow_up=fu,
            actor=self.manager,
            reason="Manager workload closure request.",
        )
        with self.assertRaises(ValidationError):
            approve_fee_followup_closure(closure_request=req_a, actor=self.manager)
        withdraw_fee_followup_closure_request(
            closure_request=req_a,
            actor=self.manager,
            withdrawal_reason="Wait for another manager to decide.",
        )
        rejected_req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Counsellor closure path.",
        )
        reject_fee_followup_closure(
            closure_request=rejected_req,
            actor=self.manager_b,
            decision_reason="Continue in-person collection.",
        )
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        withdraw_req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Withdraw after rejection cycle.",
        )
        withdrawn = withdraw_fee_followup_closure_request(
            closure_request=withdraw_req,
            actor=self.counsellor,
            withdrawal_reason="Student agreed to pay next week.",
        )
        self.assertEqual(withdrawn.status, FeeFollowUpClosureRequestStatus.WITHDRAWN)

    def test_e2e_d_automatic_settlement_supersedes_pending(self):
        adm = self._adm(agreed="15000.00", paid="12000.00")
        fu = self._fu(adm)
        self._record_promise(fu, amount="3000.00")
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Pending while collecting final installment.",
        )
        record_payment(
            admission=adm,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-part-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        req.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)
        pay = record_payment(
            admission=adm,
            amount=_m("2000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-final-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        req.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(fu.closure_type, FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT)
        self.assertEqual(fu.outstanding_at_closure, _m("0.00"))
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT)
        self.assertEqual(req.supersession_source_event_identity, f"PAY:{pay.pk}")
        self.assertIsNone(fu.closed_by_id)

    def test_e2e_e_reversal_after_settlement(self):
        adm = self._adm(agreed="15000.00", paid="12000.00")
        fu = self._fu(adm)
        record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-e-pay-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        snap = fu.outstanding_at_closure
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Wrong amount posted.")
        fu.refresh_from_db()
        self.assertEqual(fu.outstanding_at_closure, snap)
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        identity = payment_reversal_source_identity(payment.pk)
        self.assertEqual(
            FeeFollowUpReopenReview.objects.filter(source_event_identity=identity).count(),
            1,
        )
        self.assertEqual(review.outstanding_after_snapshot, _m("3000.00"))

    def test_e2e_f_resolve_new_followup_idempotent(self):
        adm = self._adm(paid="10000.00")
        fu = self._open_then_settle_reverse(adm)
        review = FeeFollowUpReopenReview.objects.filter(
            admission=adm,
            status=FeeFollowUpReopenReviewStatus.PENDING,
        ).get()
        resolved, fu2 = resolve_reopened_outstanding_review_new_followup(
            review=review,
            actor=self.manager,
            resolution_reason="Create new collection task after reversal.",
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 14),
            idempotency_key="e2e-f-key",
        )
        self.assertEqual(
            resolved.resolution_type,
            FeeFollowUpReopenResolutionType.NEW_FOLLOWUP_CREATED,
        )
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(fu2.status, FeeFollowUpStatus.OPEN)
        review.refresh_from_db()
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.RESOLVED)
        self.assertEqual(FeeFollowUp.objects.filter(admission=adm, status=FeeFollowUpStatus.OPEN).count(), 1)
        with self.assertRaises(ValidationError):
            resolve_reopened_outstanding_review_new_followup(
                review=review,
                actor=self.manager,
                resolution_reason="Duplicate resolution must be rejected.",
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=date(2026, 12, 15),
                idempotency_key="e2e-f-dup",
            )

    def test_e2e_g_acknowledge_existing_open_followup(self):
        adm = self._adm(paid="10000.00")
        fu = self._open_then_settle_reverse(adm)
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        existing = self._fu(adm)
        resolve_reopened_outstanding_review_existing_followup(
            review=review,
            actor=self.manager,
            resolution_reason="Acknowledge counsellor follow-up already open.",
            existing_follow_up=existing,
        )
        existing.refresh_from_db()
        review.refresh_from_db()
        self.assertEqual(existing.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(
            review.resolution_type,
            FeeFollowUpReopenResolutionType.EXISTING_OPEN_FOLLOWUP_ACKNOWLEDGED,
        )
        self.assertEqual(review.replacement_follow_up_id, existing.pk)
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)

    def test_e2e_h_resolve_without_followup(self):
        adm = self._adm(paid="10000.00")
        self._open_then_settle_reverse(adm)
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        with self.assertRaises(ValidationError):
            resolve_reopened_outstanding_review_without_followup(
                review=review,
                actor=self.director,
                resolution_reason="",
            )
        resolved = resolve_reopened_outstanding_review_without_followup(
            review=review,
            actor=self.director,
            resolution_reason="Management accepts exposure without new task.",
        )
        self.assertEqual(
            resolved.resolution_type,
            FeeFollowUpReopenResolutionType.RESOLVED_WITHOUT_FOLLOWUP,
        )
        self.assertEqual(outstanding_balance(adm), _m("5000.00"))

    def test_e2e_i_automatic_review_settlement_no_open_fu(self):
        adm = self._adm(paid="12000.00")
        fu = self._fu(adm)
        record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-i1-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Leave review pending.")
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.PENDING)
        record_payment(
            admission=adm,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-i2-{uuid.uuid4().hex[:8]}",
        )
        review.refresh_from_db()
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.PENDING)
        record_payment(
            admission=adm,
            amount=_m("2000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-i3-{uuid.uuid4().hex[:8]}",
        )
        review.refresh_from_db()
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.RESOLVED)
        self.assertIsNone(review.resolved_by_id)

    def test_e2e_j_fee_reduction_settlement(self):
        adm = self._adm(agreed="15000.00", paid="10000.00")
        fu = self._fu(adm)
        promise = self._promise_recorded(fu)
        fcr = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("10000.00"),
            reason="Approved fee reduction settles outstanding.",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=fcr, reviewer=self.director)
        fu.refresh_from_db()
        promise.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(fu.closure_source_event_identity, f"FEE_CHG:{fcr.pk}")
        self.assertEqual(
            promise.lifecycle_status,
            FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE,
        )

    def test_e2e_k_fee_increase_after_settlement(self):
        adm = self._adm(agreed="15000.00", paid="10000.00")
        fu = self._fu(adm)
        fcr_down = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("10000.00"),
            reason="Reduce to settle.",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=fcr_down, reviewer=self.director)
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        fcr_up = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("13000.00"),
            reason="Add certification module fee.",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=fcr_up, reviewer=self.director)
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        self.assertEqual(review.outstanding_after_snapshot, _m("3000.00"))
        fcr_up2 = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("14000.00"),
            reason="Second increase while outstanding positive.",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=fcr_up2, reviewer=self.director)
        self.assertEqual(FeeFollowUpReopenReview.objects.filter(admission=adm).count(), 1)

    def test_e2e_l_repeated_settlement_cycles(self):
        adm = self._adm(paid="10000.00")
        fu = self._fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-l1-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        p1 = adm.payments.order_by("-id").first()
        reverse_payment(payment=p1, user=self.director, reason="Cycle one reopen.")
        r1 = FeeFollowUpReopenReview.objects.get(admission=adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-l2-{uuid.uuid4().hex[:8]}",
        )
        r1.refresh_from_db()
        self.assertEqual(r1.status, FeeFollowUpReopenReviewStatus.RESOLVED)
        p2 = adm.payments.order_by("-id").first()
        reverse_payment(payment=p2, user=self.director, reason="Cycle two reopen.")
        self.assertEqual(FeeFollowUpReopenReview.objects.filter(admission=adm).count(), 2)

    def test_e2e_m_promise_closure_history_immutable(self):
        adm = self._adm(agreed="15000.00", paid="7000.00")
        fu = self._fu(adm)
        promise = self._promise_recorded(fu, amount="5000.00")
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Close with partial promise fulfillment evidence.",
        )
        closed = approve_fee_followup_closure(closure_request=req, actor=self.manager)
        self.assertEqual(closed.outstanding_at_closure, _m("8000.00"))
        promise.refresh_from_db()
        promised_amt = promise.promised_payment_amount
        closure_snap = promise.closure_eligible_paid_snapshot
        record_payment(
            admission=adm,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34e-m-{uuid.uuid4().hex[:8]}",
        )
        promise.refresh_from_db()
        closed.refresh_from_db()
        self.assertEqual(promise.promised_payment_amount, promised_amt)
        self.assertEqual(promise.closure_eligible_paid_snapshot, closure_snap)
        self.assertEqual(closed.outstanding_at_closure, _m("8000.00"))

    def test_e2e_n_transaction_rollback_on_closure_failure(self):
        adm = self._adm(agreed="15000.00", paid="14000.00")
        fu = self._fu(adm)
        pays_before = Payment.objects.filter(admission=adm).count()
        with mock.patch(
            "apps.finance.fee_followup_lifecycle._close_follow_up_row",
            side_effect=RuntimeError("Injected closure failure"),
        ):
            with self.assertRaises(ValidationError):
                record_payment(
                    admission=adm,
                    amount=_m("1000.00"),
                    mode=PaymentMode.CASH,
                    user=self.admin,
                    idempotency_key=f"b34e-n-{uuid.uuid4().hex[:8]}",
                )
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(Payment.objects.filter(admission=adm).count(), pays_before)

    def test_b34a_mandatory_financial_chain_a_to_i(self):
        """B3.4A §11 mandatory chain: request → partial → settle → reverse → resolve → reseettle."""
        adm = self._adm(agreed="15000.00", paid="5000.00", name="B34A Chain Student")
        self.assertEqual(outstanding_balance(adm), _m("10000.00"))

        fu1 = self._fu(adm)
        promise = self._promise_recorded(fu1, amount="5000.00")
        req = request_fee_followup_closure(
            follow_up=fu1,
            actor=self.counsellor,
            reason="B34A mandatory chain closure request.",
        )
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

        pay_partial = record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34a-partial-{uuid.uuid4().hex[:8]}",
        )
        adm.refresh_from_db()
        fu1.refresh_from_db()
        req.refresh_from_db()
        self.assertEqual(outstanding_balance(adm), _m("7000.00"))
        self.assertEqual(fu1.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

        pay_final = record_payment(
            admission=adm,
            amount=_m("7000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34a-final-{uuid.uuid4().hex[:8]}",
        )
        adm.refresh_from_db()
        fu1.refresh_from_db()
        req.refresh_from_db()
        promise.refresh_from_db()
        self.assertEqual(outstanding_balance(adm), _m("0.00"))
        self.assertEqual(fu1.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(fu1.closure_type, FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT)
        self.assertEqual(fu1.outstanding_at_closure, _m("0.00"))
        self.assertEqual(fu1.agreed_fee_at_closure, _m("15000.00"))
        self.assertEqual(fu1.valid_paid_at_closure, _m("15000.00"))
        self.assertTrue((fu1.closure_source_event_identity or "").startswith("PAY:"))
        self.assertEqual(fu1.closure_financial_actor_id, self.admin.pk)
        self.assertIsNone(fu1.closed_by_id)
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT)
        self.assertEqual(
            req.supersession_source_event_identity,
            fu1.closure_source_event_identity,
        )
        self.assertEqual(
            promise.lifecycle_status,
            FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE,
        )
        closed_snapshots = (
            fu1.agreed_fee_at_closure,
            fu1.valid_paid_at_closure,
            fu1.outstanding_at_closure,
            fu1.closure_source_event_identity,
        )

        reverse_payment(
            payment=pay_partial,
            user=self.director,
            reason="B34A mandatory chain reverse partial payment.",
        )
        adm.refresh_from_db()
        fu1.refresh_from_db()
        self.assertEqual(outstanding_balance(adm), _m("3000.00"))
        self.assertEqual(fu1.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(
            (
                fu1.agreed_fee_at_closure,
                fu1.valid_paid_at_closure,
                fu1.outstanding_at_closure,
                fu1.closure_source_event_identity,
            ),
            closed_snapshots,
        )
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.PENDING)
        self.assertEqual(review.previous_closed_follow_up_id, fu1.pk)
        self.assertEqual(review.outstanding_before_snapshot, _m("0.00"))
        self.assertEqual(review.outstanding_after_snapshot, _m("3000.00"))
        self.assertEqual(
            review.source_event_identity,
            payment_reversal_source_identity(pay_partial.pk),
        )

        fu1_number = fu1.follow_up_number
        resolved, fu2 = resolve_reopened_outstanding_review_new_followup(
            review=review,
            actor=self.manager,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=date(2026, 12, 20),
            resolution_reason="Create replacement follow-up after reopened outstanding.",
        )
        self.assertIsNotNone(fu2)
        self.assertEqual(fu2.status, FeeFollowUpStatus.OPEN)
        self.assertNotEqual(fu2.follow_up_number, fu1_number)
        fu1.refresh_from_db()
        self.assertEqual(fu1.follow_up_number, fu1_number)
        self.assertEqual(fu1.status, FeeFollowUpStatus.CLOSED)

        record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34a-reseettle-{uuid.uuid4().hex[:8]}",
        )
        adm.refresh_from_db()
        fu2.refresh_from_db()
        review.refresh_from_db()
        fu1.refresh_from_db()
        self.assertEqual(outstanding_balance(adm), _m("0.00"))
        self.assertEqual(fu2.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(fu2.closure_type, FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT)
        self.assertEqual(fu1.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(
            (
                fu1.agreed_fee_at_closure,
                fu1.valid_paid_at_closure,
                fu1.outstanding_at_closure,
                fu1.closure_source_event_identity,
            ),
            closed_snapshots,
        )
        # Original review remains historically resolved via new follow-up path.
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.RESOLVED)
        self.assertEqual(
            review.resolution_type,
            FeeFollowUpReopenResolutionType.NEW_FOLLOWUP_CREATED,
        )
        self.assertEqual(review.replacement_follow_up_id, fu2.pk)
        # Final payment must exist and not invent payments beyond the chain.
        self.assertEqual(net_paid(adm), _m("15000.00"))
        self.assertTrue(Payment.objects.filter(pk=pay_final.pk).exists())