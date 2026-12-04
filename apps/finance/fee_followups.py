"""Fee follow-up creation, assignment, reassignment and metadata updates (P017-B3.2)."""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from common.choices import (
    AdmissionStatus,
    FeeFollowUpChangeEventType,
    FeeFollowUpPriority,
    FeeFollowUpStatus,
)
from common.permissions import (
    FEE_FOLLOWUP_CREATE_ROLES,
    can_assign_fee_followup,
    can_create_fee_followup,
    can_update_assigned_fee_followup,
    can_view_admissions,
    can_view_fee_followups,
    get_user_role,
)

from .models import (
    FeeFollowUp,
    FeeFollowUpAssignmentHistory,
    FeeFollowUpChangeEvent,
    FeeFollowUpClosureRequest,
    FeeFollowUpInteraction,
    FeeFollowUpInteractionCorrection,
    FeeFollowUpPaymentPromise,
    FeeFollowUpSequence,
)
from .services import net_paid, outstanding_balance, quantize_money

logger = logging.getLogger(__name__)
ZERO = Decimal("0.00")


def business_today(*, as_of: date | None = None) -> date:
    """Asia/Kolkata business date via Django TIME_ZONE (Asia/Kolkata in project settings)."""
    return as_of or timezone.localdate()


def emit_fee_followup_audit(*, event: str, follow_up: FeeFollowUp, user, metadata: dict | None = None):
    """Transactional audit side-effect. Raising rolls back the surrounding atomic block.

    Durable metadata evidence lives on FeeFollowUpChangeEvent / AssignmentHistory.
    Default implementation logs only (audit app has no event model yet).
    """
    meta = metadata or {}
    logger.info(
        "fee_followup_audit event=%s follow_up_id=%s number=%s admission_id=%s "
        "actor_id=%s meta_keys=%s",
        event,
        follow_up.pk,
        follow_up.follow_up_number,
        follow_up.admission_id,
        getattr(user, "pk", None),
        sorted(meta.keys()),
    )


def detect_inactive_followup_owner(follow_up: FeeFollowUp) -> bool:
    """FC05 — dynamic detection; does not mutate ownership."""
    owner = getattr(follow_up, "assigned_to", None)
    if owner is None:
        return True
    return not bool(getattr(owner, "is_active", False))


def latest_change_event_id(follow_up: FeeFollowUp) -> int | None:
    latest = (
        FeeFollowUpChangeEvent.objects.filter(follow_up_id=follow_up.pk)
        .order_by("-id")
        .values_list("id", flat=True)
        .first()
    )
    return latest


def latest_assignment_history_id(follow_up: FeeFollowUp) -> int | None:
    latest = (
        FeeFollowUpAssignmentHistory.objects.filter(follow_up_id=follow_up.pk)
        .order_by("-id")
        .values_list("id", flat=True)
        .first()
    )
    return latest


def get_authorized_followups(user):
    if not can_view_fee_followups(user):
        return FeeFollowUp.objects.none()
    return (
        FeeFollowUp.objects.select_related(
            "admission",
            "admission__course",
            "admission__batch",
            "assigned_to",
            "created_by",
            "updated_by",
        )
        .prefetch_related(
            Prefetch(
                "assignment_history",
                queryset=FeeFollowUpAssignmentHistory.objects.select_related(
                    "previous_assigned_to",
                    "new_assigned_to",
                    "assigned_by",
                ).order_by("assigned_at", "id"),
            ),
            Prefetch(
                "change_events",
                queryset=FeeFollowUpChangeEvent.objects.select_related("changed_by").order_by(
                    "changed_at", "id"
                ),
            ),
            Prefetch(
                "interactions",
                queryset=FeeFollowUpInteraction.objects.select_related(
                    "recorded_by"
                )
                .prefetch_related(
                    Prefetch(
                        "corrections",
                        queryset=FeeFollowUpInteractionCorrection.objects.select_related(
                            "corrected_by"
                        ).order_by("corrected_at", "id"),
                    )
                )
                .order_by("recorded_at", "id"),
            ),
            Prefetch(
                "payment_promises",
                queryset=FeeFollowUpPaymentPromise.objects.select_related(
                    "created_by",
                    "cancelled_by",
                    "replaced_by",
                    "replaced_promise",
                    "source_interaction",
                )
                .prefetch_related("baseline_payments")
                .order_by("-created_at", "-id"),
            ),
            Prefetch(
                "closure_requests",
                queryset=FeeFollowUpClosureRequest.objects.select_related(
                    "requested_by",
                    "decided_by",
                    "withdrawn_by",
                ).order_by("-requested_at", "-id"),
            ),
        )
        .order_by("-created_at", "-id")
    )


