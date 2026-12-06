"""Faculty compensation entitlement draft/submit services (P019-B2).

Creates obligations from ACTIVE agreements. Never creates payouts or Expense rows.
Approval decisions are deferred to P019-B3.
"""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max, Sum
from django.utils import timezone

from apps.core.centre_memberships import (
    can_access_centre,
    require_centre_access,
    scope_queryset_by_centre,
)
from apps.batches.models import Batch
from common.choices import PaymentStatus
from common.permissions import (
    can_approve_faculty_compensation_entitlements,
    can_cancel_faculty_compensation_entitlements,
    can_draft_faculty_compensation_entitlements,
    can_reopen_faculty_compensation_entitlement,
    can_view_faculty_compensation_entitlements,
)

from .faculty_compensation_agreements import business_today
from .models import (
    FacultyCompensationAgreement,
    FacultyCompensationApprovalHistory,
    FacultyCompensationEntitlement,
    FacultyCompensationEntitlementSequence,
    Payment,
)

logger = logging.getLogger(__name__)

MONEY_QUANTUM = Decimal("0.01")
NOTES_MAX = 2000
REASON_MAX = 2000


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def _require_draft_actor(actor) -> None:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_draft_faculty_compensation_entitlements(actor):
        raise ValidationError(
            "You do not have permission to draft faculty compensation entitlements."
        )


def _normalize_notes(raw: str | None) -> str:
    notes = "" if raw is None else str(raw).strip()
    if len(notes) > NOTES_MAX:
        raise ValidationError({"notes": f"Notes cannot exceed {NOTES_MAX} characters."})
    return notes


def _normalize_reason(raw: str | None, *, required: bool) -> str:
    reason = "" if raw is None else str(raw).strip()
    if required and not reason:
        raise ValidationError({"reason": "A reason is required."})
    if len(reason) > REASON_MAX:
        raise ValidationError({"reason": f"Reason cannot exceed {REASON_MAX} characters."})
    return reason


def allocate_entitlement_number(*, when: date | None = None) -> str:
    """Allocate next FCE-YYYY-#### under row lock. Call inside an open transaction."""
    day = when or business_today()
    year = day.year
    seq = (
        FacultyCompensationEntitlementSequence.objects.select_for_update(of=("self",))
        .filter(year=year)
        .first()
    )
    if seq is None:
        try:
            FacultyCompensationEntitlementSequence.objects.create(year=year, next_value=1)
        except IntegrityError:
            pass
        seq = FacultyCompensationEntitlementSequence.objects.select_for_update(
            of=("self",)
        ).get(year=year)
    if seq.next_value < 1:
        raise ValidationError("Faculty compensation entitlement sequence is invalid.")
    value = int(seq.next_value)
    width = 4 if value <= 9999 else len(str(value))
    number = f"FCE-{year}-{value:0{width}d}"
    if FacultyCompensationEntitlement.objects.filter(entitlement_number=number).exists():
        raise ValidationError(
            f"Entitlement number {number} already exists; refusing allocation."
        )
    seq.next_value = value + 1
    seq.save(update_fields=["next_value", "updated_at"])
    return number


def get_scoped_entitlements(user):
    if not can_view_faculty_compensation_entitlements(user):
        return FacultyCompensationEntitlement.objects.none()
    qs = FacultyCompensationEntitlement.objects.select_related(
        "agreement", "faculty", "centre", "course", "batch", "created_by", "submitted_by"
    )
    return scope_queryset_by_centre(qs, user, field="centre_id")


def compute_percent_collections_base(
    *,
    faculty_id: int,
    course_id: int,
    period_start: date,
    period_end: date,
    batch: Batch | None = None,
) -> tuple[Decimal, int | None]:
    """Sum POSTED payments with non-null batch_at_payment in agreement/batch scope."""
    qs = Payment.objects.filter(
        status=PaymentStatus.POSTED,
        payment_date__gte=period_start,
        payment_date__lte=period_end,
        batch_at_payment__isnull=False,
        batch_at_payment__faculty_id=faculty_id,
        batch_at_payment__course_id=course_id,
    )
    if batch is not None:
        qs = qs.filter(batch_at_payment_id=batch.pk)
    agg = qs.aggregate(total=Sum("amount"), frontier=Max("id"))
    total = agg["total"] or Decimal("0.00")
    return _quantize(total), agg["frontier"]


