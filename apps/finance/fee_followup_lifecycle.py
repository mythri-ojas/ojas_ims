"""Fee follow-up closure, automatic settlement, and reopen review services (P017-B3.4)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.admissions.models import Admission
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpClosureType,
    FeeFollowUpPaymentPromiseLifecycle,
    FeeFollowUpPromiseFulfillmentBasis,
    FeeFollowUpPromiseFulfillmentLabel,
    FeeFollowUpReopenResolutionType,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpReopenTriggerType,
    FeeFollowUpStatus,
)
from common.permissions import (
    can_decide_fee_followup_closure,
    can_manage_fee_followup_reopen_review,
    can_request_fee_followup_closure,
    can_view_admissions,
    can_view_fee_followups,
)

from .fee_followup_interactions import (
    STATUS_LATE,
    STATUS_MISSED,
    STATUS_ON_TIME,
    STATUS_PARTIAL,
    STATUS_PENDING,
    STATUS_SETTLEMENT,
    calculate_promise_fulfillment,
    get_current_payment_promise,
    latest_interaction_id,
)
from .fee_followups import (
    _authorize_actor,
    emit_fee_followup_audit,
    latest_assignment_history_id,
    latest_change_event_id,
    open_follow_up_for_admission,
)
from .models import (
    FeeFollowUp,
    FeeFollowUpClosureRequest,
    FeeFollowUpPaymentPromise,
    FeeFollowUpReopenReview,
)
from .services import net_paid, outstanding_balance, quantize_money

ZERO = Decimal("0.00")

_SETTLEMENT_CLOSURE_REASON = "Automatic closure upon financial settlement."
_AUTO_REVIEW_RESOLUTION_REASON = (
    "Automatically resolved because outstanding returned to zero."
)


def payment_source_identity(payment_id: int) -> str:
    return f"PAY:{payment_id}"


def payment_reversal_source_identity(payment_id: int) -> str:
    return f"PAY_REV:{payment_id}"


def fee_change_source_identity(fcr_id: int) -> str:
    return f"FEE_CHG:{fcr_id}"


def fee_increase_source_identity(fcr_id: int) -> str:
    return f"FEE_INC:{fcr_id}"


def pending_reopen_review_for(admission) -> FeeFollowUpReopenReview | None:
    return (
        FeeFollowUpReopenReview.objects.filter(
            admission_id=admission.pk,
            status=FeeFollowUpReopenReviewStatus.PENDING,
        )
        .order_by("-triggered_at", "-id")
        .first()
    )


def assert_direct_agreed_fee_edit_allowed(admission, new_fee, *, user) -> None:
    """Guard direct agreed-fee writes (SR02 / TC05 / CL21).

    Call under an admission row lock inside transaction.atomic.
    """
    _authorize_actor(user)
    if not can_view_admissions(user):
        raise ValidationError("You do not have permission to change this admission fee.")

    proposed = quantize_money(new_fee)
    if proposed < ZERO:
        raise ValidationError({"agreed_fee": "Agreed fee cannot be negative."})

    paid = net_paid(admission)
    outstanding_before = outstanding_balance(admission, paid=paid)
    outstanding_after = quantize_money(proposed - paid)

    if outstanding_before <= ZERO < outstanding_after:
        raise ValidationError(
            {
                "agreed_fee": (
                    "Direct fee edits cannot reopen outstanding after settlement. "
                    "Use an approved fee-change request instead."
                )
            }
        )

    if outstanding_before > ZERO and outstanding_after <= ZERO:
        if open_follow_up_for_admission(admission) is not None:
            raise ValidationError(
                {
                    "agreed_fee": (
                        "Direct fee edits cannot settle outstanding while an open "
                        "fee follow-up exists. Close or resolve follow-up workflow first."
                    )
                }
            )
        if pending_reopen_review_for(admission) is not None:
            raise ValidationError(
                {
                    "agreed_fee": (
                        "Direct fee edits cannot settle outstanding while a pending "
                        "reopened outstanding review exists."
                    )
                }
            )

    if proposed < paid:
        raise ValidationError(
            {
                "agreed_fee": (
                    f"Agreed fee cannot be below net collected amount of ₹{paid}."
                )
            }
        )


def _assert_closure_freshness(
    locked: FeeFollowUp,
    *,
    expected_assignment_history_id: int | None,
    expected_change_event_id: int | None,
    expected_interaction_id: int | None,
    expected_current_promise_id: int | None,
):
    if expected_assignment_history_id is not None:
        current = latest_assignment_history_id(locked)
        if expected_assignment_history_id != current:
            raise ValidationError(
                "This follow-up ownership changed since the form was opened. "
                "Reload and review before continuing."
            )
    if expected_change_event_id is not None:
        current = latest_change_event_id(locked)
        if expected_change_event_id != current:
            raise ValidationError(
                "This follow-up was updated since the form was opened. "
                "Reload and review before continuing."
            )
    if expected_interaction_id is not None:
        current = latest_interaction_id(locked)
        if expected_interaction_id != current:
            raise ValidationError(
                "Interaction history changed since the form was opened. "
                "Reload and review before continuing."
            )
    if expected_current_promise_id is not None:
        current_promise = get_current_payment_promise(locked)
        current_id = current_promise.pk if current_promise else None
        if expected_current_promise_id != current_id:
            raise ValidationError(
                "The current payment promise changed since the form was opened. "
                "Reload and review before continuing."
            )


def _assert_closure_request_freshness(
    closure_request: FeeFollowUpClosureRequest,
    *,
    expected_request_id: int | None,
):
    if expected_request_id is not None and expected_request_id != closure_request.pk:
        raise ValidationError(
            "This closure request changed since the form was opened. "
            "Reload and review before continuing."
        )


def _financial_snapshots(admission) -> tuple[Decimal, Decimal, Decimal]:
    agreed = quantize_money(admission.agreed_fee)
    paid = net_paid(admission)
    outstanding = outstanding_balance(admission, paid=paid)
    return agreed, paid, outstanding


def _map_status_label(status_label: str, *, is_fulfilled: bool) -> str:
    if status_label in (STATUS_ON_TIME, STATUS_LATE, STATUS_SETTLEMENT):
        return FeeFollowUpPromiseFulfillmentLabel.FULFILLED
    if status_label == STATUS_PARTIAL:
        return FeeFollowUpPromiseFulfillmentLabel.PARTIAL
    if status_label == STATUS_MISSED:
        return FeeFollowUpPromiseFulfillmentLabel.MISSED
    if status_label == STATUS_PENDING:
        return FeeFollowUpPromiseFulfillmentLabel.PENDING
    if is_fulfilled:
        return FeeFollowUpPromiseFulfillmentLabel.FULFILLED
    return FeeFollowUpPromiseFulfillmentLabel.PENDING


def _map_fulfillment_basis(calc: dict) -> str:
    basis = calc.get("fulfillment_basis")
    if basis == "settlement":
        return FeeFollowUpPromiseFulfillmentBasis.OUTSTANDING_ZERO
    if basis == "payment":
        if calc.get("amount_specified"):
            return FeeFollowUpPromiseFulfillmentBasis.PAYMENT_THRESHOLD
        return FeeFollowUpPromiseFulfillmentBasis.UNSPECIFIED_FIRST_PAYMENT
    return FeeFollowUpPromiseFulfillmentBasis.NONE


def _on_time_from_calc(calc: dict) -> bool | None:
    if not calc.get("is_fulfilled"):
        return None
    if not calc.get("fulfillment_timing_available"):
        return None
    fulfillment_date = calc.get("fulfillment_business_date")
    promised_date = calc.get("promised_payment_date")
    if fulfillment_date is None or promised_date is None:
        return None
    return fulfillment_date <= promised_date


def terminate_current_promise_on_closure(
    *,
    follow_up: FeeFollowUp,
    outstanding: Decimal,
    ended_at: datetime,
) -> FeeFollowUpPaymentPromise | None:
    """End CURRENT promise with durable closure-time fulfillment evidence (CL07 / TC04)."""
    current = get_current_payment_promise(follow_up)
    if current is None:
        return None

    locked_promise = (
        FeeFollowUpPaymentPromise.objects.select_for_update(of=("self",)).get(pk=current.pk)
    )
    if locked_promise.lifecycle_status != FeeFollowUpPaymentPromiseLifecycle.CURRENT:
        return None

    calc = calculate_promise_fulfillment(
        locked_promise,
        outstanding=quantize_money(outstanding),
    )
    eligible_paid = calc["eligible_valid_paid"]
    label = _map_status_label(calc["status_label"], is_fulfilled=calc["is_fulfilled"])
    basis = _map_fulfillment_basis(calc)
    on_time = _on_time_from_calc(calc)

    remaining_snapshot = None
    if calc.get("amount_specified"):
        remaining_snapshot = calc.get("remaining_promised_amount")
        if calc.get("fulfillment_basis") == "settlement" and calc.get("is_fulfilled"):
            remaining_snapshot = ZERO
        if remaining_snapshot is not None:
            remaining_snapshot = quantize_money(remaining_snapshot)

    locked_promise.lifecycle_status = FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE
    locked_promise.ended_by_closure_at = ended_at
    locked_promise.closure_eligible_paid_snapshot = quantize_money(eligible_paid)
    locked_promise.closure_remaining_promise_snapshot = remaining_snapshot
    locked_promise.closure_fulfillment_label = label
    locked_promise.closure_fulfillment_basis = basis
    locked_promise.closure_fulfillment_on_time = on_time
    locked_promise.full_clean()
    locked_promise.save(
        update_fields=[
            "lifecycle_status",
            "ended_by_closure_at",
            "closure_eligible_paid_snapshot",
            "closure_remaining_promise_snapshot",
            "closure_fulfillment_label",
            "closure_fulfillment_basis",
            "closure_fulfillment_on_time",
        ]
    )
    return locked_promise


def _close_follow_up_row(
    *,
    follow_up: FeeFollowUp,
    closure_type: str,
    closure_reason: str,
    closed_at: datetime,
    closed_by,
    admission: Admission,
    approved_closure_request: FeeFollowUpClosureRequest | None = None,
    source_event_identity: str = "",
    financial_actor=None,
) -> FeeFollowUp:
    agreed, paid, outstanding = _financial_snapshots(admission)
    if closure_type == FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT:
        if outstanding != ZERO:
            raise ValidationError(
                "Automatic closure requires zero outstanding at closure time."
            )
        if not (source_event_identity or "").strip() or financial_actor is None:
            raise ValidationError(
                "Automatic closure requires a financial source identity and actor."
            )
    elif closure_type == FeeFollowUpClosureType.MANUAL_APPROVED:
        if closed_by is None or approved_closure_request is None:
            raise ValidationError(
                "Manual closure requires closed_by and an approved closure request."
            )

    follow_up.status = FeeFollowUpStatus.CLOSED
    follow_up.closed_at = closed_at
    follow_up.closed_by = closed_by
    follow_up.closure_type = closure_type
    follow_up.closure_reason = closure_reason.strip()
    follow_up.agreed_fee_at_closure = agreed
    follow_up.valid_paid_at_closure = paid
    follow_up.outstanding_at_closure = outstanding
    follow_up.closure_source_event_identity = (source_event_identity or "").strip()
    follow_up.closure_financial_actor = financial_actor
    follow_up.approved_closure_request = approved_closure_request
    follow_up.updated_by = closed_by
    follow_up.full_clean()
    follow_up.save()
    terminate_current_promise_on_closure(
        follow_up=follow_up,
        outstanding=outstanding,
        ended_at=closed_at,
    )
    return follow_up


def _supersede_pending_closure_requests(
    *,
    follow_up: FeeFollowUp,
    source_event_identity: str,
    superseded_at: datetime,
) -> list[FeeFollowUpClosureRequest]:
    pending = list(
        FeeFollowUpClosureRequest.objects.select_for_update()
        .filter(
            follow_up_id=follow_up.pk,
            status=FeeFollowUpClosureRequestStatus.PENDING,
        )
        .order_by("requested_at", "id")
    )
    updated: list[FeeFollowUpClosureRequest] = []
    for req in pending:
        req.status = FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT
        req.superseded_at = superseded_at
        req.supersession_source_event_identity = source_event_identity
        req.full_clean()
        req.save(
            update_fields=[
                "status",
                "superseded_at",
                "supersession_source_event_identity",
            ]
        )
        updated.append(req)
    return updated


def _resolve_pending_reopen_reviews_on_settlement(
    *,
    admission: Admission,
    source_event_identity: str,
    financial_actor,
    resolved_at: datetime,
) -> list[FeeFollowUpReopenReview]:
    pending = list(
        FeeFollowUpReopenReview.objects.select_for_update()
        .filter(
            admission_id=admission.pk,
            status=FeeFollowUpReopenReviewStatus.PENDING,
        )
        .order_by("triggered_at", "id")
    )
    resolved: list[FeeFollowUpReopenReview] = []
    for review in pending:
        review.status = FeeFollowUpReopenReviewStatus.RESOLVED
        review.resolved_by = None
        review.resolved_at = resolved_at
        review.resolution_reason = _AUTO_REVIEW_RESOLUTION_REASON
        review.resolution_type = FeeFollowUpReopenResolutionType.AUTOMATICALLY_SETTLED
        review.settlement_source_event_identity = source_event_identity
        review.settlement_financial_actor = financial_actor
        review.replacement_follow_up = None
        review.full_clean()
        review.save(
            update_fields=[
                "status",
                "resolved_by",
                "resolved_at",
                "resolution_reason",
                "resolution_type",
                "settlement_source_event_identity",
                "settlement_financial_actor",
                "replacement_follow_up",
            ]
        )
        resolved.append(review)
    return resolved


def close_fee_followup_on_settlement(
    *,
    admission: Admission,
    source_event_identity: str,
    financial_actor,
    reason: str,
    outstanding_before: Decimal,
    outstanding_after: Decimal,
) -> FeeFollowUp | None:
    """Automatic OPEN follow-up closure when outstanding reaches zero (CL08 / CL09)."""
    before = quantize_money(outstanding_before)
    after = quantize_money(outstanding_after)
    if after != ZERO or before <= ZERO:
        return None

    existing_closed = (
        FeeFollowUp.objects.filter(
            admission_id=admission.pk,
            status=FeeFollowUpStatus.CLOSED,
            closure_source_event_identity=source_event_identity,
        )
        .order_by("-closed_at", "-id")
        .first()
    )
    if existing_closed is not None:
        closure_at = existing_closed.closed_at or timezone.now()
        _resolve_pending_reopen_reviews_on_settlement(
            admission=admission,
            source_event_identity=source_event_identity,
            financial_actor=financial_actor,
            resolved_at=closure_at,
        )
        return existing_closed

    closure_at = timezone.now()
    closure_reason = (reason or "").strip() or _SETTLEMENT_CLOSURE_REASON
    closed: FeeFollowUp | None = None

    follow_up = (
        FeeFollowUp.objects.select_for_update()
        .filter(admission_id=admission.pk, status=FeeFollowUpStatus.OPEN)
        .order_by("-created_at", "-id")
        .first()
    )
    if follow_up is not None:
        locked_fu = FeeFollowUp.objects.select_for_update(of=("self",)).get(pk=follow_up.pk)
        closed = _close_follow_up_row(
            follow_up=locked_fu,
            closure_type=FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT,
            closure_reason=closure_reason,
            closed_at=closure_at,
            closed_by=None,
            admission=admission,
            source_event_identity=source_event_identity,
            financial_actor=financial_actor,
        )
        _supersede_pending_closure_requests(
            follow_up=closed,
            source_event_identity=source_event_identity,
            superseded_at=closure_at,
        )
        emit_fee_followup_audit(
            event="automatic_closure",
            follow_up=closed,
            user=financial_actor,
            metadata={
                "source_event_identity": source_event_identity,
                "outstanding_before": str(before),
                "outstanding_after": str(after),
            },
        )

    _resolve_pending_reopen_reviews_on_settlement(
        admission=admission,
        source_event_identity=source_event_identity,
        financial_actor=financial_actor,
        resolved_at=closure_at,
    )
    return closed


def _previous_closed_follow_up(admission: Admission) -> FeeFollowUp | None:
    return (
        FeeFollowUp.objects.filter(
            admission_id=admission.pk,
            status=FeeFollowUpStatus.CLOSED,
            closed_at__isnull=False,
        )
        .order_by("-closed_at", "-id")
        .first()
    )


def _reopen_trigger_type(source_event_identity: str) -> str | None:
    identity = (source_event_identity or "").strip()
    if identity.startswith("PAY_REV:"):
        return FeeFollowUpReopenTriggerType.PAYMENT_REVERSAL
    if identity.startswith("FEE_INC:") or identity.startswith("DIRECT_FEE:"):
        return FeeFollowUpReopenTriggerType.FEE_INCREASE
    return None


def create_reopened_outstanding_review(
    *,
    admission: Admission,
    trigger_type: str,
    source_event_identity: str,
    triggered_by,
    reason: str,
    outstanding_before: Decimal,
    outstanding_after: Decimal,
) -> FeeFollowUpReopenReview | None:
    """Create a deduplicated reopen review for zero-to-positive transitions (CL11 / CL13)."""
    before = quantize_money(outstanding_before)
    after = quantize_money(outstanding_after)
    if before != ZERO or after <= ZERO:
        return None

    previous_closed = _previous_closed_follow_up(admission)
    if previous_closed is None:
        return None

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A reopen review reason is required."})

    identity = (source_event_identity or "").strip()
    if not identity:
        raise ValidationError("A durable source-event identity is required.")

    existing = FeeFollowUpReopenReview.objects.filter(
        source_event_identity=identity
    ).first()
    if existing is not None:
        return existing

    now = timezone.now()
    review = FeeFollowUpReopenReview(
        admission=admission,
        previous_closed_follow_up=previous_closed,
        trigger_type=trigger_type,
        source_event_identity=identity,
        triggered_by=triggered_by,
        triggered_at=now,
        reason=clean_reason,
        outstanding_before_snapshot=before,
        outstanding_after_snapshot=after,
        status=FeeFollowUpReopenReviewStatus.PENDING,
    )
    try:
        review.full_clean()
        review.save()
    except IntegrityError:
        return FeeFollowUpReopenReview.objects.get(source_event_identity=identity)
    return review


def _lock_review_for_resolution(review: FeeFollowUpReopenReview) -> FeeFollowUpReopenReview:
    locked = FeeFollowUpReopenReview.objects.select_for_update().get(pk=review.pk)
    if locked.status != FeeFollowUpReopenReviewStatus.PENDING:
        raise ValidationError("Only pending reopened outstanding reviews can be resolved.")
    return locked


def _finalize_review_resolution(
    *,
    review: FeeFollowUpReopenReview,
    actor,
    resolution_type: str,
    resolution_reason: str,
    replacement_follow_up: FeeFollowUp | None,
) -> FeeFollowUpReopenReview:
    reason_text = (resolution_reason or "").strip()
    if not reason_text:
        raise ValidationError({"resolution_reason": "A resolution reason is required."})

    resolved_at = timezone.now()
    review.status = FeeFollowUpReopenReviewStatus.RESOLVED
    review.resolved_by = actor
    review.resolved_at = resolved_at
    review.resolution_reason = reason_text
    review.resolution_type = resolution_type
    review.replacement_follow_up = replacement_follow_up
    review.full_clean()
    review.save(
        update_fields=[
            "status",
            "resolved_by",
            "resolved_at",
            "resolution_reason",
            "resolution_type",
            "replacement_follow_up",
        ]
    )
    return review


def resolve_reopened_outstanding_review_new_followup(
    *,
    review: FeeFollowUpReopenReview,
    actor,
    resolution_reason: str,
    assigned_to,
    priority: str,
    next_follow_up_date,
    past_date_reason: str = "",
    idempotency_key: str | None = None,
    expected_review_id: int | None = None,
) -> tuple[FeeFollowUpReopenReview, FeeFollowUp]:
    """Management resolution: create a new follow-up for the admission (CL12)."""
    _authorize_actor(actor)
    if not can_manage_fee_followup_reopen_review(actor):
        raise ValidationError(
            "You do not have permission to resolve reopened outstanding reviews."
        )
    key = (idempotency_key or "").strip() or None

    with transaction.atomic():
        locked_admission = Admission.objects.select_for_update(of=("self",)).get(
            pk=review.admission_id
        )
        locked_review = _lock_review_for_resolution(review)
        if expected_review_id is not None and expected_review_id != locked_review.pk:
            raise ValidationError(
                "This reopened review changed since the form was opened. Reload and retry."
            )
        if key and locked_review.resolution_idempotency_key:
            if locked_review.resolution_idempotency_key == key:
                if locked_review.replacement_follow_up_id:
                    return locked_review, locked_review.replacement_follow_up
            else:
                raise ValidationError(
                    "This review already has a different resolution idempotency key."
                )

        if open_follow_up_for_admission(locked_admission):
            raise ValidationError(
                "An open follow-up already exists. Acknowledge it instead of creating another."
            )
        paid = net_paid(locked_admission)
        if outstanding_balance(locked_admission, paid=paid) <= ZERO:
            raise ValidationError(
                "A new follow-up cannot be created when outstanding is zero."
            )

        from .fee_followups import create_fee_followup

        follow_up = create_fee_followup(
            admission=locked_admission,
            actor=actor,
            assigned_to=assigned_to,
            priority=priority,
            next_follow_up_date=next_follow_up_date,
            past_date_reason=past_date_reason,
        )
        locked_review = FeeFollowUpReopenReview.objects.select_for_update().get(
            pk=locked_review.pk
        )
        if locked_review.status != FeeFollowUpReopenReviewStatus.PENDING:
            raise ValidationError("Review was resolved concurrently. Reload and retry.")
        if key:
            locked_review.resolution_idempotency_key = key
            locked_review.save(update_fields=["resolution_idempotency_key"])
        resolved = _finalize_review_resolution(
            review=locked_review,
            actor=actor,
            resolution_type=FeeFollowUpReopenResolutionType.NEW_FOLLOWUP_CREATED,
            resolution_reason=resolution_reason,
            replacement_follow_up=follow_up,
        )
        emit_fee_followup_audit(
            event="reopen_review_resolved_new_followup",
            follow_up=follow_up,
            user=actor,
            metadata={"review_id": resolved.pk},
        )
        return resolved, follow_up


def resolve_reopened_outstanding_review_existing_followup(
    *,
    review: FeeFollowUpReopenReview,
    actor,
    resolution_reason: str,
    existing_follow_up: FeeFollowUp,
    expected_review_id: int | None = None,
) -> FeeFollowUpReopenReview:
    """Management resolution: acknowledge an existing OPEN follow-up (CL12)."""
    _authorize_actor(actor)
    if not can_manage_fee_followup_reopen_review(actor):
        raise ValidationError(
            "You do not have permission to resolve reopened outstanding reviews."
        )

    with transaction.atomic():
        locked_admission = Admission.objects.select_for_update(of=("self",)).get(
            pk=review.admission_id
        )
        locked_review = _lock_review_for_resolution(review)
        if expected_review_id is not None and expected_review_id != locked_review.pk:
            raise ValidationError(
                "This reopened review changed since the form was opened. Reload and retry."
            )
        locked_fu = FeeFollowUp.objects.select_for_update(of=("self",)).get(
            pk=existing_follow_up.pk
        )
        if locked_fu.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to this admission.")
        if locked_fu.status != FeeFollowUpStatus.OPEN:
            raise ValidationError("Only an open follow-up can be acknowledged.")

        resolved = _finalize_review_resolution(
            review=locked_review,
            actor=actor,
            resolution_type=FeeFollowUpReopenResolutionType.EXISTING_OPEN_FOLLOWUP_ACKNOWLEDGED,
            resolution_reason=resolution_reason,
            replacement_follow_up=locked_fu,
        )
        emit_fee_followup_audit(
            event="reopen_review_resolved_existing_followup",
            follow_up=locked_fu,
            user=actor,
            metadata={"review_id": resolved.pk},
        )
        return resolved


def resolve_reopened_outstanding_review_without_followup(
    *,
    review: FeeFollowUpReopenReview,
    actor,
    resolution_reason: str,
    expected_review_id: int | None = None,
) -> FeeFollowUpReopenReview:
    """Management resolution without creating a follow-up (CL12 / CL20)."""
    _authorize_actor(actor)
    if not can_manage_fee_followup_reopen_review(actor):
        raise ValidationError(
            "You do not have permission to resolve reopened outstanding reviews."
        )

    with transaction.atomic():
        Admission.objects.select_for_update(of=("self",)).get(pk=review.admission_id)
        locked_review = _lock_review_for_resolution(review)
        if expected_review_id is not None and expected_review_id != locked_review.pk:
            raise ValidationError(
                "This reopened review changed since the form was opened. Reload and retry."
            )
        resolved = _finalize_review_resolution(
            review=locked_review,
            actor=actor,
            resolution_type=FeeFollowUpReopenResolutionType.RESOLVED_WITHOUT_FOLLOWUP,
            resolution_reason=resolution_reason,
            replacement_follow_up=None,
        )
        if resolved.previous_closed_follow_up_id:
            emit_fee_followup_audit(
                event="reopen_review_resolved_without_followup",
                follow_up=resolved.previous_closed_follow_up,
                user=actor,
                metadata={"review_id": resolved.pk},
            )
        return resolved


def evaluate_fee_followup_financial_transition(
    *,
    admission: Admission,
    outstanding_before: Decimal,
    outstanding_after: Decimal,
    source_event_identity: str,
    financial_actor,
    reason: str,
) -> dict:
    """Orchestrate settlement / reopen transitions A–D inside caller's atomic admission lock."""
    before = quantize_money(outstanding_before)
    after = quantize_money(outstanding_after)
    if before < ZERO or after < ZERO:
        return {"closed_follow_up": None, "reopen_review": None}

    result = {"closed_follow_up": None, "reopen_review": None}

    if before > ZERO and after == ZERO:
        result["closed_follow_up"] = close_fee_followup_on_settlement(
            admission=admission,
            source_event_identity=source_event_identity,
            financial_actor=financial_actor,
            reason=reason,
            outstanding_before=before,
            outstanding_after=after,
        )
        return result

    if before == ZERO and after > ZERO:
        trigger_type = _reopen_trigger_type(source_event_identity)
        if trigger_type is None:
            return result
        result["reopen_review"] = create_reopened_outstanding_review(
            admission=admission,
            trigger_type=trigger_type,
            source_event_identity=source_event_identity,
            triggered_by=financial_actor,
            reason=reason,
            outstanding_before=before,
            outstanding_after=after,
        )
        return result

    return result