def open_follow_up_for_admission(admission) -> FeeFollowUp | None:
    return (
        FeeFollowUp.objects.filter(
            admission_id=admission.pk, status=FeeFollowUpStatus.OPEN
        )
        .select_related("assigned_to")
        .first()
    )


def eligible_owner_queryset():
    return User.objects.filter(
        is_active=True,
        role__in=sorted(FEE_FOLLOWUP_CREATE_ROLES),
    ).order_by("username")


def validate_followup_owner(user, *, actor=None) -> User:
    if user is None or not getattr(user, "pk", None):
        raise ValidationError({"assigned_to": "An assigned staff member is required."})
    try:
        owner = User.objects.get(pk=user.pk)
    except User.DoesNotExist as exc:
        raise ValidationError({"assigned_to": "Selected staff member was not found."}) from exc
    if not owner.is_active:
        raise ValidationError({"assigned_to": "Assigned staff must have an active account."})
    role = get_user_role(owner)
    if role not in FEE_FOLLOWUP_CREATE_ROLES:
        raise ValidationError({"assigned_to": "Selected staff cannot own fee follow-ups."})
    if not can_view_fee_followups(owner) or not can_view_admissions(owner):
        raise ValidationError(
            {"assigned_to": "Selected staff cannot access fee follow-up admissions."}
        )
    return owner


def _authorize_actor(user) -> None:
    if user is None or not getattr(user, "is_authenticated", False):
        raise ValidationError("An authenticated user is required.")
    if not getattr(user, "is_active", False):
        raise ValidationError("Inactive accounts cannot manage fee follow-ups.")


def validate_followup_admission(admission, *, actor) -> Admission:
    _authorize_actor(actor)
    if not can_create_fee_followup(actor):
        raise ValidationError("You do not have permission to create fee follow-ups.")
    if not can_view_admissions(actor):
        raise ValidationError("You do not have permission to access this admission.")
    if admission is None or not getattr(admission, "pk", None):
        raise ValidationError("A valid admission is required.")
    if admission.status != AdmissionStatus.ACTIVE:
        raise ValidationError("Fee follow-ups can only be created for active admissions.")
    try:
        paid = net_paid(admission)
        outstanding = outstanding_balance(admission, paid=paid)
    except ValidationError as exc:
        raise ValidationError(
            "This admission has a financial integrity issue and cannot receive a follow-up."
        ) from exc
    if outstanding <= ZERO:
        raise ValidationError(
            "A fee follow-up cannot be created when actual outstanding is zero."
        )
    if FeeFollowUp.objects.filter(
        admission_id=admission.pk, status=FeeFollowUpStatus.OPEN
    ).exists():
        raise ValidationError(
            "This admission already has an open fee follow-up."
        )
    return admission


def _validate_priority(priority: str) -> str:
    valid = {c.value for c in FeeFollowUpPriority}
    if priority not in valid:
        raise ValidationError({"priority": "Select a valid priority."})
    return priority


def _validate_next_date(next_date: date | None, *, past_date_reason: str, today: date) -> tuple[date, str]:
    if next_date is None:
        raise ValidationError({"next_follow_up_date": "A next follow-up date is required."})
    if not isinstance(next_date, date):
        raise ValidationError({"next_follow_up_date": "Enter a valid next follow-up date."})
    reason = (past_date_reason or "").strip()
    if next_date < today:
        if not reason:
            raise ValidationError(
                {
                    "past_date_reason": (
                        "A reason is required when the next follow-up date is before today."
                    )
                }
            )
    else:
        reason = ""
    return next_date, reason


def _enforce_fc01_assignment(*, actor, assigned_to: User) -> User:
    if can_assign_fee_followup(actor):
        return assigned_to
    if assigned_to.pk != actor.pk:
        raise ValidationError(
            {
                "assigned_to": (
                    "Non-management creators may assign the follow-up only to themselves."
                )
            }
        )
    return assigned_to


def allocate_followup_number(*, when: date | None = None) -> str:
    """Allocate next FUP-YYYY-####(+) under row lock. Call inside an open transaction.

    Four-digit minimum padding; values above 9999 retain full digits. Year uses
    Asia/Kolkata local date. Safe concurrent first-year initialization via unique year
    + IntegrityError retry. Does not claim PostgreSQL proof from SQLite tests.
    """
    day = when or business_today()
    year = day.year
    seq = (
        FeeFollowUpSequence.objects.select_for_update(of=("self",))
        .filter(year=year)
        .first()
    )
    if seq is None:
        try:
            FeeFollowUpSequence.objects.create(year=year, next_value=1)
        except IntegrityError:
            pass
        seq = FeeFollowUpSequence.objects.select_for_update(of=("self",)).get(year=year)
    if seq.next_value < 1:
        raise ValidationError("Follow-up sequence next_value is invalid.")
    value = int(seq.next_value)
    width = 4 if value <= 9999 else len(str(value))
    number = f"FUP-{year}-{value:0{width}d}"
    if FeeFollowUp.objects.filter(follow_up_number=number).exists():
        raise ValidationError(
            f"Follow-up number {number} already exists; refusing allocation."
        )
    seq.next_value = value + 1
    seq.save(update_fields=["next_value", "updated_at"])
    return number