def calculate_entitlement_amounts(
    *,
    agreement: FacultyCompensationAgreement,
    period_start: date,
    period_end: date,
    batch: Batch | None = None,
) -> tuple[Decimal, Decimal, int | None, str, Decimal | None, Decimal | None]:
    """Return base, calculated, frontier, scheme, fixed_snap, percent_snap."""
    if period_end < period_start:
        raise ValidationError({"period_end": "Period end cannot be before period start."})
    if agreement.status != FacultyCompensationAgreement.Status.ACTIVE:
        raise ValidationError({"agreement": "Select an active compensation configuration."})
    # Period must overlap agreement effective window.
    if period_end < agreement.effective_from:
        raise ValidationError(
            {"period_start": "Period is before the configuration effective start."}
        )
    if agreement.effective_to and period_start > agreement.effective_to:
        raise ValidationError(
            {"period_start": "Period is after the configuration effective end."}
        )
    if batch is not None:
        if batch.faculty_id != agreement.faculty_id:
            raise ValidationError({"batch": "Batch faculty does not match the configuration."})
        if batch.course_id != agreement.course_id:
            raise ValidationError({"batch": "Batch course does not match the configuration."})

    scheme = agreement.scheme
    if scheme == FacultyCompensationAgreement.Scheme.FIXED:
        if agreement.fixed_amount is None or agreement.fixed_amount <= 0:
            raise ValidationError({"agreement": "FIXED configuration has no valid amount."})
        amount = _quantize(agreement.fixed_amount)
        return (
            Decimal("0.00"),
            amount,
            None,
            scheme,
            amount,
            None,
        )

    base, frontier = compute_percent_collections_base(
        faculty_id=agreement.faculty_id,
        course_id=agreement.course_id,
        period_start=period_start,
        period_end=period_end,
        batch=batch,
    )
    rate = agreement.percent_rate
    if rate is None or rate <= 0:
        raise ValidationError({"agreement": "PERCENT configuration has no valid rate."})
    calculated = _quantize(base * rate / Decimal("100"))
    if calculated < MONEY_QUANTUM:
        raise ValidationError(
            {
                "calculated_amount": (
                    "Calculated entitlement is zero for this period. "
                    "Attributed POSTED collections in scope produced no payable amount."
                )
            }
        )
    return base, calculated, frontier, scheme, None, rate


def _record_history(
    *,
    entitlement: FacultyCompensationEntitlement,
    event_type: str,
    actor,
    reason: str = "",
    from_status: str = "",
    to_status: str = "",
    idempotency_key: str | None = None,
) -> FacultyCompensationApprovalHistory:
    return FacultyCompensationApprovalHistory.objects.create(
        entitlement=entitlement,
        event_type=event_type,
        actor=actor,
        reason=reason,
        from_status=from_status,
        to_status=to_status,
        amount_snapshot=entitlement.calculated_amount,
        base_snapshot=entitlement.base_collections_amount,
        submission_version=entitlement.submission_version,
        idempotency_key=idempotency_key,
    )


