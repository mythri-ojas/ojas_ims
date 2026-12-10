"""Expense approval, rejection, withdraw, reopen, and cancel (P018-B3)."""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.core.centre_memberships import require_centre_access
from apps.core.models import Centre
from common.permissions import (
    can_approve_expenses,
    can_cancel_approved_expense,
    can_reopen_rejected_expense,
    can_withdraw_expense,
)

from .expenses import (
    ZERO,
    _validate_submit_readiness,
    emit_expense_audit,
    get_scoped_expenses,
)
from .models import Expense, ExpenseApprovalHistory

DECISION_EVENTS = frozenset(
    {
        ExpenseApprovalHistory.EventType.APPROVE,
        ExpenseApprovalHistory.EventType.REJECT,
    }
)


def _require_nonempty_reason(reason: str, *, field: str = "reason") -> str:
    value = (reason or "").strip()
    if not value:
        raise ValidationError({field: "A reason is required."})
    return value


def assert_not_self_decision(actor, expense: Expense) -> None:
    actor_id = getattr(actor, "pk", None)
    if actor_id is None:
        raise ValidationError("Invalid actor.")
    if actor_id in (
        expense.created_by_id,
        expense.submitted_by_id,
        expense.incurred_by_id,
    ):
        raise ValidationError(
            "You cannot approve or reject an expense you created, submitted, or incurred."
        )


def write_history(
    *,
    expense: Expense,
    event_type: str,
    from_status: str,
    to_status: str,
    submission_version: int,
    actor,
    reason: str = "",
    idempotency_key: str | None = None,
    metadata: dict | None = None,
) -> ExpenseApprovalHistory:
    return ExpenseApprovalHistory.objects.create(
        expense=expense,
        event_type=event_type,
        from_status=from_status,
        to_status=to_status,
        submission_version=submission_version,
        actor=actor,
        reason=reason or "",
        amount_snapshot=expense.amount,
        centre_id_snapshot=expense.centre_id,
        idempotency_key=idempotency_key or None,
        metadata=metadata or {},
    )


def revalidate_submit_evidence(expense: Expense) -> None:
    _validate_submit_readiness(expense)


def _clear_approval_denorm(expense: Expense) -> None:
    expense.approved_by = None
    expense.approved_at = None
    expense.rejected_by = None
    expense.rejected_at = None
    expense.rejection_reason = ""


def _lock_expense(expense: Expense, *, prefetch_attachments: bool = False) -> Expense:
    qs = Expense.objects.select_for_update()
    if prefetch_attachments:
        qs = qs.prefetch_related("attachments")
    return qs.get(pk=expense.pk)


def _idempotent_decision(
    expense: Expense,
    *,
    idempotency_key: str | None,
    expected_event: str,
) -> Expense | None:
    if not idempotency_key:
        return None
    row = ExpenseApprovalHistory.objects.filter(idempotency_key=idempotency_key).first()
    if row is None:
        return None
    if row.expense_id != expense.pk:
        raise ValidationError("Idempotency key is already used for another expense.")
    if row.event_type != expected_event:
        raise ValidationError("Conflicting decision for this idempotency key.")
    expense.refresh_from_db()
    return expense


def _conflicting_decision_on_version(expense: Expense, *, expected_event: str) -> None:
    version = expense.submission_version
    if version <= 0:
        return
    prior = expense.approval_history.filter(
        submission_version=version,
        event_type__in=DECISION_EVENTS,
    ).exclude(event_type=expected_event)
    if prior.exists():
        raise ValidationError(
            "A conflicting approval decision already exists for this submission."
        )


def record_submit_history(
    *,
    actor,
    expense: Expense,
    from_status: str,
    submission_version: int,
) -> ExpenseApprovalHistory:
    return write_history(
        expense=expense,
        event_type=ExpenseApprovalHistory.EventType.SUBMIT,
        from_status=from_status,
        to_status=Expense.ApprovalStatus.PENDING_APPROVAL,
        submission_version=submission_version,
        actor=actor,
        reason="",
    )


def get_pending_approvals(user):
    if not can_approve_expenses(user):
        return Expense.objects.none()
    qs = (
        get_scoped_expenses(user)
        .filter(approval_status=Expense.ApprovalStatus.PENDING_APPROVAL)
        .order_by("submitted_at", "id")
    )
    return qs


