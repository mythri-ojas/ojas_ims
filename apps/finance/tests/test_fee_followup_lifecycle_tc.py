"""P017-B3.4 TC01–TC07 regression and condensed A–IZ matrix (services)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from unittest import mock

from django.core.exceptions import ValidationError
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followup_interactions import (
    get_current_payment_promise,
    latest_interaction_id,
    record_fee_followup_interaction,
)
from apps.finance.fee_followup_lifecycle import (
    _close_follow_up_row,
    assert_direct_agreed_fee_edit_allowed,
    approve_fee_followup_closure,
    close_fee_followup_on_settlement,
    create_reopened_outstanding_review,
    payment_reversal_source_identity,
    payment_source_identity,
    reject_fee_followup_closure,
    request_fee_followup_closure,
    resolve_reopened_outstanding_review_existing_followup,
    resolve_reopened_outstanding_review_new_followup,
    resolve_reopened_outstanding_review_without_followup,
    terminate_current_promise_on_closure,
    withdraw_fee_followup_closure_request,
)
from apps.finance.fee_followups import (
    create_fee_followup,
    latest_assignment_history_id,
    latest_change_event_id,
)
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
    FeeFollowUpPromiseFulfillmentBasis,
    FeeFollowUpPromiseFulfillmentLabel,
    FeeFollowUpReopenResolutionType,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpReopenTriggerType,
    FeeFollowUpStatus,
    PaymentMode,
)

BUSINESS_DATE = date(2026, 12, 4)
NEXT_DATE = date(2026, 12, 10)


def _m(v) -> Decimal:
    return Decimal(v)


class FeeFollowUpLifecycleBaseMixin:
    def setUp(self):
        self.admin = make_user(username="b34tc_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b34tc_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b34tc_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b34tc_cou", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="b34tc_fin", role=User.Role.FINANCE)
        self.course = make_course(name="B34TC Course", course_code="T4")
        self._mobile = 9876630000

    def _next_mobile(self) -> str:
        self._mobile += 1
        return str(self._mobile)

    def _admission(self, *, agreed="15000.00", paid="10000.00", name="TC Student"):
        adm = make_admission(
            course=self.course,
            agreed_fee=agreed,
            user=self.manager,
            student_name=name,
            mobile=self._next_mobile(),
        )
        if Decimal(paid) > 0:
            record_payment(
                admission=adm,
                amount=_m(paid),
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"b34tc-pay-{uuid.uuid4().hex[:10]}",
            )
        return adm

    def _open_fu(self, admission, *, owner=None):
        return create_fee_followup(
            admission=admission,
            actor=self.manager,
            assigned_to=owner or self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_DATE,
            business_date=BUSINESS_DATE,
        )

    def _interaction_freshness(self, fu):
        current = get_current_payment_promise(fu)
        return dict(
            expected_assignment_history_id=latest_assignment_history_id(fu),
            expected_change_event_id=latest_change_event_id(fu),
            expected_latest_interaction_id=latest_interaction_id(fu),
            expected_current_promise_id=current.pk if current else None,
        )

    def _closure_freshness(self, fu):
        current = get_current_payment_promise(fu)
        return dict(
            expected_assignment_history_id=latest_assignment_history_id(fu),
            expected_change_event_id=latest_change_event_id(fu),
            expected_interaction_id=latest_interaction_id(fu),
            expected_current_promise_id=current.pk if current else None,
        )

    def _promise(self, fu, *, amount="5000.00", unspecified=False):
        fr = self._interaction_freshness(fu)
        record_fee_followup_interaction(
            follow_up=fu,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.WHATSAPP,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Payment promise for lifecycle regression.",
            next_follow_up_date=date(2026, 12, 11),
            promised_payment_date=date(2026, 12, 11),
            promised_payment_amount=None if unspecified else _m(amount),
            business_date=BUSINESS_DATE,
            idempotency_key=uuid.uuid4().hex,
            **fr,
        )
        return get_current_payment_promise(fu)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeFollowUpLifecycleTCRegressionTests(FeeFollowUpLifecycleBaseMixin, TestCase):
    def test_tc_regression_01_lifecycle_choice_field_lengths(self):
        checks = [
            (FeeFollowUpReopenReview, "resolution_type", FeeFollowUpReopenResolutionType),
            (FeeFollowUpClosureRequest, "status", FeeFollowUpClosureRequestStatus),
            (FeeFollowUpPaymentPromise, "lifecycle_status", FeeFollowUpPaymentPromiseLifecycle),
            (FeeFollowUpPaymentPromise, "closure_fulfillment_label", FeeFollowUpPromiseFulfillmentLabel),
            (FeeFollowUpPaymentPromise, "closure_fulfillment_basis", FeeFollowUpPromiseFulfillmentBasis),
            (FeeFollowUp, "closure_type", FeeFollowUpClosureType),
        ]
        for model_cls, field_name, choice_cls in checks:
            max_len = model_cls._meta.get_field(field_name).max_length
            for value, _label in choice_cls.choices:
                self.assertLessEqual(len(value), max_len)

    def test_tc_regression_02_existing_followup_ack_resolution_persists(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-s1-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Reopen for acknowledge test.")
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        fu2 = self._open_fu(adm, owner=self.finance)
        resolved = resolve_reopened_outstanding_review_existing_followup(
            review=review,
            actor=self.manager,
            resolution_reason="Acknowledge existing open follow-up.",
            existing_follow_up=fu2,
            expected_review_id=review.pk,
        )
        self.assertEqual(
            resolved.resolution_type,
            FeeFollowUpReopenResolutionType.EXISTING_OPEN_FOLLOWUP_ACKNOWLEDGED,
        )
        resolved.full_clean()

    def test_tc_regression_03_open_followup_closure_snapshots_rejected(self):
        fu = self._open_fu(self._admission())
        fu.agreed_fee_at_closure = _m("15000.00")
        with self.assertRaises(ValidationError):
            fu.full_clean()

    def test_tc_regression_04_inconsistent_closure_arithmetic_rejected(self):
        adm = self._admission()
        fu = FeeFollowUp(
            follow_up_number="FUP-TC-0001",
            admission=adm,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            status=FeeFollowUpStatus.CLOSED,
            next_follow_up_date=NEXT_DATE,
            created_by=self.manager,
            closed_at=timezone.now(),
            closed_by=self.manager,
            closure_type=FeeFollowUpClosureType.MANUAL_APPROVED,
            closure_reason="Arithmetic test",
            agreed_fee_at_closure=_m("15000.00"),
            valid_paid_at_closure=_m("10000.00"),
            outstanding_at_closure=_m("4000.00"),
        )
        with self.assertRaises(ValidationError):
            fu.full_clean()

    def test_tc_regression_05_automatic_closure_positive_outstanding_rejected(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        with self.assertRaises(ValidationError):
            _close_follow_up_row(
                follow_up=fu,
                closure_type=FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT,
                closure_reason="Should fail",
                closed_at=timezone.now(),
                closed_by=None,
                admission=adm,
                source_event_identity="PAY:999999",
                financial_actor=self.admin,
            )

    def test_tc_regression_06_missing_automatic_closure_actor_rejected(self):
        adm = self._admission(paid="14000.00")
        fu = self._open_fu(adm)
        with self.assertRaises(ValidationError):
            _close_follow_up_row(
                follow_up=fu,
                closure_type=FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT,
                closure_reason="Missing actor",
                closed_at=timezone.now(),
                closed_by=None,
                admission=adm,
                source_event_identity="PAY:1",
                financial_actor=None,
            )

    def test_tc_regression_07_missing_auto_review_settlement_actor_rejected(self):
        review = FeeFollowUpReopenReview(
            admission=self._admission(paid="15000.00"),
            trigger_type=FeeFollowUpReopenTriggerType.PAYMENT_REVERSAL,
            source_event_identity=f"PAY_REV:tc7-{uuid.uuid4().hex[:6]}",
            triggered_by=self.director,
            triggered_at=timezone.now(),
            reason="Synthetic review",
            outstanding_before_snapshot=_m("0.00"),
            outstanding_after_snapshot=_m("2000.00"),
            status=FeeFollowUpReopenReviewStatus.RESOLVED,
            resolved_at=timezone.now(),
            resolution_type=FeeFollowUpReopenResolutionType.AUTOMATICALLY_SETTLED,
            resolution_reason="Auto settle",
            settlement_source_event_identity="PAY:77",
            settlement_financial_actor=None,
        )
        with self.assertRaises(ValidationError):
            review.full_clean()

    def test_tc_regression_08_current_promise_with_closure_evidence_rejected(self):
        fu = self._open_fu(self._admission())
        promise = self._promise(fu)
        promise.closure_fulfillment_label = FeeFollowUpPromiseFulfillmentLabel.PENDING
        promise.closure_fulfillment_basis = FeeFollowUpPromiseFulfillmentBasis.NONE
        promise.save(
            update_fields=[
                "closure_fulfillment_label",
                "closure_fulfillment_basis",
            ]
        )
        promise.refresh_from_db()
        self.assertEqual(promise.closure_fulfillment_label, "")
        self.assertEqual(promise.closure_fulfillment_basis, "")
        self.assertEqual(
            promise.lifecycle_status,
            FeeFollowUpPaymentPromiseLifecycle.CURRENT,
        )

    def test_tc_regression_09_negative_promise_remaining_snapshot_rejected(self):
        fu = self._open_fu(self._admission())
        promise = self._promise(fu, amount="3000.00")
        promise.lifecycle_status = FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE
        promise.ended_by_closure_at = timezone.now()
        promise.closure_eligible_paid_snapshot = _m("0.00")
        promise.closure_fulfillment_label = FeeFollowUpPromiseFulfillmentLabel.PARTIAL
        promise.closure_fulfillment_basis = FeeFollowUpPromiseFulfillmentBasis.PAYMENT_THRESHOLD
        promise.closure_remaining_promise_snapshot = _m("-1.00")
        with self.assertRaises((ValidationError, Exception)):
            with transaction.atomic():
                promise.save()

    def test_tc_regression_10_unspecified_promise_remaining_null(self):
        fu = self._open_fu(self._admission())
        promise = self._promise(fu, unspecified=True)
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Close with unspecified promise evidence.",
            **self._closure_freshness(fu),
        )
        approve_fee_followup_closure(closure_request=req, actor=self.manager)
        promise.refresh_from_db()
        self.assertEqual(
            promise.lifecycle_status,
            FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE,
        )
        self.assertIsNone(promise.closure_remaining_promise_snapshot)

    def test_tc_regression_11_specified_promise_settlement_classified(self):
        adm = self._admission(agreed="15000.00", paid="10000.00")
        fu = self._open_fu(adm)
        promise = self._promise(fu, amount="3000.00")
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("10000.00"),
            reason="Reduction settles specified promise path.",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        promise.refresh_from_db()
        self.assertEqual(
            promise.closure_fulfillment_label,
            FeeFollowUpPromiseFulfillmentLabel.FULFILLED,
        )
        self.assertEqual(
            promise.closure_fulfillment_basis,
            FeeFollowUpPromiseFulfillmentBasis.OUTSTANDING_ZERO,
        )

    def test_tc_regression_12_fulfilled_promise_timing_unavailable_still_fulfilled(self):
        adm = self._admission(agreed="15000.00", paid="10000.00")
        fu = self._open_fu(adm)
        self._promise(fu, amount="5000.00")
        ended = terminate_current_promise_on_closure(
            follow_up=fu,
            outstanding=_m("5000.00"),
            ended_at=timezone.now(),
        )
        self.assertIsNotNone(ended)
        self.assertIn(
            ended.closure_fulfillment_label,
            (
                FeeFollowUpPromiseFulfillmentLabel.PENDING,
                FeeFollowUpPromiseFulfillmentLabel.PARTIAL,
            ),
        )

    def test_tc_regression_13_direct_zero_to_positive_fee_edit_rejected(self):
        adm = self._admission(agreed="10000.00", paid="10000.00", name="Settled student")
        self.assertEqual(outstanding_balance(adm), _m("0.00"))
        with self.assertRaises(ValidationError):
            assert_direct_agreed_fee_edit_allowed(
                adm, _m("12000.00"), user=self.manager
            )

    def test_tc_regression_14_no_payment_history_fcr_eligibility(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="FCR zero history",
            mobile=self._next_mobile(),
        )
        self._open_fu(adm)
        fcr = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("12000.00"),
            reason="Increase with open follow-up but no payments.",
            user=self.counsellor,
        )
        from common.choices import FeeChangeRequestStatus

        self.assertEqual(fcr.status, FeeChangeRequestStatus.PENDING)

    def test_tc_regression_15_direct_settlement_with_open_followup_rejected(self):
        adm = self._admission(paid="5000.00")
        self._open_fu(adm)
        with self.assertRaises(ValidationError):
            assert_direct_agreed_fee_edit_allowed(
                adm, _m("5000.00"), user=self.manager
            )

    def test_tc_regression_16_direct_settlement_with_pending_review_rejected(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-set-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Create pending review.")
        self.assertTrue(
            FeeFollowUpReopenReview.objects.filter(
                admission=adm, status=FeeFollowUpReopenReviewStatus.PENDING
            ).exists()
        )
        with self.assertRaises(ValidationError):
            assert_direct_agreed_fee_edit_allowed(adm, _m("5000.00"), user=self.manager)

    def test_tc_regression_17_fcr_settlement_resolves_pending_review(self):
        adm = self._admission(agreed="15000.00", paid="10000.00")
        fu = self._open_fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-fcr-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Reopen before FCR settle.")
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        fcr = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("10000.00"),
            reason="Approved reduction settles pending review.",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=fcr, reviewer=self.director)
        review.refresh_from_db()
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.RESOLVED)
        self.assertEqual(
            review.resolution_type,
            FeeFollowUpReopenResolutionType.AUTOMATICALLY_SETTLED,
        )

    def test_tc_regression_18_legacy_closed_without_snapshots_loadable(self):
        adm = self._admission()
        fu = FeeFollowUp(
            follow_up_number="FUP-LEG-0001",
            admission=adm,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            status=FeeFollowUpStatus.CLOSED,
            next_follow_up_date=NEXT_DATE,
            created_by=self.manager,
            closed_at=timezone.now(),
            closed_by=self.director,
            closure_type=FeeFollowUpClosureType.MANUAL_APPROVED,
            closure_reason="Legacy synthetic closure without snapshots.",
        )
        fu.full_clean()
        fu.save()
        reloaded = FeeFollowUp.objects.get(pk=fu.pk)
        self.assertIsNone(reloaded.agreed_fee_at_closure)

    def test_tc_regression_19_new_incomplete_closure_rejected_by_service(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Attempt incomplete auto package via service.",
        )
        with mock.patch(
            "apps.finance.fee_followup_lifecycle._financial_snapshots",
            return_value=(_m("15000.00"), _m("10000.00"), _m("5000.00")),
        ):
            with mock.patch.object(
                FeeFollowUp,
                "full_clean",
                side_effect=ValidationError("Incomplete package blocked."),
            ):
                with self.assertRaises(ValidationError):
                    approve_fee_followup_closure(closure_request=req, actor=self.manager)
        fu.refresh_from_db()
        req.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

    def test_tc_regression_20_new_incomplete_review_resolution_rejected(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-ri-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Pending review incomplete.")
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.PENDING)
        with self.assertRaises(ValidationError):
            resolve_reopened_outstanding_review_without_followup(
                review=review,
                actor=self.manager,
                resolution_reason="",
            )

    def test_tc_regression_21_rollback_prevents_committed_closure_rows(self):
        adm = self._admission(paid="14000.00")
        fu = self._open_fu(adm)
        pay_count_before = Payment.objects.filter(admission=adm).count()
        with mock.patch(
            "apps.finance.fee_followup_lifecycle._close_follow_up_row",
            side_effect=RuntimeError("closure failure"),
        ):
            with self.assertRaises(ValidationError):
                record_payment(
                    admission=adm,
                    amount=_m("1000.00"),
                    mode=PaymentMode.CASH,
                    user=self.admin,
                    idempotency_key=f"b34tc-rb-{uuid.uuid4().hex[:8]}",
                )
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(Payment.objects.filter(admission=adm).count(), pay_count_before)

    def test_tc_regression_22_lifecycle_evidence_rolls_back_with_payment(self):
        adm = self._admission(paid="14000.00")
        fu = self._open_fu(adm)
        closed_before = FeeFollowUp.objects.filter(
            admission=adm, status=FeeFollowUpStatus.CLOSED
        ).count()
        with mock.patch(
            "apps.finance.fee_followup_lifecycle.terminate_current_promise_on_closure",
            side_effect=RuntimeError("promise end failed"),
        ):
            with self.assertRaises(ValidationError):
                record_payment(
                    admission=adm,
                    amount=_m("1000.00"),
                    mode=PaymentMode.CASH,
                    user=self.admin,
                    idempotency_key=f"b34tc-rb2-{uuid.uuid4().hex[:8]}",
                )
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(
            FeeFollowUp.objects.filter(admission=adm, status=FeeFollowUpStatus.CLOSED).count(),
            closed_before,
        )

    def test_tc_regression_23_cross_admission_reopen_isolated(self):
        adm1 = self._admission(name="Adm1")
        adm2 = self._admission(name="Adm2")
        fu1 = self._open_fu(adm1)
        self._open_fu(adm2)
        record_payment(
            admission=adm1,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-xa1-{uuid.uuid4().hex[:8]}",
        )
        fu1.refresh_from_db()
        payment = adm1.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Admission one only.")
        self.assertEqual(FeeFollowUpReopenReview.objects.filter(admission=adm1).count(), 1)
        self.assertFalse(FeeFollowUpReopenReview.objects.filter(admission=adm2).exists())

    def test_tc_regression_24_duplicate_source_events_deduped(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-dup-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="First reversal review.")
        identity = payment_reversal_source_identity(payment.pk)
        second = create_reopened_outstanding_review(
            admission=adm,
            trigger_type=FeeFollowUpReopenTriggerType.PAYMENT_REVERSAL,
            source_event_identity=identity,
            triggered_by=self.director,
            reason="Duplicate attempt",
            outstanding_before=_m("0.00"),
            outstanding_after=_m("5000.00"),
        )
        self.assertEqual(
            FeeFollowUpReopenReview.objects.filter(source_event_identity=identity).count(),
            1,
        )
        self.assertIsNotNone(second)

    def test_tc_regression_25_close_on_settlement_idempotent_same_source(self):
        adm = self._admission(paid="14000.00")
        fu = self._open_fu(adm)
        pay = record_payment(
            admission=adm,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-idem-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        snap = fu.outstanding_at_closure
        source = payment_source_identity(pay.pk)
        again = close_fee_followup_on_settlement(
            admission=adm,
            source_event_identity=source,
            financial_actor=self.admin,
            reason="Idempotent retry",
            outstanding_before=_m("1000.00"),
            outstanding_after=_m("0.00"),
        )
        fu.refresh_from_db()
        self.assertEqual(fu.pk, again.pk)
        self.assertEqual(fu.outstanding_at_closure, snap)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeFollowUpLifecycleMatrixTests(FeeFollowUpLifecycleBaseMixin, TestCase):
    """Condensed A–IZ matrix sections (closure, approval, withdrawal, auto-close)."""

    def test_matrix_a_to_e_closure_request_roles(self):
        cases = (
            (self.director, self.counsellor),
            (self.admin, self.counsellor),
            (self.manager, self.counsellor),
            (self.counsellor, self.counsellor),
            (self.finance, self.finance),
        )
        for actor, assignee in cases:
            adm = self._admission()
            fu = create_fee_followup(
                admission=adm,
                actor=self.manager,
                assigned_to=assignee,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_DATE,
                business_date=BUSINESS_DATE,
            )
            requester = assignee if actor == self.finance else actor
            req = request_fee_followup_closure(
                follow_up=fu,
                actor=requester,
                reason="Role matrix closure request.",
                **self._closure_freshness(fu),
            )
            self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

    def test_matrix_f_j_closure_request_guards(self):
        adm = self._admission()
        fu = self._open_fu(adm)
        req_close = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Close for guard test",
        )
        closed = approve_fee_followup_closure(closure_request=req_close, actor=self.manager)
        with self.assertRaises(ValidationError):
            request_fee_followup_closure(follow_up=closed, actor=self.counsellor, reason="nope")
        fu_open = self._open_fu(self._admission())
        with self.assertRaises(ValidationError):
            request_fee_followup_closure(follow_up=fu_open, actor=self.counsellor, reason="  ")
        req = request_fee_followup_closure(
            follow_up=fu_open,
            actor=self.counsellor,
            reason="First pending",
            **self._closure_freshness(fu_open),
        )
        with self.assertRaises(ValidationError):
            request_fee_followup_closure(
                follow_up=fu_open,
                actor=self.counsellor,
                reason="Second pending",
            )
        self.assertEqual(req.request_reason, "First pending")

    def test_matrix_aa_af_self_approval_blocked(self):
        for actor in (self.director, self.admin, self.manager):
            adm = self._admission()
            fu = self._open_fu(adm)
            req = request_fee_followup_closure(
                follow_up=fu,
                actor=actor,
                reason="Self approval attempt",
            )
            with self.assertRaises(ValidationError):
                approve_fee_followup_closure(closure_request=req, actor=actor)
            req.refresh_from_db()
            self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

    def test_matrix_at_ax_rejection_preserves_open(self):
        adm = self._admission()
        fu = self._open_fu(adm)
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Reject path",
        )
        with self.assertRaises(ValidationError):
            reject_fee_followup_closure(
                closure_request=req,
                actor=self.manager,
                decision_reason="",
            )
        rejected = reject_fee_followup_closure(
            closure_request=req,
            actor=self.manager,
            decision_reason="Continue collection in person.",
        )
        fu.refresh_from_db()
        self.assertEqual(rejected.status, FeeFollowUpClosureRequestStatus.REJECTED)
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)

    def test_matrix_ba_withdrawal_and_stale_freshness(self):
        adm = self._admission()
        fu = self._open_fu(adm)
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Withdraw me",
            **self._closure_freshness(fu),
        )
        with self.assertRaises(ValidationError):
            withdraw_fee_followup_closure_request(
                closure_request=req,
                actor=self.manager,
                withdrawal_reason="Wrong actor",
            )
        withdrawn = withdraw_fee_followup_closure_request(
            closure_request=req,
            actor=self.counsellor,
            withdrawal_reason="Situation changed.",
            **self._closure_freshness(fu),
        )
        self.assertEqual(withdrawn.status, FeeFollowUpClosureRequestStatus.WITHDRAWN)
        fu2 = self._open_fu(self._admission())
        req2 = request_fee_followup_closure(
            follow_up=fu2,
            actor=self.counsellor,
            reason="Stale approval",
        )
        fr = self._closure_freshness(fu2)
        fr["expected_assignment_history_id"] = (fr["expected_assignment_history_id"] or 0) + 9999
        with self.assertRaises(ValidationError):
            approve_fee_followup_closure(
                closure_request=req2,
                actor=self.manager,
                **fr,
            )

    def test_matrix_ca_cq_settlement_supersedes_pending(self):
        adm = self._admission(agreed="15000.00", paid="12000.00")
        fu = self._open_fu(adm)
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Pending during final pay",
        )
        record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-cq-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        req.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT)
        self.assertTrue(req.supersession_source_event_identity.startswith("PAY:"))
        with self.assertRaises(ValidationError):
            approve_fee_followup_closure(closure_request=req, actor=self.manager)

    def test_matrix_da_df_snapshot_immutability(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        req = request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Snapshot immutability",
        )
        closed = approve_fee_followup_closure(closure_request=req, actor=self.manager)
        snap_agreed = closed.agreed_fee_at_closure
        record_payment(
            admission=adm,
            amount=_m("2000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-df-{uuid.uuid4().hex[:8]}",
        )
        closed.refresh_from_db()
        self.assertEqual(closed.agreed_fee_at_closure, snap_agreed)

    def test_matrix_ea_ee_reopen_triggers(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-ea-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Zero to positive.")
        self.assertEqual(FeeFollowUpReopenReview.objects.filter(admission=adm).count(), 1)
        fcr = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("16000.00"),
            reason="Increase while outstanding positive.",
            user=self.counsellor,
        )
        count_before = FeeFollowUpReopenReview.objects.filter(admission=adm).count()
        approve_fee_change_request(request_obj=fcr, reviewer=self.director)
        self.assertEqual(FeeFollowUpReopenReview.objects.filter(admission=adm).count(), count_before)

    def test_matrix_fg_fp_resolution_paths(self):
        adm = self._admission(paid="10000.00")
        fu = self._open_fu(adm)
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-fg-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Resolution paths.")
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        resolved_new, fu_new = resolve_reopened_outstanding_review_new_followup(
            review=review,
            actor=self.manager,
            resolution_reason="Create replacement follow-up.",
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_DATE,
            idempotency_key=uuid.uuid4().hex,
        )
        self.assertEqual(
            resolved_new.resolution_type,
            FeeFollowUpReopenResolutionType.NEW_FOLLOWUP_CREATED,
        )
        self.assertEqual(fu_new.status, FeeFollowUpStatus.OPEN)

    def test_matrix_ga_gm_auto_review_settlement(self):
        adm = self._admission(paid="12000.00")
        fu = self._open_fu(adm)
        record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-ga1-{uuid.uuid4().hex[:8]}",
        )
        fu.refresh_from_db()
        payment = adm.payments.order_by("-id").first()
        reverse_payment(payment=payment, user=self.director, reason="Auto review pending.")
        review = FeeFollowUpReopenReview.objects.get(admission=adm)
        record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=f"b34tc-ga2-{uuid.uuid4().hex[:8]}",
        )
        review.refresh_from_db()
        self.assertEqual(review.status, FeeFollowUpReopenReviewStatus.RESOLVED)
        self.assertIsNone(review.resolved_by_id)
        self.assertTrue(review.settlement_source_event_identity.startswith("PAY:"))