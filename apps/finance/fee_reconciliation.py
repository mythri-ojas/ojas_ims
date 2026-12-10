"""Financial reconciliation and schedule review services (P017-B2.4).

Payment remains the authoritative collection ledger. Review events and
allocations are attribution / reconciliation metadata only.
Operational ACTIVE activation stays fail-closed (RC16).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from common.choices import (
    FeeScheduleReviewEventStatus,
    FeeScheduleReviewEventType,
    FeeScheduleStatus,
    PaymentAllocationStatus,
    PaymentStatus,
)
from common.permissions import can_resolve_fee_schedule_review, can_view_admissions

from .fee_allocation import (
    allocated_total_for_installment,
    current_operational_schedule,
    eligible_posted_payments_for_admission,
    payment_is_schedule_baseline_member,
    remaining_installment_amount,
    scheduled_remaining_for_schedule,
    valid_allocation_qs,
)
from .models import (
    FeeInstallment,
    FeeSchedule,
    FeeScheduleBaselinePayment,
    FeeScheduleReviewEvent,
    Payment,
    PaymentAllocation,
)
from .services import ZERO, admission_financial_summary, net_paid, outstanding_balance, quantize_money

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReconciliationSummary:
    agreed_fee: Decimal
    valid_paid: Decimal
    actual_outstanding: Decimal
    schedule: FeeSchedule | None
    schedule_version: int | None
    historical_agreed_fee: Decimal | None
    historical_baseline_paid: Decimal | None
    historical_baseline_outstanding: Decimal | None
    original_scheduled_amount: Decimal
    valid_installment_allocations: Decimal
    remaining_scheduled_commitments: Decimal
    outstanding_outside_schedule: Decimal
    excess_scheduled_commitments: Decimal
    temporarily_unattributed_total: Decimal
    review_required: bool
    review_event_count: int


def emit_reconciliation_audit(*, event: str, admission, user, metadata: dict | None = None):
    """Mandatory transactional audit checkpoint for reconciliation."""
    meta = metadata or {}
    logger.info(
        "fee_reconciliation_audit event=%s admission_id=%s actor_id=%s meta_keys=%s",
        event,
        getattr(admission, "pk", None),
        getattr(user, "pk", None),
        sorted(meta.keys()),
    )


def current_schedule_for_reconciliation(admission) -> FeeSchedule | None:
    """Prefer ACTIVE operational schedule; otherwise none (draft-only is non-operational)."""
    return current_operational_schedule(admission)


def confirmed_overdue_schedule_eligible(schedule: FeeSchedule | None) -> bool:
    """Reusable predicate for future overdue KPIs (RC12). No due-date math here."""
    if schedule is None:
        return False
    if schedule.status != FeeScheduleStatus.ACTIVE:
        return False
    if schedule.review_required:
        return False
    return True


def temporarily_unattributed_payments_qs(*, admission, schedule: FeeSchedule | None = None):
    """POSTED payments recorded during open review without installment allocations.

    Classification uses durable PAYMENT_DURING_REVIEW events (not timestamps).
    """
    schedule = schedule or current_schedule_for_reconciliation(admission)
    if schedule is None or not schedule.review_required:
        return Payment.objects.none()
    payment_ids = FeeScheduleReviewEvent.objects.filter(
        schedule_id=schedule.pk,
        admission_id=admission.pk,
        event_type=FeeScheduleReviewEventType.PAYMENT_DURING_REVIEW,
        source_payment__isnull=False,
        source_payment__status=PaymentStatus.POSTED,
    ).values_list("source_payment_id", flat=True)
    return Payment.objects.filter(pk__in=payment_ids).order_by("pk")


def build_reconciliation_summary(admission, *, schedule: FeeSchedule | None = None) -> ReconciliationSummary:
    summary = admission_financial_summary(admission)
    schedule = schedule or current_schedule_for_reconciliation(admission)
    agreed = summary["agreed_fee"]
    paid = summary["total_paid"]
    outstanding = summary["outstanding"]

    original_scheduled = ZERO
    valid_alloc = ZERO
    remaining_scheduled = ZERO
    hist_agreed = hist_paid = hist_out = None
    review_required = False
    event_count = 0

    if schedule is not None:
        review_required = bool(schedule.review_required)
        original_scheduled = quantize_money(schedule.total_scheduled_amount)
        hist_agreed = quantize_money(schedule.agreed_fee_snapshot)
        hist_paid = quantize_money(schedule.valid_paid_baseline_snapshot)
        hist_out = quantize_money(schedule.outstanding_baseline_snapshot)
        valid_alloc = quantize_money(
            valid_allocation_qs(schedule=schedule).aggregate(total=Sum("amount")).get("total")
            or ZERO
        )
        remaining_scheduled = scheduled_remaining_for_schedule(schedule)
        event_count = FeeScheduleReviewEvent.objects.filter(schedule_id=schedule.pk).count()

    outside = ZERO
    excess = ZERO
    if remaining_scheduled > outstanding:
        excess = quantize_money(remaining_scheduled - outstanding)
    elif outstanding > remaining_scheduled:
        outside = quantize_money(outstanding - remaining_scheduled)

    unattr = ZERO
    for payment in temporarily_unattributed_payments_qs(admission=admission, schedule=schedule):
        unattr = quantize_money(unattr + quantize_money(payment.amount))

    return ReconciliationSummary(
        agreed_fee=agreed,
        valid_paid=paid,
        actual_outstanding=outstanding,
        schedule=schedule,
        schedule_version=schedule.version if schedule else None,
        historical_agreed_fee=hist_agreed,
        historical_baseline_paid=hist_paid,
        historical_baseline_outstanding=hist_out,
        original_scheduled_amount=original_scheduled,
        valid_installment_allocations=valid_alloc,
        remaining_scheduled_commitments=remaining_scheduled,
        outstanding_outside_schedule=outside,
        excess_scheduled_commitments=excess,
        temporarily_unattributed_total=unattr,
        review_required=review_required,
        review_event_count=event_count,
    )


def _classify_payment_reversal_event_type(*, payment: Payment, schedule: FeeSchedule) -> str:
    is_baseline = payment_is_schedule_baseline_member(payment=payment, schedule=schedule)
    alloc_count = PaymentAllocation.objects.filter(
        payment_id=payment.pk,
        installment__schedule_id=schedule.pk,
    ).count()
    if is_baseline and alloc_count == 0:
        return FeeScheduleReviewEventType.BASELINE_PAYMENT_REVERSED
    if alloc_count == 0:
        if schedule.review_required:
            return FeeScheduleReviewEventType.UNATTRIBUTED_PAYMENT_REVERSED
        return FeeScheduleReviewEventType.UNATTRIBUTED_PAYMENT_REVERSED
    # Compare allocated total to payment amount using historical ACTIVE+REVERSED rows
    # created before this reversal mutates them — caller reverses allocations first.
    total = PaymentAllocation.objects.filter(payment_id=payment.pk).aggregate(
        total=Sum("amount")
    ).get("total") or ZERO
    if quantize_money(total) < quantize_money(payment.amount):
        return FeeScheduleReviewEventType.PARTIAL_ALLOCATION_PAYMENT_REVERSED
    return FeeScheduleReviewEventType.ALLOCATED_PAYMENT_REVERSED


def reverse_allocations_for_payment(
    *,
    payment: Payment,
    user,
    reason: str,
    reversed_at=None,
) -> list[PaymentAllocation]:
    """Option A: reverse only this payment's ACTIVE allocations (no redistribution)."""
    when = reversed_at or timezone.now()
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError("Allocation reversal reason is required.")

    rows = list(
        PaymentAllocation.objects.select_for_update(of=("self",))
        .filter(payment_id=payment.pk, status=PaymentAllocationStatus.ACTIVE)
        .order_by("id")
    )
    updated = []
    for row in rows:
        row.status = PaymentAllocationStatus.REVERSED
        row.reversed_by = user
        row.reversed_at = when
        row.reversal_reason = clean_reason
        row.full_clean()
        row.save(
            update_fields=[
                "status",
                "reversed_by",
                "reversed_at",
                "reversal_reason",
            ]
        )
        updated.append(row)
    return updated