@transaction.atomic
def create_entitlement_draft(
    *,
    actor,
    agreement: FacultyCompensationAgreement,
    period_start: date,
    period_end: date,
    batch: Batch | None = None,
    notes: str = "",
    idempotency_key: str | None = None,
) -> FacultyCompensationEntitlement:
    _require_draft_actor(actor)
    agreement = (
        FacultyCompensationAgreement.objects.select_related("faculty", "centre", "course")
        .get(pk=agreement.pk)
    )
    require_centre_access(actor, agreement.centre)
    if idempotency_key:
        existing = FacultyCompensationEntitlement.objects.filter(
            idempotency_key=idempotency_key
        ).first()
        if existing:
            return existing

    base, calculated, frontier, scheme, fixed_snap, percent_snap = calculate_entitlement_amounts(
        agreement=agreement,
        period_start=period_start,
        period_end=period_end,
        batch=batch,
    )
    row = FacultyCompensationEntitlement(
        agreement=agreement,
        faculty=agreement.faculty,
        faculty_name_snapshot=agreement.faculty_name_snapshot,
        centre=agreement.centre,
        centre_code_snapshot=agreement.centre_code_snapshot,
        centre_name_snapshot=agreement.centre_name_snapshot,
        course=agreement.course,
        course_name_snapshot=agreement.course_name_snapshot,
        course_code_snapshot=agreement.course_code_snapshot,
        batch=batch,
        batch_number_snapshot=batch.batch_number if batch else "",
        period_start=period_start,
        period_end=period_end,
        scheme_snapshot=scheme,
        agreement_number_snapshot=agreement.agreement_number or "",
        fixed_amount_snapshot=fixed_snap,
        percent_rate_snapshot=percent_snap,
        base_collections_amount=base,
        calculated_amount=calculated,
        base_payment_frontier=frontier,
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.DRAFT,
        notes=_normalize_notes(notes),
        created_by=actor,
        updated_by=actor,
        idempotency_key=idempotency_key,
    )
    row.save()
    _record_history(
        entitlement=row,
        event_type=FacultyCompensationApprovalHistory.EventType.CREATED,
        actor=actor,
        to_status=row.approval_status,
    )
    logger.info(
        "faculty_compensation_entitlement_created id=%s actor_id=%s amount=%s",
        row.pk,
        getattr(actor, "pk", None),
        row.calculated_amount,
    )
    return row


@transaction.atomic
def revise_entitlement_draft(
    *,
    actor,
    entitlement: FacultyCompensationEntitlement,
    period_start: date,
    period_end: date,
    batch: Batch | None = None,
    notes: str = "",
) -> FacultyCompensationEntitlement:
    _require_draft_actor(actor)
    locked = (
        FacultyCompensationEntitlement.objects.select_for_update(of=("self",))
        .select_related("agreement", "centre")
        .get(pk=entitlement.pk)
    )
    if not can_access_centre(actor, locked.centre, allow_inactive_historical=True):
        raise ValidationError("You are not authorized for this centre.")
    if locked.approval_status != FacultyCompensationEntitlement.ApprovalStatus.DRAFT:
        raise ValidationError("Only draft entitlements can be revised.")
    agreement = locked.agreement
    base, calculated, frontier, scheme, fixed_snap, percent_snap = calculate_entitlement_amounts(
        agreement=agreement,
        period_start=period_start,
        period_end=period_end,
        batch=batch,
    )
    from_status = locked.approval_status
    locked.period_start = period_start
    locked.period_end = period_end
    locked.batch = batch
    locked.batch_number_snapshot = batch.batch_number if batch else ""
    locked.scheme_snapshot = scheme
    locked.fixed_amount_snapshot = fixed_snap
    locked.percent_rate_snapshot = percent_snap
    locked.base_collections_amount = base
    locked.calculated_amount = calculated
    locked.base_payment_frontier = frontier
    locked.notes = _normalize_notes(notes)
    locked.updated_by = actor
    locked.save()
    _record_history(
        entitlement=locked,
        event_type=FacultyCompensationApprovalHistory.EventType.REVISED,
        actor=actor,
        from_status=from_status,
        to_status=locked.approval_status,
    )
    return locked


