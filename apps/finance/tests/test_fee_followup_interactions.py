"""P017-B3.3 communication interactions and payment promise acceptance."""

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock
import uuid

from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followup_interactions import (
    calculate_promise_fulfillment,
    cancel_payment_promise,
    get_current_payment_promise,
    latest_interaction_id,
    record_fee_followup_interaction,
    record_interaction_correction,
)
from apps.finance.fee_followups import (
    create_fee_followup,
    latest_assignment_history_id,
    latest_change_event_id,
)
from apps.finance.models import (
    FeeFollowUp,
    FeeFollowUpChangeEvent,
    FeeFollowUpInteraction,
    FeeFollowUpInteractionCorrection,
    FeeFollowUpPaymentPromise,
    FeeFollowUpPromiseBaselinePayment,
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
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPaymentPromiseLifecycle,
    FeeFollowUpPriority,
    FeeFollowUpStatus,
    PaymentMode,
)

BUSINESS_DATE = date(2026, 12, 4)


def _m(v) -> Decimal:
    return Decimal(v)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeFollowUpInteractionTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b33_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b33_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b33_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b33_cou", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="b33_fin", role=User.Role.FINANCE)
        self.receptionist = make_user(username="b33_rec", role=User.Role.RECEPTIONIST)
        self.course = make_course(name="B33 Course", course_code="B3")
        self.client = Client()
        self.mobile_seq = 9876700000

    def _next_mobile(self):
        self.mobile_seq += 1
        return str(self.mobile_seq)

    def _admission(self, *, agreed="15000.00", paid="5000.00", name="B33 Student"):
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
                idempotency_key=f"b33-pay-{adm.pk}-{uuid.uuid4().hex[:8]}",
            )
        return adm

    def _open_followup(self, admission, *, owner=None, next_date=None):
        return create_fee_followup(
            admission=admission,
            actor=self.manager,
            assigned_to=owner or self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=next_date or date(2026, 12, 6),
            business_date=BUSINESS_DATE,
        )

    def _frontiers(self, fu):
        current = get_current_payment_promise(fu)
        return dict(
            expected_assignment_history_id=latest_assignment_history_id(fu),
            expected_change_event_id=latest_change_event_id(fu),
            expected_latest_interaction_id=latest_interaction_id(fu),
            expected_current_promise_id=current.pk if current else None,
        )

    def _record(self, fu, actor, **overrides):
        data = dict(
            follow_up=fu,
            actor=actor,
            contact_method=FeeFollowUpContactMethod.PHONE,
            outcome=FeeFollowUpInteractionOutcome.CONTACTED,
            remarks="Student informed about pending fees.",
            next_follow_up_date=date(2026, 12, 6),
            business_date=BUSINESS_DATE,
            idempotency_key=uuid.uuid4().hex,
            **self._frontiers(fu),
        )
        data.update(overrides)
        return record_fee_followup_interaction(**data)

    def _promise(self, fu, actor, *, amount="5000.00", promised_date=None, replace=False):
        frontiers = self._frontiers(fu)
        return self._record(
            fu,
            actor,
            contact_method=FeeFollowUpContactMethod.WHATSAPP,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Student promised to pay the stated amount.",
            next_follow_up_date=date(2026, 12, 11),
            promised_payment_date=promised_date or date(2026, 12, 10),
            promised_payment_amount=_m(amount) if amount is not None else None,
            replace_current_promise=replace,
            **frontiers,
        )

    def test_roles_can_record_interaction(self):
        """A–E authorized roles; F non-owner rejected."""
        for actor in (self.director, self.admin, self.manager):
            adm = self._admission(name=f"Role {actor.username}")
            fu = self._open_followup(adm, owner=self.counsellor)
            ix = self._record(fu, actor, remarks=f"Note by {actor.username}")
            self.assertEqual(ix.recorded_by_id, actor.pk)

        adm = self._admission(name="Assigned owner")
        fu = self._open_followup(adm, owner=self.counsellor)
        self._record(fu, self.counsellor)
        fu2 = self._open_followup(self._admission(name="Fin owner"), owner=self.finance)
        self._record(fu2, self.finance)

        other = make_user(username="b33_other_cou", role=User.Role.COUNSELLOR)
        with self.assertRaises(ValidationError):
            self._record(fu, other)

    def test_methods_outcomes_and_validation(self):
        """K–Y contact methods, outcomes, remarks, CLOSED rejection."""
        fu = self._open_followup(self._admission())
        for method in FeeFollowUpContactMethod:
            self._record(
                fu,
                self.counsellor,
                contact_method=method.value,
                remarks=f"Method {method.value}",
            )
        for outcome in (
            FeeFollowUpInteractionOutcome.CONTACTED,
            FeeFollowUpInteractionOutcome.NOT_REACHABLE,
            FeeFollowUpInteractionOutcome.RESCHEDULED,
            FeeFollowUpInteractionOutcome.DISPUTED,
        ):
            self._record(
                fu,
                self.counsellor,
                outcome=outcome,
                remarks=f"Outcome {outcome}",
            )
        with self.assertRaises(ValidationError):
            self._record(
                fu,
                self.counsellor,
                contact_method="SMOKE_SIGNAL",
            )
        with self.assertRaises(ValidationError):
            self._record(
                fu,
                self.counsellor,
                outcome=FeeFollowUpInteractionOutcome.CLOSED,
            )
        with self.assertRaises(ValidationError):
            self._record(fu, self.counsellor, remarks="   ")
        with self.assertRaises(ValidationError):
            self._record(fu, self.counsellor, next_follow_up_date=None)

    def test_inactive_and_closed_rejected(self):
        """G, J."""
        fu = self._open_followup(self._admission())
        self.counsellor.is_active = False
        self.counsellor.save(update_fields=["is_active"])
        with self.assertRaises(ValidationError):
            self._record(fu, self.counsellor)
        self.counsellor.is_active = True
        self.counsellor.save(update_fields=["is_active"])

        closed = self._open_followup(self._admission(name="Closed FU"))
        FeeFollowUp.objects.filter(pk=closed.pk).update(
            status=FeeFollowUpStatus.CLOSED,
            closed_at=closed.created_at,
            closure_type="AUTOMATIC_SETTLEMENT",
            closure_reason="test close",
            next_follow_up_date=closed.next_follow_up_date,
        )
        closed.refresh_from_db()
        with self.assertRaises(ValidationError):
            self._record(closed, self.counsellor)

    def test_append_only_history_and_next_date_events(self):
        """AA–AM append-only + change events."""
        fu = self._open_followup(self._admission())
        first = self._record(
            fu,
            self.counsellor,
            remarks="First note",
            contact_method=FeeFollowUpContactMethod.EMAIL,
            next_follow_up_date=date(2026, 12, 6),
        )
        events_before = FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count()
        second = self._record(
            fu,
            self.counsellor,
            remarks="Second note",
            contact_method=FeeFollowUpContactMethod.PHONE,
            next_follow_up_date=date(2026, 12, 8),
        )
        first.refresh_from_db()
        self.assertEqual(first.remarks, "First note")
        self.assertEqual(first.contact_method, FeeFollowUpContactMethod.EMAIL)
        self.assertEqual(second.next_follow_up_date, date(2026, 12, 8))
        self.assertEqual(
            FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count(),
            events_before + 1,
        )
        events_mid = FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count()
        self._record(
            fu,
            self.counsellor,
            remarks="Same next date",
            next_follow_up_date=date(2026, 12, 8),
        )
        self.assertEqual(
            FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count(),
            events_mid,
        )

    def test_idempotency_and_legitimate_duplicates(self):
        """AW–AX."""
        fu = self._open_followup(self._admission())
        key = uuid.uuid4().hex
        first = self._record(fu, self.counsellor, remarks="Same text", idempotency_key=key)
        second = self._record(fu, self.counsellor, remarks="Same text", idempotency_key=key)
        self.assertEqual(first.pk, second.pk)
        third = self._record(
            fu,
            self.counsellor,
            remarks="Same text",
            idempotency_key=uuid.uuid4().hex,
        )
        self.assertNotEqual(first.pk, third.pk)

    def test_promise_create_validation_and_baseline(self):
        """BA–BZ core promise creation."""
        adm = self._admission()
        fu = self._open_followup(adm)
        pre_payments = list(Payment.objects.filter(admission=adm).values_list("id", flat=True))
        self._promise(fu, self.counsellor, amount="5000.00")
        promise = get_current_payment_promise(fu)
        self.assertIsNotNone(promise)
        self.assertEqual(promise.promised_payment_amount, _m("5000.00"))
        baseline_ids = set(
            FeeFollowUpPromiseBaselinePayment.objects.filter(promise=promise).values_list(
                "payment_id", flat=True
            )
        )
        self.assertTrue(set(pre_payments).issubset(baseline_ids))
        calc = calculate_promise_fulfillment(promise, business_date=BUSINESS_DATE)
        self.assertEqual(calc["eligible_valid_paid"], _m("0.00"))
        self.assertEqual(calc["remaining_promised_amount"], _m("5000.00"))
        self.assertEqual(calc["status_label"], "Pending")

        with self.assertRaises(ValidationError):
            self._promise(fu, self.counsellor, amount="0.00")
        with self.assertRaises(ValidationError):
            frontiers = self._frontiers(fu)
            self._record(
                fu,
                self.counsellor,
                outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
                remarks="missing date",
                promised_payment_date=None,
                **frontiers,
            )
        with self.assertRaises(ValidationError):
            frontiers = self._frontiers(fu)
            self._record(
                fu,
                self.counsellor,
                outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
                remarks="excess",
                promised_payment_date=date(2026, 12, 10),
                promised_payment_amount=_m("20000.00"),
                replace_current_promise=True,
                **frontiers,
            )

        # Outstanding becomes zero after OPEN follow-up exists (B3.4 deferred).
        from apps.admissions.models import Admission

        zero_adm = self._admission(agreed="6000.00", paid="1000.00", name="Zero OS later")
        fu_paid = self._open_followup(zero_adm)
        Admission.objects.filter(pk=zero_adm.pk).update(agreed_fee=_m("1000.00"))
        zero_adm.refresh_from_db()
        self.assertEqual(outstanding_balance(zero_adm), _m("0.00"))
        with self.assertRaises(ValidationError):
            self._promise(fu_paid, self.counsellor, amount="100.00")

    def test_unspecified_and_past_promise_date(self):
        """BB, BM–BP, CH–CI."""
        fu = self._open_followup(self._admission(agreed="8000.00", paid="0.00", name="Unspec"))
        frontiers = self._frontiers(fu)
        with self.assertRaises(ValidationError):
            self._record(
                fu,
                self.counsellor,
                outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
                remarks="past without reason",
                promised_payment_date=date(2026, 12, 2),
                promised_payment_amount=None,
                **frontiers,
            )
        self._record(
            fu,
            self.counsellor,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="past with reason",
            promised_payment_date=date(2026, 12, 2),
            promised_payment_amount=None,
            past_promised_date_reason="Student confirmed an earlier verbal commitment.",
            **self._frontiers(fu),
        )
        promise = get_current_payment_promise(fu)
        self.assertIsNone(promise.promised_payment_amount)
        calc = calculate_promise_fulfillment(promise, business_date=BUSINESS_DATE)
        self.assertEqual(calc["status_label"], "Promise Missed")
        self.assertIsNone(calc["fulfillment_percent"])

        record_payment(
            admission=fu.admission,
            amount=_m("500.00"),
            mode=PaymentMode.UPI,
            user=self.admin,
            idempotency_key=uuid.uuid4().hex,
            external_reference="B33U1",
        )
        calc2 = calculate_promise_fulfillment(promise, business_date=date(2026, 12, 3))
        # payment after promise; on business date before promised date relative to payment local date
        self.assertTrue(calc2["is_fulfilled"])

    def test_partial_ontime_reversal_late_e2e(self):
        """E2E B/C: partial, on-time, reversal missed, late fulfillment."""
        adm = self._admission()
        fu = self._open_followup(adm)
        self._record(
            fu,
            self.counsellor,
            remarks="Student informed about pending fees.",
            next_follow_up_date=date(2026, 12, 6),
        )
        # Use today-relative promised date so payment dates are not "future".
        today = date.today()
        promised = today
        self._promise(
            fu,
            self.counsellor,
            amount="5000.00",
            promised_date=promised,
        )
        promise = get_current_payment_promise(fu)

        p1 = record_payment(
            admission=adm,
            amount=_m("2000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=uuid.uuid4().hex,
            payment_date=today,
        )
        calc = calculate_promise_fulfillment(promise, business_date=today)
        self.assertEqual(calc["eligible_valid_paid"], _m("2000.00"))
        self.assertEqual(calc["remaining_promised_amount"], _m("3000.00"))
        self.assertEqual(calc["status_label"], "Partially Fulfilled")
        self.assertEqual(outstanding_balance(adm), _m("8000.00"))

        p2 = record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=uuid.uuid4().hex,
            payment_date=today,
        )
        calc2 = calculate_promise_fulfillment(promise, business_date=today)
        self.assertEqual(calc2["eligible_valid_paid"], _m("5000.00"))
        self.assertTrue(calc2["is_fulfilled"])
        self.assertEqual(calc2["status_label"], "Fulfilled On Time")
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)

        reverse_payment(payment=p2, reason="Reverse for B3.3 test", user=self.director)
        calc3 = calculate_promise_fulfillment(
            promise, business_date=today + timedelta(days=1)
        )
        self.assertEqual(calc3["eligible_valid_paid"], _m("2000.00"))
        self.assertEqual(calc3["remaining_promised_amount"], _m("3000.00"))
        self.assertEqual(calc3["status_label"], "Promise Missed")
        promise.refresh_from_db()
        self.assertEqual(
            promise.lifecycle_status, FeeFollowUpPaymentPromiseLifecycle.CURRENT
        )

        p3 = record_payment(
            admission=adm,
            amount=_m("3000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=uuid.uuid4().hex,
            payment_date=today,
        )
        late_day = promised + timedelta(days=2)

        def _biz(payment):
            if payment.pk == p3.pk:
                return late_day
            return today

        with mock.patch(
            "apps.finance.fee_followup_interactions._payment_business_date",
            side_effect=_biz,
        ):
            calc4 = calculate_promise_fulfillment(promise, business_date=late_day)
        self.assertEqual(calc4["status_label"], "Fulfilled Late")
        self.assertEqual(outstanding_balance(adm), _m("5000.00"))
        self.assertTrue(Payment.objects.filter(pk=p1.pk).exists())

    def test_replacement_and_cancellation(self):
        """E2E D/E."""
        adm = self._admission()
        fu = self._open_followup(adm)
        self._promise(fu, self.counsellor, amount="5000.00")
        p1 = get_current_payment_promise(fu)
        record_payment(
            admission=adm,
            amount=_m("2000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=uuid.uuid4().hex,
        )
        calc1 = calculate_promise_fulfillment(p1)
        self.assertEqual(calc1["eligible_valid_paid"], _m("2000.00"))

        self._promise(
            fu,
            self.counsellor,
            amount="4000.00",
            promised_date=date(2026, 12, 15),
            replace=True,
        )
        p1.refresh_from_db()
        self.assertEqual(p1.lifecycle_status, FeeFollowUpPaymentPromiseLifecycle.REPLACED)
        p2 = get_current_payment_promise(fu)
        self.assertEqual(p2.promised_payment_amount, _m("4000.00"))
        self.assertEqual(p2.replaced_promise_id, p1.pk)
        calc2 = calculate_promise_fulfillment(p2)
        self.assertEqual(calc2["eligible_valid_paid"], _m("0.00"))
        self.assertEqual(calc2["remaining_promised_amount"], _m("4000.00"))

        record_payment(
            admission=adm,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=uuid.uuid4().hex,
        )
        calc3 = calculate_promise_fulfillment(p2)
        self.assertEqual(calc3["eligible_valid_paid"], _m("1000.00"))
        self.assertEqual(outstanding_balance(adm), _m("7000.00"))

        cancel_payment_promise(
            follow_up=fu,
            actor=self.manager,
            reason=(
                "Student withdrew the previous payment commitment and requested "
                "further discussion."
            ),
            expected_current_promise_id=p2.pk,
            expected_assignment_history_id=latest_assignment_history_id(fu),
        )
        p2.refresh_from_db()
        self.assertEqual(p2.lifecycle_status, FeeFollowUpPaymentPromiseLifecycle.CANCELLED)
        self.assertIsNone(get_current_payment_promise(fu))
        p1.refresh_from_db()
        self.assertEqual(p1.lifecycle_status, FeeFollowUpPaymentPromiseLifecycle.REPLACED)
        with self.assertRaises(ValidationError):
            cancel_payment_promise(
                follow_up=fu,
                actor=self.manager,
                reason="repeat",
                expected_current_promise_id=p2.pk,
            )
        self.assertEqual(outstanding_balance(adm), _m("7000.00"))
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)

    def test_settlement_specified_vs_unspecified(self):
        """E2E G."""
        adm = self._admission(agreed="15000.00", paid="10000.00", name="Settle")
        fu = self._open_followup(adm)
        self._promise(fu, self.counsellor, amount="3000.00")
        promise = get_current_payment_promise(fu)
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("10000.00"),
            reason="Fee reduction for settlement test",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        calc = calculate_promise_fulfillment(promise)
        self.assertEqual(calc["outstanding"], _m("0.00"))
        self.assertEqual(calc["eligible_valid_paid"], _m("0.00"))
        self.assertTrue(calc["is_fulfilled"])
        self.assertEqual(calc["fulfillment_basis"], "settlement")
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        promise.refresh_from_db()
        self.assertEqual(
            promise.lifecycle_status,
            FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE,
        )

        adm2 = self._admission(agreed="8000.00", paid="1000.00", name="Unspec settle")
        fu2 = self._open_followup(adm2)
        frontiers = self._frontiers(fu2)
        self._record(
            fu2,
            self.counsellor,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Unspecified amount promise",
            promised_payment_date=date(2026, 12, 10),
            promised_payment_amount=None,
            **frontiers,
        )
        promise2 = get_current_payment_promise(fu2)
        req2 = create_fee_change_request(
            admission=adm2,
            proposed_agreed_fee=_m("1000.00"),
            reason="Settlement display for unspecified promise",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req2, reviewer=self.director)
        calc2 = calculate_promise_fulfillment(promise2)
        self.assertEqual(calc2["outstanding"], _m("0.00"))
        self.assertFalse(calc2["is_fulfilled"])
        self.assertEqual(calc2["eligible_valid_paid"], _m("0.00"))

    def test_correction_preserves_original(self):
        """AP–AT."""
        fu = self._open_followup(self._admission())
        ix = self._record(fu, self.counsellor, remarks="Original remarks")
        correction = record_interaction_correction(
            interaction=ix,
            actor=self.counsellor,
            correction_reason="Typo in remarks",
            corrected_remarks="Corrected remarks",
            expected_latest_interaction_id=latest_interaction_id(fu),
        )
        ix.refresh_from_db()
        self.assertEqual(ix.remarks, "Original remarks")
        self.assertEqual(correction.corrected_remarks, "Corrected remarks")
        with self.assertRaises(ValidationError):
            record_interaction_correction(
                interaction=ix,
                actor=self.counsellor,
                correction_reason="   ",
                corrected_remarks="x",
            )

    def test_stale_promise_and_views(self):
        """EI, EW, HTTP CSRF/GET, unauthorized."""
        fu = self._open_followup(self._admission())
        self._promise(fu, self.counsellor, amount="2000.00")
        promise = get_current_payment_promise(fu)
        with self.assertRaises(ValidationError):
            cancel_payment_promise(
                follow_up=fu,
                actor=self.manager,
                reason="stale id",
                expected_current_promise_id=promise.pk + 999,
            )

        self.client.force_login(self.counsellor)
        url = reverse("fee_followup_record_interaction", kwargs={"pk": fu.pk})
        get_resp = self.client.get(url)
        self.assertEqual(get_resp.status_code, 200)
        # GET must not create interactions
        before = FeeFollowUpInteraction.objects.filter(follow_up=fu).count()
        self.client.get(url)
        self.assertEqual(
            FeeFollowUpInteraction.objects.filter(follow_up=fu).count(), before
        )

        self.client.force_login(self.receptionist)
        denied = self.client.get(url)
        self.assertIn(denied.status_code, (302, 403))

        self.client.force_login(self.counsellor)
        detail = self.client.get(reverse("fee_followup_detail", kwargs={"pk": fu.pk}))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Current payment promise")
        self.assertContains(detail, "Interaction history")

    def test_transaction_rollback_on_audit_failure(self):
        """FA/FF style rollback."""
        fu = self._open_followup(self._admission())
        before_ix = FeeFollowUpInteraction.objects.filter(follow_up=fu).count()
        with mock.patch(
            "apps.finance.fee_followup_interactions.emit_fee_followup_audit",
            side_effect=RuntimeError("audit boom"),
        ):
            with self.assertRaises(RuntimeError):
                self._record(fu, self.counsellor, remarks="Should roll back")
        self.assertEqual(
            FeeFollowUpInteraction.objects.filter(follow_up=fu).count(), before_ix
        )
        self.assertIsNone(get_current_payment_promise(fu))

    def test_non_promise_does_not_touch_promise(self):
        """Ordinary outcomes leave current promise alone."""
        fu = self._open_followup(self._admission())
        self._promise(fu, self.counsellor, amount="2500.00")
        promise = get_current_payment_promise(fu)
        self._record(
            fu,
            self.counsellor,
            outcome=FeeFollowUpInteractionOutcome.NOT_REACHABLE,
            remarks="No answer",
            next_follow_up_date=date(2026, 12, 9),
        )
        promise.refresh_from_db()
        self.assertEqual(
            promise.lifecycle_status, FeeFollowUpPaymentPromiseLifecycle.CURRENT
        )
        self.assertEqual(promise.promised_payment_amount, _m("2500.00"))

    def test_finance_regression_unchanged_by_interaction(self):
        """GA–GD."""
        adm = self._admission()
        fu = self._open_followup(adm)
        paid_before = net_paid(adm)
        out_before = outstanding_balance(adm)
        payments_before = Payment.objects.filter(admission=adm).count()
        self._record(fu, self.counsellor)
        self._promise(fu, self.counsellor, amount="1000.00")
        self.assertEqual(net_paid(adm), paid_before)
        self.assertEqual(outstanding_balance(adm), out_before)
        self.assertEqual(Payment.objects.filter(admission=adm).count(), payments_before)
        self.assertEqual(adm.agreed_fee, _m("15000.00"))

    def test_conflicting_idempotency_payload_rejected(self):
        """Additional: conflicting idempotency payloads rejected."""
        fu = self._open_followup(self._admission())
        key = uuid.uuid4().hex
        self._record(fu, self.counsellor, remarks="Original payload", idempotency_key=key)
        with self.assertRaises(ValidationError):
            self._record(
                fu,
                self.counsellor,
                remarks="Different payload",
                idempotency_key=key,
            )

    def test_same_day_pre_and_post_promise_payments(self):
        """Additional: same-day baseline identity distinguishes payments."""
        adm = self._admission(paid="0.00", name="SameDay")
        # Pre-promise payment recorded first.
        pre = record_payment(
            admission=adm,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=uuid.uuid4().hex,
            payment_date=date.today(),
        )
        fu = self._open_followup(adm)
        self._promise(fu, self.counsellor, amount="2000.00", promised_date=date.today())
        promise = get_current_payment_promise(fu)
        self.assertIn(
            pre.pk,
            FeeFollowUpPromiseBaselinePayment.objects.filter(promise=promise).values_list(
                "payment_id", flat=True
            ),
        )
        post = record_payment(
            admission=adm,
            amount=_m("1500.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=uuid.uuid4().hex,
            payment_date=date.today(),
        )
        calc = calculate_promise_fulfillment(promise, business_date=date.today())
        self.assertEqual(calc["eligible_valid_paid"], _m("1500.00"))
        self.assertNotIn(
            post.pk,
            FeeFollowUpPromiseBaselinePayment.objects.filter(promise=promise).values_list(
                "payment_id", flat=True
            ),
        )

    def test_correction_history_ordering(self):
        """Additional: multiple corrections ordered by corrected_at, id."""
        fu = self._open_followup(self._admission())
        ix = self._record(fu, self.counsellor, remarks="Base remarks")
        c1 = record_interaction_correction(
            interaction=ix,
            actor=self.counsellor,
            correction_reason="First correction",
            corrected_remarks="First",
            expected_latest_interaction_id=latest_interaction_id(fu),
        )
        c2 = record_interaction_correction(
            interaction=ix,
            actor=self.manager,
            correction_reason="Second correction",
            corrected_remarks="Second",
            expected_latest_interaction_id=latest_interaction_id(fu),
        )
        ordered = list(
            FeeFollowUpInteractionCorrection.objects.filter(
                original_interaction=ix
            ).order_by("corrected_at", "id")
        )
        self.assertEqual([c.pk for c in ordered], [c1.pk, c2.pk])

    def test_detail_orm_query_budget(self):
        """HC: representative detail query budget without N+1 blow-up."""
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        from apps.finance.fee_followups import get_authorized_followups

        fu = self._open_followup(self._admission())
        for i in range(5):
            self._record(fu, self.counsellor, remarks=f"History {i}")
        self._promise(fu, self.counsellor, amount="1000.00")
        with CaptureQueriesContext(connection) as ctx:
            loaded = get_authorized_followups(self.counsellor).get(pk=fu.pk)
            list(loaded.interactions.all())
            list(loaded.payment_promises.all())
            list(loaded.assignment_history.all())
            list(loaded.change_events.all())
        self.assertLessEqual(len(ctx.captured_queries), 25)