def expense_approval_summary_stats(user) -> dict:
    qs = get_scoped_expenses(user)
    agg = qs.aggregate(
        pending_count=Count(
            "id", filter=Q(approval_status=Expense.ApprovalStatus.PENDING_APPROVAL)
        ),
        pending_amount=Sum(
            "amount",
            filter=Q(approval_status=Expense.ApprovalStatus.PENDING_APPROVAL),
        ),
        approved_count=Count(
            "id", filter=Q(approval_status=Expense.ApprovalStatus.APPROVED)
        ),
        approved_amount=Sum(
            "amount",
            filter=Q(approval_status=Expense.ApprovalStatus.APPROVED),
        ),
        rejected_count=Count(
            "id", filter=Q(approval_status=Expense.ApprovalStatus.REJECTED)
        ),
    )
    pending_amount = agg.get("pending_amount") or ZERO
    approved_amount = agg.get("approved_amount") or ZERO
    return {
        "pending_count": agg["pending_count"] or 0,
        "pending_amount": pending_amount,
        "approved_count": agg["approved_count"] or 0,
        "approved_amount": approved_amount,
        "rejected_count": agg["rejected_count"] or 0,
    }


@transaction.atomic
def withdraw_expense(*, actor, expense: Expense, reason: str) -> Expense:
    expense.refresh_from_db()
    if not can_withdraw_expense(actor, expense):
        raise ValidationError("You cannot withdraw this expense.")
    reason = _require_nonempty_reason(reason)
    Centre.objects.select_for_update().get(pk=expense.centre_id)
    locked = _lock_expense(expense)
    if locked.approval_status != Expense.ApprovalStatus.PENDING_APPROVAL:
        raise ValidationError("Only pending expenses can be withdrawn.")
    from_status = locked.approval_status
    version = locked.submission_version
    locked.approval_status = Expense.ApprovalStatus.DRAFT
    locked.updated_by = actor
    locked.full_clean()
    locked.save()
    write_history(
        expense=locked,
        event_type=ExpenseApprovalHistory.EventType.WITHDRAW,
        from_status=from_status,
        to_status=Expense.ApprovalStatus.DRAFT,
        submission_version=version,
        actor=actor,
        reason=reason,
    )
    emit_expense_audit(event="withdrawn", expense=locked, user=actor)
    return locked


@transaction.atomic
def approve_expense(
    *,
    actor,
    expense: Expense,
    remarks: str = "",
    idempotency_key: str | None = None,
) -> Expense:
    if not can_approve_expenses(actor):
        raise ValidationError("You do not have permission to approve expenses.")
    existing = _idempotent_decision(
        expense, idempotency_key=idempotency_key, expected_event=ExpenseApprovalHistory.EventType.APPROVE
    )
    if existing is not None:
        return existing
    Centre.objects.select_for_update().get(pk=expense.centre_id)
    require_centre_access(actor, expense.centre, allow_inactive_historical=True)
    locked = _lock_expense(expense, prefetch_attachments=True)
    assert_not_self_decision(actor, locked)
    if locked.approval_status != Expense.ApprovalStatus.PENDING_APPROVAL:
        raise ValidationError("Only pending expenses can be approved.")
    _conflicting_decision_on_version(
        locked, expected_event=ExpenseApprovalHistory.EventType.APPROVE
    )
    revalidate_submit_evidence(locked)
    from_status = locked.approval_status
    version = locked.submission_version
    now = timezone.now()
    locked.approval_status = Expense.ApprovalStatus.APPROVED
    locked.approved_by = actor
    locked.approved_at = now
    locked.rejected_by = None
    locked.rejected_at = None
    locked.rejection_reason = ""
    locked.updated_by = actor
    locked.full_clean()
    locked.save()
    write_history(
        expense=locked,
        event_type=ExpenseApprovalHistory.EventType.APPROVE,
        from_status=from_status,
        to_status=Expense.ApprovalStatus.APPROVED,
        submission_version=version,
        actor=actor,
        reason=(remarks or "").strip(),
        idempotency_key=idempotency_key,
    )
    emit_expense_audit(event="approved", expense=locked, user=actor)
    return locked