@transaction.atomic
def submit_entitlement(
    *, actor, entitlement: FacultyCompensationEntitlement, reason: str = ""
) -> FacultyCompensationEntitlement:
    _require_draft_actor(actor)
    locked = (
        FacultyCompensationEntitlement.objects.select_for_update(of=("self",))
        .select_related("agreement", "centre", "batch")
        .get(pk=entitlement.pk)
    )
    require_centre_access(actor, locked.centre)
    if locked.approval_status != FacultyCompensationEntitlement.ApprovalStatus.DRAFT:
        if (
            locked.approval_status
            == FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL
        ):
            return locked
        raise ValidationError("Only draft entitlements can be submitted.")

    # Recalculate at submit time for stale-proof snapshot.
    base, calculated, frontier, scheme, fixed_snap, percent_snap = calculate_entitlement_amounts(
        agreement=locked.agreement,
        period_start=locked.period_start,
        period_end=locked.period_end,
        batch=locked.batch,
    )
    from_status = locked.approval_status
    if not locked.entitlement_number:
        locked.entitlement_number = allocate_entitlement_number()
    locked.scheme_snapshot = scheme
    locked.fixed_amount_snapshot = fixed_snap
    locked.percent_rate_snapshot = percent_snap
    locked.base_collections_amount = base
    locked.calculated_amount = calculated
    locked.base_payment_frontier = frontier
    locked.agreement_number_snapshot = locked.agreement.agreement_number or ""
    locked.approval_status = FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL
    locked.submission_version = int(locked.submission_version or 0) + 1
    locked.submitted_at = timezone.now()
    locked.submitted_by = actor
    locked.updated_by = actor
    locked.save()
    _record_history(
        entitlement=locked,
        event_type=FacultyCompensationApprovalHistory.EventType.SUBMITTED,
        actor=actor,
        reason=_normalize_reason(reason, required=False),
        from_status=from_status,
        to_status=locked.approval_status,
    )
    return locked


@transaction.atomic
def withdraw_entitlement(
    *, actor, entitlement: FacultyCompensationEntitlement, reason: str
) -> FacultyCompensationEntitlement:
    _require_draft_actor(actor)
    locked = (
        FacultyCompensationEntitlement.objects.select_for_update(of=("self",))
        .select_related("centre")
        .get(pk=entitlement.pk)
    )
    if not can_access_centre(actor, locked.centre, allow_inactive_historical=True):
        raise ValidationError("You are not authorized for this centre.")
    if (
        locked.approval_status
        != FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL
    ):
        raise ValidationError("Only pending entitlements can be withdrawn.")
    # Creator/submitter or manage-capable actor may withdraw.
    if locked.submitted_by_id not in (None, actor.pk) and locked.created_by_id != actor.pk:
        from common.permissions import can_manage_faculty_compensation_agreements

        if not can_manage_faculty_compensation_agreements(actor):
            raise ValidationError("Only the submitter/creator may withdraw this entitlement.")
    reason_text = _normalize_reason(reason, required=True)
    from_status = locked.approval_status
    locked.approval_status = FacultyCompensationEntitlement.ApprovalStatus.DRAFT
    locked.updated_by = actor
    locked.save(update_fields=["approval_status", "updated_by", "updated_at"])
    _record_history(
        entitlement=locked,
        event_type=FacultyCompensationApprovalHistory.EventType.WITHDRAWN,
        actor=actor,
        reason=reason_text,
        from_status=from_status,
        to_status=locked.approval_status,
    )
    return locked


def preview_entitlement_calculation(
    *,
    agreement: FacultyCompensationAgreement,
    period_start: date,
    period_end: date,
    batch: Batch | None = None,
) -> dict:
    base, calculated, frontier, scheme, fixed_snap, percent_snap = calculate_entitlement_amounts(
        agreement=agreement,
        period_start=period_start,
        period_end=period_end,
        batch=batch,
    )
    return {
        "scheme": scheme,
        "base_collections_amount": base,
        "calculated_amount": calculated,
        "base_payment_frontier": frontier,
        "fixed_amount_snapshot": fixed_snap,
        "percent_rate_snapshot": percent_snap,
    }


def _assert_not_self_decision(actor, entitlement: FacultyCompensationEntitlement) -> None:
    """FC10 / D-P019-16: block creator or submitter from approve/reject."""
    actor_id = getattr(actor, "pk", None)
    if actor_id is None:
        raise ValidationError("Invalid actor.")
    if actor_id in (entitlement.created_by_id, entitlement.submitted_by_id):
        raise ValidationError(
            "You cannot approve or reject an entitlement you created or submitted."
        )