def record_review_event(
    *,
    schedule: FeeSchedule,
    user,
    event_type: str,
    reason: str,
    source_event_key: str,
    source_payment: Payment | None = None,
    source_fee_change_request=None,
    agreed_fee_before=None,
    agreed_fee_after=None,
    valid_paid_before=None,
    valid_paid_after=None,
    outstanding_before=None,
    outstanding_after=None,
    triggered_at=None,
) -> FeeScheduleReviewEvent | None:
    """Create an OPEN review event idempotently by source_event_key."""
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError("A review reason is required.")
    key = (source_event_key or "").strip()
    if not key:
        raise ValidationError("A durable source_event_key is required.")

    existing = FeeScheduleReviewEvent.objects.filter(source_event_key=key).first()
    if existing is not None:
        return existing

    when = triggered_at or timezone.now()
    event = FeeScheduleReviewEvent(
        schedule=schedule,
        admission_id=schedule.admission_id,
        event_type=event_type,
        status=FeeScheduleReviewEventStatus.OPEN,
        triggered_by=user,
        triggered_at=when,
        reason=clean_reason,
        source_payment=source_payment,
        source_fee_change_request=source_fee_change_request,
        source_event_key=key,
        agreed_fee_before=agreed_fee_before,
        agreed_fee_after=agreed_fee_after,
        valid_paid_before=valid_paid_before,
        valid_paid_after=valid_paid_after,
        outstanding_before=outstanding_before,
        outstanding_after=outstanding_after,
    )
    event.full_clean()
    try:
        event.save()
    except IntegrityError:
        return FeeScheduleReviewEvent.objects.get(source_event_key=key)

    # Denormalized header cache: first open trigger preserved; later events append
    # via FeeScheduleReviewEvent rows without overwriting original reason.
    if not schedule.review_required:
        schedule.review_required = True
        schedule.review_reason = clean_reason
        schedule.review_flagged_at = when
        schedule.review_resolved_by = None
        schedule.review_resolved_at = None
        schedule.resolution_remarks = ""
        schedule.updated_by = user
        schedule.save(
            update_fields=[
                "review_required",
                "review_reason",
                "review_flagged_at",
                "review_resolved_by",
                "review_resolved_at",
                "resolution_remarks",
                "updated_by",
                "updated_at",
            ]
        )
    return event


