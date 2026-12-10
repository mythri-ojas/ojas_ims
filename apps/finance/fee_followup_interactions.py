"""Fee follow-up interactions, payment promises, and corrections (P017-B3.3)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.admissions.models import Admission
from common.choices import (
    FeeChangeRequestStatus,
    FeeFollowUpChangeEventType,
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPaymentPromiseLifecycle,
    FeeFollowUpStatus,
    PaymentStatus,
)
from common.permissions import can_record_fee_followup_interaction

from .fee_followups import (
    _authorize_actor,
    _validate_next_date,
    business_today,
    emit_fee_followup_audit,
    latest_assignment_history_id,
    latest_change_event_id,
)
from .models import (
    FeeChangeRequest,
    FeeFollowUp,
    FeeFollowUpChangeEvent,
    FeeFollowUpInteraction,
    FeeFollowUpInteractionCorrection,
    FeeFollowUpPaymentPromise,
    FeeFollowUpPromiseBaselinePayment,
    Payment,
)
from .services import net_paid, outstanding_balance, quantize_money

ZERO = Decimal("0.00")
HUNDRED = Decimal("100.00")

OPERATIONAL_OUTCOMES = frozenset(
    {
        FeeFollowUpInteractionOutcome.CONTACTED,
        FeeFollowUpInteractionOutcome.NOT_REACHABLE,
        FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
        FeeFollowUpInteractionOutcome.RESCHEDULED,
        FeeFollowUpInteractionOutcome.DISPUTED,
    }
)

STATUS_PENDING = "Pending"
STATUS_PARTIAL = "Partially Fulfilled"
STATUS_MISSED = "Promise Missed"
STATUS_ON_TIME = "Fulfilled On Time"
STATUS_LATE = "Fulfilled Late"
STATUS_SETTLEMENT = "Fulfilled (settlement)"


def latest_interaction_id(follow_up: FeeFollowUp) -> int | None:
    latest = (
        FeeFollowUpInteraction.objects.filter(follow_up_id=follow_up.pk)
        .order_by("-id")
        .values_list("id", flat=True)
        .first()
    )
    return latest


def get_current_payment_promise(follow_up: FeeFollowUp) -> FeeFollowUpPaymentPromise | None:
    return (
        FeeFollowUpPaymentPromise.objects.filter(
            follow_up_id=follow_up.pk,
            lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT,
        )
        .select_related("source_interaction", "created_by", "follow_up")
        .first()
    )


def _payment_business_date(payment: Payment) -> date:
    if payment.created_at is not None:
        return timezone.localtime(payment.created_at).date()
    return payment.payment_date


def capture_promise_baseline_payments(*, promise: FeeFollowUpPaymentPromise, actor) -> int:
    """Capture all existing Payment identities for the promise admission.

    Call inside an open atomic block that already holds the Admission lock.
    """
    admission_id = promise.follow_up.admission_id
    payments = list(Payment.objects.filter(admission_id=admission_id).order_by("id"))
    rows = [
        FeeFollowUpPromiseBaselinePayment(
            promise=promise,
            payment=payment,
            captured_by=actor,
        )
        for payment in payments
    ]
    if rows:
        FeeFollowUpPromiseBaselinePayment.objects.bulk_create(rows)
    return len(rows)


def eligible_promise_payments(promise: FeeFollowUpPaymentPromise):
    baseline_ids = FeeFollowUpPromiseBaselinePayment.objects.filter(
        promise_id=promise.pk
    ).values_list("payment_id", flat=True)
    return (
        Payment.objects.filter(
            admission_id=promise.follow_up.admission_id,
            status=PaymentStatus.POSTED,
        )
        .exclude(id__in=baseline_ids)
        .order_by("created_at", "id")
    )


def _first_qualifying_payment_date(
    payments: list[Payment],
    *,
    threshold: Decimal | None,
) -> date | None:
    """First durable payment business date that reaches fulfillment threshold."""
    if not payments:
        return None
    if threshold is None:
        return _payment_business_date(payments[0])
    running = ZERO
    for payment in payments:
        running = quantize_money(running + payment.amount)
        if running >= threshold:
            return _payment_business_date(payment)
    return None


def _settlement_timing(promise: FeeFollowUpPaymentPromise) -> tuple[date | None, bool]:
    """Best-effort settlement timing from approved fee-change reviews only."""
    qs = FeeChangeRequest.objects.filter(
        admission_id=promise.follow_up.admission_id,
        status=FeeChangeRequestStatus.APPROVED,
        reviewed_at__isnull=False,
        reviewed_at__gte=promise.created_at,
    ).order_by("reviewed_at", "id")
    approved = list(qs)
    if len(approved) != 1:
        return None, False
    reviewed_at = approved[0].reviewed_at
    if reviewed_at is None:
        return None, False
    return timezone.localtime(reviewed_at).date(), True


def calculate_promise_fulfillment(
    promise: FeeFollowUpPaymentPromise,
    *,
    business_date: date | None = None,
    outstanding: Decimal | None = None,
) -> dict:
    today = business_today(as_of=business_date)
    admission = promise.follow_up.admission
    if outstanding is None:
        try:
            outstanding = outstanding_balance(admission)
        except ValidationError:
            outstanding = outstanding_balance(admission, paid=net_paid(admission))
    outstanding = quantize_money(outstanding)

    payments = list(eligible_promise_payments(promise))
    eligible_paid = quantize_money(
        sum((p.amount for p in payments), ZERO) if payments else ZERO
    )
    amount = promise.promised_payment_amount
    amount_specified = amount is not None
    if amount_specified:
        amount = quantize_money(amount)

    payment_fulfilled = False
    settlement_fulfilled = False
    if amount_specified:
        payment_fulfilled = eligible_paid >= amount
        settlement_fulfilled = outstanding == ZERO and not payment_fulfilled
        is_fulfilled = payment_fulfilled or outstanding == ZERO
        remaining = max(amount - eligible_paid, ZERO)
        if amount > ZERO:
            percent = min(quantize_money((eligible_paid / amount) * HUNDRED), HUNDRED)
        else:
            percent = None
    else:
        payment_fulfilled = eligible_paid > ZERO
        is_fulfilled = payment_fulfilled
        remaining = None
        percent = None
        settlement_fulfilled = False

    fulfillment_basis = None
    fulfillment_business_date = None
    timing_available = False
    if is_fulfilled:
        if payment_fulfilled:
            fulfillment_basis = "payment"
            threshold = amount if amount_specified else None
            fulfillment_business_date = _first_qualifying_payment_date(
                payments, threshold=threshold
            )
            timing_available = fulfillment_business_date is not None
        elif settlement_fulfilled:
            fulfillment_basis = "settlement"
            fulfillment_business_date, timing_available = _settlement_timing(promise)

    if is_fulfilled:
        if fulfillment_basis == "settlement":
            status_label = STATUS_SETTLEMENT
        elif timing_available and fulfillment_business_date is not None:
            if fulfillment_business_date <= promise.promised_payment_date:
                status_label = STATUS_ON_TIME
            else:
                status_label = STATUS_LATE
        elif fulfillment_basis == "payment":
            # Payment fulfilled but timing undetermined — still fulfilled via payment.
            status_label = STATUS_ON_TIME
            timing_available = False
        else:
            status_label = STATUS_SETTLEMENT
    elif today > promise.promised_payment_date:
        status_label = STATUS_MISSED
    elif amount_specified and eligible_paid > ZERO:
        status_label = STATUS_PARTIAL
    else:
        status_label = STATUS_PENDING

    return {
        "promised_amount": amount if amount_specified else None,
        "amount_specified": amount_specified,
        "eligible_valid_paid": eligible_paid,
        "remaining_promised_amount": remaining if amount_specified else None,
        "fulfillment_percent": percent if amount_specified else None,
        "outstanding": outstanding,
        "is_fulfilled": is_fulfilled,
        "fulfillment_basis": fulfillment_basis,
        "fulfillment_business_date": fulfillment_business_date,
        "fulfillment_timing_available": timing_available,
        "status_label": status_label,
        "lifecycle_status": promise.lifecycle_status,
        "promised_payment_date": promise.promised_payment_date,
    }


def classify_payment_promise(promise: FeeFollowUpPaymentPromise, **kwargs) -> dict:
    return calculate_promise_fulfillment(promise, **kwargs)


def promise_summary_for_display(
    promise: FeeFollowUpPaymentPromise | None, **kwargs
) -> dict | None:
    if promise is None:
        return None
    calc = calculate_promise_fulfillment(promise, **kwargs)
    return {
        **calc,
        "promise": promise,
        "recorded_by": promise.created_by,
        "recorded_at": promise.created_at,
        "past_promised_date_reason": promise.past_promised_date_reason,
        "source_interaction_id": promise.source_interaction_id,
    }


def _validate_contact_method(method: str) -> str:
    valid = {c.value for c in FeeFollowUpContactMethod}
    if method not in valid:
        raise ValidationError({"contact_method": "Select a valid contact method."})
    return method


def _validate_outcome(outcome: str) -> str:
    if outcome == FeeFollowUpInteractionOutcome.CLOSED:
        raise ValidationError(
            {"outcome": "Closed is reserved for the approved closure workflow."}
        )
    if outcome not in OPERATIONAL_OUTCOMES:
        raise ValidationError({"outcome": "Select a valid communication outcome."})
    return outcome


def _validate_promised_amount(raw, *, outstanding: Decimal) -> Decimal | None:
    if raw is None or raw == "":
        return None
    try:
        amount = quantize_money(raw)
    except ValidationError as exc:
        raise ValidationError({"promised_payment_amount": "Enter a valid amount."}) from exc
    # Reject excess precision / invalid by comparing to input string when Decimal given.
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = Decimal(raw.strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValidationError(
                {"promised_payment_amount": "Enter a valid amount."}
            ) from exc
        if parsed != amount:
            raise ValidationError(
                {
                    "promised_payment_amount": (
                        "Promised amount must use at most two decimal places."
                    )
                }
            )
    if amount <= ZERO:
        raise ValidationError(
            {"promised_payment_amount": "Promised amount must be strictly positive."}
        )
    if amount > outstanding:
        raise ValidationError(
            {
                "promised_payment_amount": (
                    "Promised amount cannot exceed current outstanding."
                )
            }
        )
    return amount


def _validate_promised_date(
    promised_date: date | None,
    *,
    past_promised_date_reason: str,
    today: date,
) -> tuple[date, str]:
    if promised_date is None:
        raise ValidationError(
            {"promised_payment_date": "A promised payment date is required."}
        )
    if not isinstance(promised_date, date):
        raise ValidationError(
            {"promised_payment_date": "Enter a valid promised payment date."}
        )
    reason = (past_promised_date_reason or "").strip()
    if promised_date < today:
        if not reason:
            raise ValidationError(
                {
                    "past_promised_date_reason": (
                        "A reason is required when the promised payment date is before today."
                    )
                }
            )
    else:
        reason = ""
    return promised_date, reason


def _assert_stale_frontiers(
    locked: FeeFollowUp,
    *,
    expected_assignment_history_id: int | None,
    expected_change_event_id: int | None,
    expected_latest_interaction_id: int | None,
    expected_current_promise_id: int | None = None,
    require_promise_match: bool = False,
):
    if expected_assignment_history_id is not None:
        current_history = latest_assignment_history_id(locked)
        if expected_assignment_history_id != current_history:
            raise ValidationError(
                "This follow-up ownership changed since the form was opened. "
                "Reload and review before continuing."
            )
    if expected_change_event_id is not None:
        current_event = latest_change_event_id(locked)
        if expected_change_event_id != current_event:
            raise ValidationError(
                "This follow-up was updated since the form was opened. "
                "Reload and review before continuing."
            )
    if expected_latest_interaction_id is not None:
        current_interaction = latest_interaction_id(locked)
        if expected_latest_interaction_id != current_interaction:
            raise ValidationError(
                "Interaction history changed since the form was opened. "
                "Reload and review before continuing."
            )
    current_promise = get_current_payment_promise(locked)
    current_id = current_promise.pk if current_promise else None
    if require_promise_match or expected_current_promise_id is not None:
        if expected_current_promise_id != current_id:
            raise ValidationError(
                "The current payment promise changed since the form was opened. "
                "Reload and review before continuing."
            )
    return current_promise


def record_fee_followup_interaction(
    *,
    follow_up: FeeFollowUp,
    actor,
    contact_method: str,
    outcome: str,
    remarks: str,
    next_follow_up_date: date,
    past_next_date_reason: str = "",
    promised_payment_date: date | None = None,
    promised_payment_amount=None,
    past_promised_date_reason: str = "",
    replace_current_promise: bool = False,
    expected_current_promise_id: int | None = None,
    expected_assignment_history_id: int | None = None,
    expected_change_event_id: int | None = None,
    expected_latest_interaction_id: int | None = None,
    idempotency_key: str | None = None,
    business_date: date | None = None,
) -> FeeFollowUpInteraction:
    """Atomic communication recording with optional promise create/replace (FP01–FP12)."""
    _authorize_actor(actor)
    if not can_record_fee_followup_interaction(actor, follow_up=follow_up):
        raise ValidationError(
            "You do not have permission to record interactions on this follow-up."
        )

    key = (idempotency_key or "").strip() or None

    contact_method = _validate_contact_method(contact_method)
    outcome = _validate_outcome(outcome)
    remarks_text = (remarks or "").strip()
    if not remarks_text:
        raise ValidationError({"remarks": "Remarks are required for every interaction."})

    today = business_today(as_of=business_date)
    next_date, past_next_reason = _validate_next_date(
        next_follow_up_date, past_date_reason=past_next_date_reason, today=today
    )

    is_promise = outcome == FeeFollowUpInteractionOutcome.PROMISED_TO_PAY
    if not is_promise:
        if promised_payment_date is not None or promised_payment_amount not in (
            None,
            "",
        ):
            raise ValidationError(
                "Promise details are only valid for Promised to Pay outcomes."
            )
        if (past_promised_date_reason or "").strip():
            raise ValidationError(
                "Past promised-date reason is only valid for Promised to Pay."
            )

    # Normalize optional amount for idempotent comparison / create path.
    preview_amount = None
    if is_promise and promised_payment_amount not in (None, ""):
        try:
            preview_amount = quantize_money(promised_payment_amount)
        except ValidationError:
            preview_amount = None

    if key:
        existing = FeeFollowUpInteraction.objects.filter(idempotency_key=key).first()
        if existing is not None:
            if existing.follow_up_id != follow_up.pk:
                raise ValidationError(
                    "Idempotency key is already used on another follow-up."
                )
            same = (
                existing.contact_method == contact_method
                and existing.outcome == outcome
                and (existing.remarks or "").strip() == remarks_text
                and existing.next_follow_up_date == next_date
                and existing.promised_payment_date == (
                    promised_payment_date if is_promise else None
                )
                and existing.promised_payment_amount == (
                    preview_amount if is_promise else None
                )
            )
            if not same:
                raise ValidationError(
                    "This submission token was already used with different interaction details."
                )
            return existing

    try:
        with transaction.atomic():
            locked_admission = Admission.objects.select_for_update(of=("self",)).get(
                pk=follow_up.admission_id
            )
            locked = (
                FeeFollowUp.objects.select_for_update(of=("self",))
                .select_related("assigned_to", "admission")
                .get(pk=follow_up.pk)
            )
            if locked.admission_id != locked_admission.pk:
                raise ValidationError("Follow-up does not belong to the locked admission.")
            if locked.status != FeeFollowUpStatus.OPEN:
                raise ValidationError(
                    "Interactions can only be recorded on open follow-ups."
                )
            if not can_record_fee_followup_interaction(actor, follow_up=locked):
                raise ValidationError(
                    "You do not have permission to record interactions on this follow-up."
                )

            require_promise_match = is_promise
            current_promise = _assert_stale_frontiers(
                locked,
                expected_assignment_history_id=expected_assignment_history_id,
                expected_change_event_id=expected_change_event_id,
                expected_latest_interaction_id=expected_latest_interaction_id,
                expected_current_promise_id=expected_current_promise_id,
                require_promise_match=require_promise_match,
            )

            paid = net_paid(locked_admission)
            outstanding = outstanding_balance(locked_admission, paid=paid)

            promise_date = None
            promise_amount = None
            past_promise_reason = ""
            if is_promise:
                if outstanding <= ZERO:
                    raise ValidationError(
                        "A payment promise cannot be recorded when actual outstanding is zero."
                    )
                promise_date, past_promise_reason = _validate_promised_date(
                    promised_payment_date,
                    past_promised_date_reason=past_promised_date_reason,
                    today=today,
                )
                promise_amount = _validate_promised_amount(
                    promised_payment_amount, outstanding=outstanding
                )
                if current_promise is not None and not replace_current_promise:
                    raise ValidationError(
                        {
                            "replace_current_promise": (
                                "A current payment promise exists. Confirm replacement "
                                "to record a new Promised to Pay commitment."
                            )
                        }
                    )
                if current_promise is None and replace_current_promise:
                    raise ValidationError(
                        "There is no current payment promise to replace."
                    )

            interaction = FeeFollowUpInteraction(
                follow_up=locked,
                outcome=outcome,
                contact_method=contact_method,
                remarks=remarks_text,
                promised_payment_date=promise_date,
                promised_payment_amount=promise_amount,
                next_follow_up_date=next_date,
                recorded_by=actor,
                idempotency_key=key,
            )
            interaction.full_clean()
            interaction.save()

            if is_promise:
                now = timezone.now()
                if current_promise is not None:
                    current_promise.lifecycle_status = (
                        FeeFollowUpPaymentPromiseLifecycle.REPLACED
                    )
                    current_promise.replaced_at = now
                    current_promise.replaced_by = actor
                    current_promise.full_clean()
                    current_promise.save(
                        update_fields=[
                            "lifecycle_status",
                            "replaced_at",
                            "replaced_by",
                        ]
                    )

                new_promise = FeeFollowUpPaymentPromise(
                    follow_up=locked,
                    source_interaction=interaction,
                    lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT,
                    promised_payment_date=promise_date,
                    promised_payment_amount=promise_amount,
                    past_promised_date_reason=past_promise_reason,
                    replaced_promise=current_promise,
                    created_by=actor,
                )
                new_promise.full_clean()
                new_promise.save()
                capture_promise_baseline_payments(promise=new_promise, actor=actor)

            old_next = locked.next_follow_up_date
            if old_next != next_date:
                locked.next_follow_up_date = next_date
                locked.updated_by = actor
                locked.full_clean()
                locked.save(
                    update_fields=["next_follow_up_date", "updated_by", "updated_at"]
                )
                event = FeeFollowUpChangeEvent(
                    follow_up=locked,
                    event_type=FeeFollowUpChangeEventType.NEXT_DATE_CHANGED,
                    previous_priority="",
                    new_priority="",
                    previous_next_follow_up_date=old_next,
                    new_next_follow_up_date=next_date,
                    reason=past_next_reason,
                    changed_by=actor,
                    changed_at=timezone.now(),
                )
                event.full_clean()
                event.save()

            emit_fee_followup_audit(
                event="interaction_recorded",
                follow_up=locked,
                user=actor,
                metadata={
                    "interaction_id": interaction.pk,
                    "outcome": outcome,
                    "promise": is_promise,
                    "replaced": bool(is_promise and current_promise is not None),
                },
            )
            return interaction
    except IntegrityError as exc:
        if key:
            existing = FeeFollowUpInteraction.objects.filter(idempotency_key=key).first()
            if existing is not None:
                if existing.follow_up_id != follow_up.pk:
                    raise ValidationError(
                        "Idempotency key is already used on another follow-up."
                    ) from exc
                same = (
                    existing.contact_method == contact_method
                    and existing.outcome == outcome
                    and (existing.remarks or "").strip() == remarks_text
                    and existing.next_follow_up_date == next_date
                )
                if not same:
                    raise ValidationError(
                        "This submission token was already used with different "
                        "interaction details."
                    ) from exc
                return existing
        raise ValidationError(
            "Could not record the interaction due to a conflicting update. Reload and retry."
        ) from exc


def cancel_payment_promise(
    *,
    follow_up: FeeFollowUp,
    actor,
    reason: str,
    expected_current_promise_id: int | None,
    expected_assignment_history_id: int | None = None,
) -> FeeFollowUpPaymentPromise:
    """Cancel the current applicable promise with mandatory reason (FP03)."""
    _authorize_actor(actor)
    if not can_record_fee_followup_interaction(actor, follow_up=follow_up):
        raise ValidationError(
            "You do not have permission to cancel promises on this follow-up."
        )
    reason_text = (reason or "").strip()
    if not reason_text:
        raise ValidationError({"reason": "A cancellation reason is required."})

    with transaction.atomic():
        locked_admission = Admission.objects.select_for_update(of=("self",)).get(
            pk=follow_up.admission_id
        )
        locked = FeeFollowUp.objects.select_for_update(of=("self",)).get(pk=follow_up.pk)
        if locked.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to the locked admission.")
        if locked.status != FeeFollowUpStatus.OPEN:
            raise ValidationError("Promises can only be cancelled on open follow-ups.")
        if not can_record_fee_followup_interaction(actor, follow_up=locked):
            raise ValidationError(
                "You do not have permission to cancel promises on this follow-up."
            )

        current_promise = _assert_stale_frontiers(
            locked,
            expected_assignment_history_id=expected_assignment_history_id,
            expected_change_event_id=None,
            expected_latest_interaction_id=None,
            expected_current_promise_id=expected_current_promise_id,
            require_promise_match=True,
        )
        if current_promise is None:
            raise ValidationError("There is no current payment promise to cancel.")

        locked_promise = (
            FeeFollowUpPaymentPromise.objects.select_for_update(of=("self",)).get(
                pk=current_promise.pk
            )
        )
        if locked_promise.lifecycle_status != FeeFollowUpPaymentPromiseLifecycle.CURRENT:
            raise ValidationError("Only the current payment promise can be cancelled.")

        locked_promise.lifecycle_status = FeeFollowUpPaymentPromiseLifecycle.CANCELLED
        locked_promise.cancellation_reason = reason_text
        locked_promise.cancelled_at = timezone.now()
        locked_promise.cancelled_by = actor
        locked_promise.full_clean()
        locked_promise.save(
            update_fields=[
                "lifecycle_status",
                "cancellation_reason",
                "cancelled_at",
                "cancelled_by",
            ]
        )
        emit_fee_followup_audit(
            event="promise_cancelled",
            follow_up=locked,
            user=actor,
            metadata={"promise_id": locked_promise.pk},
        )
        return locked_promise


def record_interaction_correction(
    *,
    interaction: FeeFollowUpInteraction,
    actor,
    correction_reason: str,
    corrected_contact_method: str = "",
    corrected_remarks: str = "",
    expected_latest_interaction_id: int | None = None,
) -> FeeFollowUpInteractionCorrection:
    """Append-only communication correction (FP12). Does not alter promises."""
    _authorize_actor(actor)
    follow_up = interaction.follow_up
    if not can_record_fee_followup_interaction(actor, follow_up=follow_up):
        raise ValidationError(
            "You do not have permission to correct interactions on this follow-up."
        )
    reason = (correction_reason or "").strip()
    if not reason:
        raise ValidationError({"correction_reason": "A correction reason is required."})
    method = (corrected_contact_method or "").strip()
    remarks = (corrected_remarks or "").strip()
    if not method and not remarks:
        raise ValidationError(
            "Provide a corrected contact method and/or corrected remarks."
        )
    if method:
        method = _validate_contact_method(method)
    if method and method == interaction.contact_method and not remarks:
        raise ValidationError(
            {"corrected_contact_method": "Corrected contact method matches the original."}
        )
    if remarks and remarks == (interaction.remarks or "").strip() and not method:
        raise ValidationError(
            {"corrected_remarks": "Corrected remarks match the original."}
        )

    with transaction.atomic():
        locked_admission = Admission.objects.select_for_update(of=("self",)).get(
            pk=follow_up.admission_id
        )
        locked = FeeFollowUp.objects.select_for_update(of=("self",)).get(pk=follow_up.pk)
        if locked.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to the locked admission.")
        if locked.status != FeeFollowUpStatus.OPEN:
            raise ValidationError(
                "Corrections can only be recorded while the follow-up is open."
            )
        if not can_record_fee_followup_interaction(actor, follow_up=locked):
            raise ValidationError(
                "You do not have permission to correct interactions on this follow-up."
            )
        if expected_latest_interaction_id is not None:
            if expected_latest_interaction_id != latest_interaction_id(locked):
                raise ValidationError(
                    "Interaction history changed since the form was opened. "
                    "Reload and review before continuing."
                )
        locked_interaction = FeeFollowUpInteraction.objects.select_for_update(
            of=("self",)
        ).get(pk=interaction.pk)
        if locked_interaction.follow_up_id != locked.pk:
            raise ValidationError("Interaction does not belong to this follow-up.")

        correction = FeeFollowUpInteractionCorrection(
            original_interaction=locked_interaction,
            corrected_contact_method=method,
            corrected_remarks=remarks,
            correction_reason=reason,
            corrected_by=actor,
            corrected_at=timezone.now(),
        )
        correction.full_clean()
        correction.save()
        emit_fee_followup_audit(
            event="interaction_corrected",
            follow_up=locked,
            user=actor,
            metadata={
                "interaction_id": locked_interaction.pk,
                "correction_id": correction.pk,
            },
        )
        return correction