def _require_approve_actor(actor) -> None:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_approve_faculty_compensation_entitlements(actor):
        raise ValidationError(
            "You do not have permission to approve faculty compensation entitlements."
        )


def _has_posted_payouts(entitlement: FacultyCompensationEntitlement) -> bool:
    """B4 payout guard. No payout model in B3 — always False until B4."""
    payouts = getattr(entitlement, "payouts", None)
    if payouts is None:
        return False
    try:
        return payouts.filter(status="POSTED").exists()
    except Exception:  # noqa: BLE001 — payout relation may not exist yet
        return False


@transaction.atomic
def approve_entitlement(
    *,
    actor,
    entitlement: FacultyCompensationEntitlement,
    reason: str = "",
    idempotency_key: str | None = None,
) -> FacultyCompensationEntitlement:
    _require_approve_actor(actor)
    if idempotency_key:
        existing = FacultyCompensationApprovalHistory.objects.filter(
            idempotency_key=idempotency_key,
            event_type=FacultyCompensationApprovalHistory.EventType.APPROVED,
        ).select_related("entitlement").first()
        if existing:
            return existing.entitlement

    locked = (
        FacultyCompensationEntitlement.objects.select_for_update(of=("self",))
        .select_related("agreement", "centre", "batch")
        .get(pk=entitlement.pk)
    )
    require_centre_access(actor, locked.centre, allow_inactive_historical=True)
    _assert_not_self_decision(actor, locked)
    if locked.approval_status != FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL:
        if locked.approval_status == FacultyCompensationEntitlement.ApprovalStatus.APPROVED:
            return locked
        raise ValidationError("Only pending entitlements can be approved.")

    # Stale-proof recalculation at decision time (parity with submit).
    base, calculated, frontier, scheme, fixed_snap, percent_snap = calculate_entitlement_amounts(
        agreement=locked.agreement,
        period_start=locked.period_start,
        period_end=locked.period_end,
        batch=locked.batch,
    )
    from_status = locked.approval_status
    now = timezone.now()
    locked.scheme_snapshot = scheme
    locked.fixed_amount_snapshot = fixed_snap
    locked.percent_rate_snapshot = percent_snap
    locked.base_collections_amount = base
    locked.calculated_amount = calculated
    locked.base_payment_frontier = frontier
    locked.agreement_number_snapshot = locked.agreement.agreement_number or ""
    locked.approval_status = FacultyCompensationEntitlement.ApprovalStatus.APPROVED
    locked.approved_by = actor
    locked.approved_at = now
    locked.rejected_by = None
    locked.rejected_at = None
    locked.rejection_reason = ""
    locked.updated_by = actor
    locked.save()
    _record_history(
        entitlement=locked,
        event_type=FacultyCompensationApprovalHistory.EventType.APPROVED,
        actor=actor,
        reason=_normalize_reason(reason, required=False),
        from_status=from_status,
        to_status=locked.approval_status,
        idempotency_key=idempotency_key,
    )
    logger.info(
        "faculty_compensation_entitlement_approved id=%s actor_id=%s amount=%s",
        locked.pk,
        getattr(actor, "pk", None),
        locked.calculated_amount,
    )
    return locked