def flag_schedule_review_for_payment_reversal(
    *,
    admission,
    payment: Payment,
    user,
    reason: str,
    paid_before: Decimal,
    outstanding_before: Decimal,
    agreed_fee: Decimal,
    reversed_at=None,
) -> FeeScheduleReviewEvent | None:
    schedule = current_schedule_for_reconciliation(admission)
    if schedule is None:
        return None

    # Lock schedule + related allocation/baseline rows under existing admission lock.
    schedule = FeeSchedule.objects.select_for_update(of=("self",)).get(pk=schedule.pk)
    list(
        PaymentAllocation.objects.select_for_update(of=("self",))
        .filter(payment_id=payment.pk)
        .order_by("id")
    )

    reverse_allocations_for_payment(
        payment=payment,
        user=user,
        reason=reason,
        reversed_at=reversed_at,
    )

    paid_after = net_paid(admission)
    outstanding_after = outstanding_balance(admission, paid=paid_after)
    event_type = _classify_payment_reversal_event_type(payment=payment, schedule=schedule)
    event = record_review_event(
        schedule=schedule,
        user=user,
        event_type=event_type,
        reason=reason,
        source_event_key=f"PAY_REV:{payment.pk}",
        source_payment=payment,
        agreed_fee_before=agreed_fee,
        agreed_fee_after=agreed_fee,
        valid_paid_before=paid_before,
        valid_paid_after=paid_after,
        outstanding_before=outstanding_before,
        outstanding_after=outstanding_after,
        triggered_at=reversed_at,
    )
    emit_reconciliation_audit(
        event="payment_reversal_reconciliation",
        admission=admission,
        user=user,
        metadata={
            "payment_id": payment.pk,
            "schedule_id": schedule.pk,
            "event_type": event_type,
            "review_event_id": getattr(event, "pk", None),
        },
    )
    return event