def request_fee_followup_closure(
    *,
    follow_up: FeeFollowUp,
    actor,
    reason: str,
    expected_assignment_history_id: int | None = None,
    expected_change_event_id: int | None = None,
    expected_interaction_id: int | None = None,
    expected_current_promise_id: int | None = None,
    idempotency_key: str | None = None,
) -> FeeFollowUpClosureRequest:
    """Submit a manual closure request without closing the follow-up (CL01 / CL04)."""
    _authorize_actor(actor)
    if not can_request_fee_followup_closure(actor, follow_up=follow_up):
        raise ValidationError(
            "You do not have permission to request closure for this follow-up."
        )

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A closure request reason is required."})

    key = (idempotency_key or "").strip() or None
    if key:
        existing = FeeFollowUpClosureRequest.objects.filter(idempotency_key=key).first()
        if existing:
            return existing

    with transaction.atomic():
        locked_admission = Admission.objects.select_for_update(of=("self",)).get(
            pk=follow_up.admission_id
        )
        locked = FeeFollowUp.objects.select_for_update(of=("self",)).get(pk=follow_up.pk)
        if locked.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to the locked admission.")
        if locked.status != FeeFollowUpStatus.OPEN:
            raise ValidationError("Closure requests are only allowed for open follow-ups.")
        if not can_request_fee_followup_closure(actor, follow_up=locked):
            raise ValidationError(
                "You do not have permission to request closure for this follow-up."
            )

        _assert_closure_freshness(
            locked,
            expected_assignment_history_id=expected_assignment_history_id,
            expected_change_event_id=expected_change_event_id,
            expected_interaction_id=expected_interaction_id,
            expected_current_promise_id=expected_current_promise_id,
        )

        if FeeFollowUpClosureRequest.objects.filter(
            follow_up_id=locked.pk,
            status=FeeFollowUpClosureRequestStatus.PENDING,
        ).exists():
            raise ValidationError(
                "A pending closure request already exists for this follow-up."
            )

        now = timezone.now()
        request_obj = FeeFollowUpClosureRequest(
            follow_up=locked,
            requested_by=actor,
            requested_at=now,
            request_reason=clean_reason,
            status=FeeFollowUpClosureRequestStatus.PENDING,
            idempotency_key=key,
        )
        try:
            request_obj.full_clean()
            request_obj.save()
        except IntegrityError as exc:
            if key:
                existing = FeeFollowUpClosureRequest.objects.filter(
                    idempotency_key=key
                ).first()
                if existing:
                    return existing
            pending = FeeFollowUpClosureRequest.objects.filter(
                follow_up_id=locked.pk,
                status=FeeFollowUpClosureRequestStatus.PENDING,
            ).first()
            if pending:
                raise ValidationError(
                    "A pending closure request already exists for this follow-up."
                ) from exc
            raise ValidationError(
                "Could not submit the closure request due to a conflicting update."
            ) from exc

        emit_fee_followup_audit(
            event="closure_requested",
            follow_up=locked,
            user=actor,
            metadata={"closure_request_id": request_obj.pk},
        )
        return request_obj