def create_fee_followup(
    *,
    admission: Admission,
    actor,
    assigned_to: User,
    priority: str,
    next_follow_up_date: date,
    past_date_reason: str = "",
    business_date: date | None = None,
) -> FeeFollowUp:
    """Authoritative manual follow-up creation (FU01/FU02/FU04/FU10 + FC01–FC03)."""
    _authorize_actor(actor)
    if not can_create_fee_followup(actor):
        raise ValidationError("You do not have permission to create fee follow-ups.")

    today = business_today(as_of=business_date)
    priority = _validate_priority(priority)
    next_date, past_reason = _validate_next_date(
        next_follow_up_date, past_date_reason=past_date_reason, today=today
    )
    owner = validate_followup_owner(assigned_to, actor=actor)
    owner = _enforce_fc01_assignment(actor=actor, assigned_to=owner)

    # Pre-checks without locks for fast rejection (duplicated under lock).
    validate_followup_admission(admission, actor=actor)

    try:
        with transaction.atomic():
            locked_admission = (
                Admission.objects.select_for_update(of=("self",)).get(pk=admission.pk)
            )
            validate_followup_admission(locked_admission, actor=actor)
            owner = validate_followup_owner(owner, actor=actor)
            owner = _enforce_fc01_assignment(actor=actor, assigned_to=owner)

            number = allocate_followup_number(when=today)
            follow_up = FeeFollowUp(
                follow_up_number=number,
                admission=locked_admission,
                assigned_to=owner,
                priority=priority,
                status=FeeFollowUpStatus.OPEN,
                next_follow_up_date=next_date,
                created_by=actor,
                updated_by=actor,
            )
            follow_up.full_clean()
            follow_up.save()

            history = FeeFollowUpAssignmentHistory(
                follow_up=follow_up,
                previous_assigned_to=None,
                new_assigned_to=owner,
                assigned_by=actor,
                assigned_at=timezone.now(),
                reason="Initial assignment",
            )
            history.full_clean()
            history.save()

            if past_reason:
                event = FeeFollowUpChangeEvent(
                    follow_up=follow_up,
                    event_type=FeeFollowUpChangeEventType.CREATED_WITH_PAST_DATE,
                    previous_priority="",
                    new_priority=priority,
                    previous_next_follow_up_date=None,
                    new_next_follow_up_date=next_date,
                    reason=past_reason,
                    changed_by=actor,
                    changed_at=timezone.now(),
                )
                event.full_clean()
                event.save()

            emit_fee_followup_audit(
                event="created",
                follow_up=follow_up,
                user=actor,
                metadata={
                    "priority": priority,
                    "next_follow_up_date": next_date.isoformat(),
                    "past_date": bool(past_reason),
                },
            )
            return follow_up
    except IntegrityError as exc:
        raise ValidationError(
            "This admission already has an open fee follow-up."
        ) from exc


def reassign_fee_followup(
    *,
    follow_up: FeeFollowUp,
    actor,
    new_owner: User,
    reason: str,
    expected_assignment_history_id: int | None,
) -> FeeFollowUp:
    """Management reassignment with mandatory reason (FC04) and stale protection."""
    _authorize_actor(actor)
    if not can_assign_fee_followup(actor):
        raise ValidationError("You do not have permission to reassign fee follow-ups.")
    reason_text = (reason or "").strip()
    if not reason_text:
        raise ValidationError({"reason": "A reassignment reason is required."})

    with transaction.atomic():
        locked_admission = (
            Admission.objects.select_for_update(of=("self",)).get(
                pk=follow_up.admission_id
            )
        )
        locked = (
            FeeFollowUp.objects.select_for_update(of=("self",))
            .select_related("assigned_to")
            .get(pk=follow_up.pk)
        )
        if locked.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to the locked admission.")
        if locked.status != FeeFollowUpStatus.OPEN:
            raise ValidationError("Only open follow-ups can be reassigned.")
        if not can_view_admissions(actor):
            raise ValidationError("You do not have permission to access this admission.")

        current_history_id = latest_assignment_history_id(locked)
        if expected_assignment_history_id != current_history_id:
            raise ValidationError(
                "This follow-up ownership changed since the form was opened. "
                "Reload and review the current owner before reassigning."
            )

        owner = validate_followup_owner(new_owner, actor=actor)
        if owner.pk == locked.assigned_to_id:
            raise ValidationError(
                {"assigned_to": "Select a different owner for reassignment."}
            )

        previous = locked.assigned_to
        locked.assigned_to = owner
        locked.updated_by = actor
        locked.full_clean()
        locked.save(update_fields=["assigned_to", "updated_by", "updated_at"])

        history = FeeFollowUpAssignmentHistory(
            follow_up=locked,
            previous_assigned_to=previous,
            new_assigned_to=owner,
            assigned_by=actor,
            assigned_at=timezone.now(),
            reason=reason_text,
        )
        history.full_clean()
        history.save()

        emit_fee_followup_audit(
            event="reassigned",
            follow_up=locked,
            user=actor,
            metadata={
                "previous_owner_id": previous.pk if previous else None,
                "new_owner_id": owner.pk,
            },
        )
        return locked