@transaction.atomic
def reject_entitlement(
    *,
    actor,
    entitlement: FacultyCompensationEntitlement,
    reason: str,
    idempotency_key: str | None = None,
) -> FacultyCompensationEntitlement:
    _require_approve_actor(actor)
    reason_text = _normalize_reason(reason, required=True)
    if idempotency_key:
        existing = FacultyCompensationApprovalHistory.objects.filter(
            idempotency_key=idempotency_key,
            event_type=FacultyCompensationApprovalHistory.EventType.REJECTED,
        ).select_related("entitlement").first()
        if existing:
            return existing.entitlement

    locked = (
        FacultyCompensationEntitlement.objects.select_for_update(of=("self",))
        .select_related("centre")
        .get(pk=entitlement.pk)
    )
    require_centre_access(actor, locked.centre, allow_inactive_historical=True)
    _assert_not_self_decision(actor, locked)
    if locked.approval_status != FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL:
        if locked.approval_status == FacultyCompensationEntitlement.ApprovalStatus.REJECTED:
            return locked
        raise ValidationError("Only pending entitlements can be rejected.")

    from_status = locked.approval_status
    now = timezone.now()
    locked.approval_status = FacultyCompensationEntitlement.ApprovalStatus.REJECTED
    locked.rejected_by = actor
    locked.rejected_at = now
    locked.rejection_reason = reason_text
    locked.approved_by = None
    locked.approved_at = None
    locked.updated_by = actor
    locked.save()
    _record_history(
        entitlement=locked,
        event_type=FacultyCompensationApprovalHistory.EventType.REJECTED,
        actor=actor,
        reason=reason_text,
        from_status=from_status,
        to_status=locked.approval_status,
        idempotency_key=idempotency_key,
    )
    return locked


@transaction.atomic
def reopen_rejected_entitlement(
    *, actor, entitlement: FacultyCompensationEntitlement, reason: str = ""
) -> FacultyCompensationEntitlement:
    locked = (
        FacultyCompensationEntitlement.objects.select_for_update(of=("self",))
        .select_related("centre")
        .get(pk=entitlement.pk)
    )
    if not can_access_centre(actor, locked.centre, allow_inactive_historical=True):
        raise ValidationError("You are not authorized for this centre.")
    if not can_reopen_faculty_compensation_entitlement(actor, locked):
        raise ValidationError("You cannot reopen this entitlement.")
    if locked.approval_status != FacultyCompensationEntitlement.ApprovalStatus.REJECTED:
        raise ValidationError("Only rejected entitlements can be reopened to draft.")

    from_status = locked.approval_status
    locked.approval_status = FacultyCompensationEntitlement.ApprovalStatus.DRAFT
    locked.updated_by = actor
    locked.save(update_fields=["approval_status", "updated_by", "updated_at"])
    _record_history(
        entitlement=locked,
        event_type=FacultyCompensationApprovalHistory.EventType.REOPENED,
        actor=actor,
        reason=_normalize_reason(reason, required=False),
        from_status=from_status,
        to_status=locked.approval_status,
    )
    return locked


@transaction.atomic
def cancel_approved_entitlement(
    *, actor, entitlement: FacultyCompensationEntitlement, reason: str
) -> FacultyCompensationEntitlement:
    """D-P019-18: Director/Admin cancel APPROVED unpaid entitlements."""
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_cancel_faculty_compensation_entitlements(actor):
        raise ValidationError(
            "You do not have permission to cancel approved entitlements."
        )
    reason_text = _normalize_reason(reason, required=True)
    locked = (
        FacultyCompensationEntitlement.objects.select_for_update(of=("self",))
        .select_related("centre")
        .get(pk=entitlement.pk)
    )
    require_centre_access(actor, locked.centre, allow_inactive_historical=True)
    if locked.approval_status != FacultyCompensationEntitlement.ApprovalStatus.APPROVED:
        raise ValidationError("Only approved entitlements can be cancelled.")
    if _has_posted_payouts(locked):
        raise ValidationError("Cannot cancel an approved entitlement with posted payouts.")

    from_status = locked.approval_status
    now = timezone.now()
    locked.approval_status = FacultyCompensationEntitlement.ApprovalStatus.CANCELLED
    locked.cancelled_by = actor
    locked.cancelled_at = now
    locked.cancellation_reason = reason_text
    locked.updated_by = actor
    locked.save()
    _record_history(
        entitlement=locked,
        event_type=FacultyCompensationApprovalHistory.EventType.CANCELLED,
        actor=actor,
        reason=reason_text,
        from_status=from_status,
        to_status=locked.approval_status,
    )
    return locked