def approve_fee_followup_closure(
    *,
    closure_request: FeeFollowUpClosureRequest,
    actor,
    decision_reason: str = "",
    expected_request_id: int | None = None,
    expected_assignment_history_id: int | None = None,
    expected_change_event_id: int | None = None,
    expected_interaction_id: int | None = None,
    expected_current_promise_id: int | None = None,
) -> FeeFollowUp:
    """Approve a pending closure request and close the follow-up (CL02 / CL16)."""
    _authorize_actor(actor)
    if not can_decide_fee_followup_closure(actor):
        raise ValidationError("You do not have permission to approve closure requests.")

    with transaction.atomic():
        locked_request = (
            FeeFollowUpClosureRequest.objects.select_for_update()
            .select_related("follow_up", "requested_by")
            .get(pk=closure_request.pk)
        )
        _assert_closure_request_freshness(
            locked_request, expected_request_id=expected_request_id
        )
        if locked_request.status != FeeFollowUpClosureRequestStatus.PENDING:
            raise ValidationError("Only pending closure requests can be approved.")
        if locked_request.requested_by_id == actor.pk:
            raise ValidationError("You cannot approve a closure request you submitted.")

        locked_admission = Admission.objects.select_for_update(of=("self",)).get(
            pk=locked_request.follow_up.admission_id
        )
        locked_fu = FeeFollowUp.objects.select_for_update(of=("self",)).get(
            pk=locked_request.follow_up_id
        )
        if locked_fu.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to the locked admission.")
        if locked_fu.status != FeeFollowUpStatus.OPEN:
            raise ValidationError("Only open follow-ups can be closed.")

        _assert_closure_freshness(
            locked_fu,
            expected_assignment_history_id=expected_assignment_history_id,
            expected_change_event_id=expected_change_event_id,
            expected_interaction_id=expected_interaction_id,
            expected_current_promise_id=expected_current_promise_id,
        )

        decided_at = timezone.now()
        remarks = (decision_reason or "").strip()
        locked_request.status = FeeFollowUpClosureRequestStatus.APPROVED
        locked_request.decided_by = actor
        locked_request.decided_at = decided_at
        locked_request.decision_reason = remarks
        locked_request.full_clean()
        locked_request.save(
            update_fields=[
                "status",
                "decided_by",
                "decided_at",
                "decision_reason",
            ]
        )

        closed = _close_follow_up_row(
            follow_up=locked_fu,
            closure_type=FeeFollowUpClosureType.MANUAL_APPROVED,
            closure_reason=locked_request.request_reason,
            closed_at=decided_at,
            closed_by=actor,
            admission=locked_admission,
            approved_closure_request=locked_request,
        )
        if closed.approved_closure_request_id != locked_request.pk:
            raise ValidationError("Approved closure request linkage is inconsistent.")
        if locked_request.decided_by_id != closed.closed_by_id:
            raise ValidationError("Closure actor must match the approving decision.")

        emit_fee_followup_audit(
            event="closure_approved",
            follow_up=closed,
            user=actor,
            metadata={
                "closure_request_id": locked_request.pk,
                "outstanding_at_closure": str(closed.outstanding_at_closure),
            },
        )
        return closed