def update_fee_followup(
    *,
    follow_up: FeeFollowUp,
    actor,
    priority: str,
    next_follow_up_date: date,
    past_date_reason: str = "",
    expected_change_event_id: int | None,
    business_date: date | None = None,
) -> FeeFollowUp:
    """Authorized priority / next-date metadata update with change-event evidence."""
    _authorize_actor(actor)
    if not can_update_assigned_fee_followup(actor, follow_up=follow_up):
        raise ValidationError("You do not have permission to update this follow-up.")

    today = business_today(as_of=business_date)
    priority = _validate_priority(priority)

    with transaction.atomic():
        locked_admission = (
            Admission.objects.select_for_update(of=("self",)).get(
                pk=follow_up.admission_id
            )
        )
        locked = FeeFollowUp.objects.select_for_update(of=("self",)).get(pk=follow_up.pk)
        if locked.admission_id != locked_admission.pk:
            raise ValidationError("Follow-up does not belong to the locked admission.")
        if locked.status != FeeFollowUpStatus.OPEN:
            raise ValidationError("Closed follow-ups cannot be updated.")
        if not can_update_assigned_fee_followup(actor, follow_up=locked):
            raise ValidationError("You do not have permission to update this follow-up.")

        current_event_id = latest_change_event_id(locked)
        if expected_change_event_id != current_event_id:
            raise ValidationError(
                "This follow-up was updated since the form was opened. "
                "Reload and review the current details before saving."
            )

        old_priority = locked.priority
        old_date = locked.next_follow_up_date
        priority_changed = old_priority != priority
        date_changed = old_date != next_follow_up_date

        if not priority_changed and not date_changed:
            return locked

        past_reason = ""
        if date_changed:
            next_date, past_reason = _validate_next_date(
                next_follow_up_date, past_date_reason=past_date_reason, today=today
            )
        else:
            next_date = old_date

        locked.priority = priority
        locked.next_follow_up_date = next_date
        locked.updated_by = actor
        locked.full_clean()
        locked.save(
            update_fields=["priority", "next_follow_up_date", "updated_by", "updated_at"]
        )

        if priority_changed and date_changed:
            event_type = FeeFollowUpChangeEventType.PRIORITY_AND_NEXT_DATE_CHANGED
            event = FeeFollowUpChangeEvent(
                follow_up=locked,
                event_type=event_type,
                previous_priority=old_priority,
                new_priority=priority,
                previous_next_follow_up_date=old_date,
                new_next_follow_up_date=next_date,
                reason=past_reason,
                changed_by=actor,
                changed_at=timezone.now(),
            )
        elif priority_changed:
            event = FeeFollowUpChangeEvent(
                follow_up=locked,
                event_type=FeeFollowUpChangeEventType.PRIORITY_CHANGED,
                previous_priority=old_priority,
                new_priority=priority,
                previous_next_follow_up_date=None,
                new_next_follow_up_date=None,
                reason="",
                changed_by=actor,
                changed_at=timezone.now(),
            )
        else:
            event = FeeFollowUpChangeEvent(
                follow_up=locked,
                event_type=FeeFollowUpChangeEventType.NEXT_DATE_CHANGED,
                previous_priority="",
                new_priority="",
                previous_next_follow_up_date=old_date,
                new_next_follow_up_date=next_date,
                reason=past_reason,
                changed_by=actor,
                changed_at=timezone.now(),
            )
        event.full_clean()
        event.save()

        emit_fee_followup_audit(
            event="metadata_updated",
            follow_up=locked,
            user=actor,
            metadata={
                "priority_changed": priority_changed,
                "date_changed": date_changed,
                "change_event_id": event.pk,
            },
        )
        return locked