@transaction.atomic
def reject_expense(
    *,
    actor,
    expense: Expense,
    reason: str,
    idempotency_key: str | None = None,
) -> Expense:
    if not can_approve_expenses(actor):
        raise ValidationError("You do not have permission to reject expenses.")
    reason = _require_nonempty_reason(reason)
    existing = _idempotent_decision(
        expense, idempotency_key=idempotency_key, expected_event=ExpenseApprovalHistory.EventType.REJECT
    )
    if existing is not None:
        return existing
    Centre.objects.select_for_update().get(pk=expense.centre_id)
    require_centre_access(actor, expense.centre, allow_inactive_historical=True)
    locked = _lock_expense(expense)
    assert_not_self_decision(actor, locked)
    if locked.approval_status != Expense.ApprovalStatus.PENDING_APPROVAL:
        raise ValidationError("Only pending expenses can be rejected.")
    _conflicting_decision_on_version(
        locked, expected_event=ExpenseApprovalHistory.EventType.REJECT
    )
    from_status = locked.approval_status
    version = locked.submission_version
    now = timezone.now()
    locked.approval_status = Expense.ApprovalStatus.REJECTED
    locked.rejected_by = actor
    locked.rejected_at = now
    locked.rejection_reason = reason
    locked.approved_by = None
    locked.approved_at = None
    locked.updated_by = actor
    locked.full_clean()
    locked.save()
    write_history(
        expense=locked,
        event_type=ExpenseApprovalHistory.EventType.REJECT,
        from_status=from_status,
        to_status=Expense.ApprovalStatus.REJECTED,
        submission_version=version,
        actor=actor,
        reason=reason,
        idempotency_key=idempotency_key,
    )
    emit_expense_audit(event="rejected", expense=locked, user=actor)
    return locked


@transaction.atomic
def reopen_rejected_expense(*, actor, expense: Expense, reason: str = "") -> Expense:
    expense.refresh_from_db()
    if not can_reopen_rejected_expense(actor, expense):
        raise ValidationError("You cannot reopen this expense.")
    Centre.objects.select_for_update().get(pk=expense.centre_id)
    locked = _lock_expense(expense)
    if locked.approval_status != Expense.ApprovalStatus.REJECTED:
        raise ValidationError("Only rejected expenses can be reopened to draft.")
    from_status = locked.approval_status
    version = locked.submission_version
    locked.approval_status = Expense.ApprovalStatus.DRAFT
    locked.updated_by = actor
    locked.full_clean()
    locked.save()
    write_history(
        expense=locked,
        event_type=ExpenseApprovalHistory.EventType.REOPEN,
        from_status=from_status,
        to_status=Expense.ApprovalStatus.DRAFT,
        submission_version=version,
        actor=actor,
        reason=(reason or "").strip(),
    )
    emit_expense_audit(event="reopened", expense=locked, user=actor)
    return locked


@transaction.atomic
def cancel_approved_expense(*, actor, expense: Expense, reason: str) -> Expense:
    if not can_cancel_approved_expense(actor):
        raise ValidationError("You do not have permission to cancel approved expenses.")
    reason = _require_nonempty_reason(reason)
    Centre.objects.select_for_update().get(pk=expense.centre_id)
    require_centre_access(actor, expense.centre, allow_inactive_historical=True)
    locked = _lock_expense(expense)
    if locked.approval_status != Expense.ApprovalStatus.APPROVED:
        raise ValidationError("Only approved expenses can be cancelled.")
    from .models import ExpensePayment

    if locked.payments.filter(status=ExpensePayment.Status.POSTED).exists():
        raise ValidationError(
            "Cannot cancel an approved expense with posted payments."
        )
    from_status = locked.approval_status
    version = locked.submission_version
    now = timezone.now()
    locked.approval_status = Expense.ApprovalStatus.CANCELLED
    locked.cancelled_by = actor
    locked.cancelled_at = now
    locked.cancellation_reason = reason
    locked.updated_by = actor
    locked.full_clean()
    locked.save()
    write_history(
        expense=locked,
        event_type=ExpenseApprovalHistory.EventType.CANCEL,
        from_status=from_status,
        to_status=Expense.ApprovalStatus.CANCELLED,
        submission_version=version,
        actor=actor,
        reason=reason,
    )
    emit_expense_audit(event="cancelled", expense=locked, user=actor)
    return locked