def reject_fee_followup_closure(
    *,
    closure_request: FeeFollowUpClosureRequest,
    actor,
    decision_reason: str,
    expected_request_id: int | None = None,
    expected_assignment_history_id: int | None = None,
    expected_change_event_id: int | None = None,
    expected_interaction_id: int | None = None,
    expected_current_promise_id: int | None = None,
) -> FeeFollowUpClosureRequest:
    """Reject a pending closure request (CL03 / CL18)."""
    _authorize_actor(actor)
    if not can_decide_fee_followup_closure(actor):
        raise ValidationError("You do not have permission to reject closure requests.")

    clean_reason = (decision_reason or "").strip()
    if not clean_reason:
        raise ValidationError({"decision_reason": "A rejection reason is required."})

    with transaction.atomic():
        locked_request = (
            FeeFollowUpClosureRequest.objects.select_for_update()
            .select_related("follow_up", "requested_by")
            .get(pk=closure_request.pk)
        )
        _assert_closure_request_freshness(
            locked_request, expected_request_id=expected_request_id
        )
        if locked_request.status != FeeFollowUpClosureRequestStatus.PENDING:
            raise ValidationError("Only pending closure requests can be rejected.")
        if locked_request.requested_by_id == actor.pk:
            raise ValidationError(
                "You cannot reject your own closure request. Withdraw it instead."
            )

        locked_admission = Admission.objects.select_for_update(of=("self",)).get(
            pk=locked_request.follow_up.admission_id
        )
        locked_fu = FeeFollowUp.objects.select_for_update(of=("self",)).get(
            pk=locked_request.follow_up_id
        )
        if locked_fu.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to the locked admission.")
        if locked_fu.status != FeeFollowUpStatus.OPEN:
            raise ValidationError("Only open follow-ups can have pending requests rejected.")

        _assert_closure_freshness(
            locked_fu,
            expected_assignment_history_id=expected_assignment_history_id,
            expected_change_event_id=expected_change_event_id,
            expected_interaction_id=expected_interaction_id,
            expected_current_promise_id=expected_current_promise_id,
        )

        decided_at = timezone.now()
        locked_request.status = FeeFollowUpClosureRequestStatus.REJECTED
        locked_request.decided_by = actor
        locked_request.decided_at = decided_at
        locked_request.decision_reason = clean_reason
        locked_request.full_clean()
        locked_request.save(
            update_fields=[
                "status",
                "decided_by",
                "decided_at",
                "decision_reason",
            ]
        )
        emit_fee_followup_audit(
            event="closure_rejected",
            follow_up=locked_fu,
            user=actor,
            metadata={"closure_request_id": locked_request.pk},
        )
        return locked_request