def flag_schedule_review_for_fee_change(
    *,
    admission,
    user,
    reason: str,
    agreed_before: Decimal,
    agreed_after: Decimal,
    paid: Decimal,
    source_fee_change_request=None,
    direct: bool = False,
    triggered_at=None,
) -> FeeScheduleReviewEvent | None:
    schedule = current_schedule_for_reconciliation(admission)
    if schedule is None:
        return None

    schedule = FeeSchedule.objects.select_for_update(of=("self",)).get(pk=schedule.pk)
    outstanding_before = quantize_money(agreed_before - paid)
    outstanding_after = quantize_money(agreed_after - paid)

    if direct:
        event_type = FeeScheduleReviewEventType.DIRECT_FEE_CHANGED
        key = f"DIRECT_FEE:{admission.pk}:{agreed_before}:{agreed_after}:{triggered_at or timezone.now().isoformat()}"
    elif agreed_after > agreed_before:
        event_type = FeeScheduleReviewEventType.FEE_INCREASED
        key = (
            f"FEE_CHG:{source_fee_change_request.pk}:APPROVED"
            if source_fee_change_request is not None
            else f"FEE_INC:{admission.pk}:{agreed_before}:{agreed_after}"
        )
    elif agreed_after < agreed_before:
        event_type = FeeScheduleReviewEventType.FEE_DECREASED
        key = (
            f"FEE_CHG:{source_fee_change_request.pk}:APPROVED"
            if source_fee_change_request is not None
            else f"FEE_DEC:{admission.pk}:{agreed_before}:{agreed_after}"
        )
    else:
        return None

    event = record_review_event(
        schedule=schedule,
        user=user,
        event_type=event_type,
        reason=reason,
        source_event_key=key,
        source_fee_change_request=source_fee_change_request,
        agreed_fee_before=agreed_before,
        agreed_fee_after=agreed_after,
        valid_paid_before=paid,
        valid_paid_after=paid,
        outstanding_before=outstanding_before,
        outstanding_after=outstanding_after,
        triggered_at=triggered_at,
    )
    emit_reconciliation_audit(
        event="fee_change_reconciliation",
        admission=admission,
        user=user,
        metadata={
            "schedule_id": schedule.pk,
            "event_type": event_type,
            "review_event_id": getattr(event, "pk", None),
            "fee_change_id": getattr(source_fee_change_request, "pk", None),
        },
    )
    return event


def record_payment_during_review_event(
    *,
    admission,
    payment: Payment,
    user,
    paid_before: Decimal,
    outstanding_before: Decimal,
) -> FeeScheduleReviewEvent | None:
    schedule = current_schedule_for_reconciliation(admission)
    if schedule is None or not schedule.review_required:
        return None

    schedule = FeeSchedule.objects.select_for_update(of=("self",)).get(pk=schedule.pk)
    paid_after = net_paid(admission)
    outstanding_after = outstanding_balance(admission, paid=paid_after)
    event = record_review_event(
        schedule=schedule,
        user=user,
        event_type=FeeScheduleReviewEventType.PAYMENT_DURING_REVIEW,
        reason=f"Payment {payment.payment_number} collected while schedule review is pending.",
        source_event_key=f"PAY_REVIEW:{payment.pk}",
        source_payment=payment,
        agreed_fee_before=quantize_money(admission.agreed_fee),
        agreed_fee_after=quantize_money(admission.agreed_fee),
        valid_paid_before=paid_before,
        valid_paid_after=paid_after,
        outstanding_before=outstanding_before,
        outstanding_after=outstanding_after,
    )
    emit_reconciliation_audit(
        event="payment_during_review",
        admission=admission,
        user=user,
        metadata={
            "payment_id": payment.pk,
            "schedule_id": schedule.pk,
            "review_event_id": getattr(event, "pk", None),
        },
    )
    return event


def resolve_open_review_events(
    *,
    schedule: FeeSchedule,
    user,
    replacement_schedule: FeeSchedule,
    remarks: str,
    resolved_at=None,
) -> int:
    """Mark all OPEN events on schedule as RESOLVED (preserves original trigger data)."""
    when = resolved_at or timezone.now()
    clean = (remarks or "").strip()
    rows = list(
        FeeScheduleReviewEvent.objects.select_for_update(of=("self",))
        .filter(schedule_id=schedule.pk, status=FeeScheduleReviewEventStatus.OPEN)
        .order_by("id")
    )
    for row in rows:
        row.status = FeeScheduleReviewEventStatus.RESOLVED
        row.resolved_by = user
        row.resolved_at = when
        row.resolution_remarks = clean
        row.replacement_schedule = replacement_schedule
        row.full_clean()
        row.save(
            update_fields=[
                "status",
                "resolved_by",
                "resolved_at",
                "resolution_remarks",
                "replacement_schedule",
            ]
        )
    return len(rows)


def assert_can_resolve_review(user) -> None:
    if not can_resolve_fee_schedule_review(user):
        raise ValidationError(
            "You do not have permission to resolve fee schedule financial reviews."
        )
    if not can_view_admissions(user):
        raise ValidationError("You do not have permission to access this admission.")