def withdraw_fee_followup_closure_request(
    *,
    closure_request: FeeFollowUpClosureRequest,
    actor,
    withdrawal_reason: str,
    expected_request_id: int | None = None,
    expected_assignment_history_id: int | None = None,
    expected_change_event_id: int | None = None,
    expected_interaction_id: int | None = None,
    expected_current_promise_id: int | None = None,
) -> FeeFollowUpClosureRequest:
    """Withdraw a pending closure request (CL05 / CL19)."""
    _authorize_actor(actor)
    clean_reason = (withdrawal_reason or "").strip()
    if not clean_reason:
        raise ValidationError({"withdrawal_reason": "A withdrawal reason is required."})

    with transaction.atomic():
        locked_request = (
            FeeFollowUpClosureRequest.objects.select_for_update()
            .select_related("follow_up", "requested_by")
            .get(pk=closure_request.pk)
        )
        _assert_closure_request_freshness(
            locked_request, expected_request_id=expected_request_id
        )
        if locked_request.status != FeeFollowUpClosureRequestStatus.PENDING:
            raise ValidationError("Only pending closure requests can be withdrawn.")
        if locked_request.requested_by_id != actor.pk:
            raise ValidationError("Only the original requester may withdraw this request.")
        if not can_request_fee_followup_closure(actor, follow_up=locked_request.follow_up):
            raise ValidationError(
                "You no longer have permission to withdraw this closure request."
            )
        if not can_view_fee_followups(actor) or not can_view_admissions(actor):
            raise ValidationError(
                "You no longer have access to this follow-up admission."
            )

        locked_admission = Admission.objects.select_for_update(of=("self",)).get(
            pk=locked_request.follow_up.admission_id
        )
        locked_fu = FeeFollowUp.objects.select_for_update(of=("self",)).get(
            pk=locked_request.follow_up_id
        )
        if locked_fu.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to the locked admission.")
        if locked_fu.status != FeeFollowUpStatus.OPEN:
            raise ValidationError("Only open follow-ups support request withdrawal.")

        _assert_closure_freshness(
            locked_fu,
            expected_assignment_history_id=expected_assignment_history_id,
            expected_change_event_id=expected_change_event_id,
            expected_interaction_id=expected_interaction_id,
            expected_current_promise_id=expected_current_promise_id,
        )

        withdrawn_at = timezone.now()
        locked_request.status = FeeFollowUpClosureRequestStatus.WITHDRAWN
        locked_request.withdrawn_by = actor
        locked_request.withdrawn_at = withdrawn_at
        locked_request.withdrawal_reason = clean_reason
        locked_request.full_clean()
        locked_request.save(
            update_fields=[
                "status",
                "withdrawn_by",
                "withdrawn_at",
                "withdrawal_reason",
            ]
        )
        emit_fee_followup_audit(
            event="closure_withdrawn",
            follow_up=locked_fu,
            user=actor,
            metadata={"closure_request_id": locked_request.pk},
        )
        return locked_request