"""Draft fee schedule configuration services (P017-B2.2).

Operational ACTIVE activation is fail-closed until PaymentAllocation (B2.3)
exists **and** reconciliation (B2.4) is implemented and accepted.
B2.3 adds baseline identity + FIFO allocation models/services; activation
readiness remains False.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Iterable

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from common.choices import AdmissionStatus, FeeScheduleStatus, PaymentStatus
from common.permissions import can_configure_fee_schedules, can_view_admissions

from .models import FeeInstallment, FeeSchedule, Payment
from .services import ZERO, admission_financial_summary, quantize_money

logger = logging.getLogger(__name__)

# Hard readiness gate — not env-bypassable while allocation/reconciliation missing.
SCHEDULE_ACTIVATION_BLOCKED_REASON = (
    "Schedule activation is unavailable until payment allocation and "
    "financial reconciliation are ready."
)


@dataclass(frozen=True)
class InstallmentInput:
    amount: Decimal
    due_date: date
    past_due_date_reason: str = ""
    remarks: str = ""
    sequence: int | None = None


def schedule_activation_is_ready() -> bool:
    """Return True only when allocation + reconciliation integrations exist.

    PaymentAllocation / FeeScheduleBaselinePayment existence (B2.3) is necessary
    but not sufficient. B2.4 reconciliation readiness is also required. An env
    flag alone must never enable incomplete activation (fail-closed).
    """
    from django.apps import apps

    try:
        apps.get_model("finance", "PaymentAllocation")
        apps.get_model("finance", "FeeScheduleBaselinePayment")
    except LookupError:
        return False
    # Models exist (B2.3) but reconciliation (B2.4) is not ready.
    return False


def assert_schedule_activation_allowed() -> None:
    if not schedule_activation_is_ready():
        raise ValidationError(SCHEDULE_ACTIVATION_BLOCKED_REASON)


def emit_fee_schedule_audit(*, event: str, schedule: FeeSchedule, user, metadata: dict | None = None):
    """Transactional audit hook.

    Durable history lives on FeeSchedule / FeeInstallment rows. This hook is the
    mandatory side-effect checkpoint: if it raises, the surrounding atomic
    schedule operation rolls back. Default implementation logs only (audit app
    has no event model yet).
    """
    meta = metadata or {}
    logger.info(
        "fee_schedule_audit event=%s schedule_id=%s admission_id=%s version=%s "
        "status=%s actor_id=%s meta_keys=%s",
        event,
        schedule.pk,
        schedule.admission_id,
        schedule.version,
        schedule.status,
        getattr(user, "pk", None),
        sorted(meta.keys()),
    )


def _authorize_configure(user) -> None:
    if not can_configure_fee_schedules(user):
        raise ValidationError("You do not have permission to configure fee schedules.")
    if not can_view_admissions(user):
        raise ValidationError("You do not have permission to access this admission.")


def _business_today() -> date:
    return timezone.localdate()


def _parse_money(value) -> Decimal:
    try:
        money = quantize_money(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({"amount": "Enter a valid amount."}) from exc
    if money != money:  # NaN
        raise ValidationError({"amount": "Enter a valid amount."})
    return money


def validate_installment_inputs(
    installments: Iterable[InstallmentInput | dict],
    *,
    today: date | None = None,
) -> list[InstallmentInput]:
    today = today or _business_today()
    raw = list(installments)
    if not raw:
        raise ValidationError("At least one installment is required.")

    cleaned: list[InstallmentInput] = []
    for index, item in enumerate(raw, start=1):
        if isinstance(item, InstallmentInput):
            amount = item.amount
            due_date = item.due_date
            reason = item.past_due_date_reason or ""
            remarks = item.remarks or ""
            sequence = item.sequence
        else:
            amount = item.get("amount")
            due_date = item.get("due_date")
            reason = item.get("past_due_date_reason") or ""
            remarks = item.get("remarks") or ""
            sequence = item.get("sequence")

        money = _parse_money(amount)
        if money <= ZERO:
            raise ValidationError(
                {f"installments-{index - 1}-amount": "Installment amount must be greater than zero."}
            )
        if due_date is None:
            raise ValidationError(
                {f"installments-{index - 1}-due_date": "Due date is required."}
            )
        if not isinstance(due_date, date):
            raise ValidationError(
                {f"installments-{index - 1}-due_date": "Enter a valid due date."}
            )

        reason_text = (reason or "").strip()
        if due_date < today and not reason_text:
            raise ValidationError(
                {
                    f"installments-{index - 1}-past_due_date_reason": (
                        "A reason is required when the due date is before today."
                    )
                }
            )
        if len(reason_text) > 2000:
            raise ValidationError(
                {
                    f"installments-{index - 1}-past_due_date_reason": (
                        "Past due date reason must be 2000 characters or fewer."
                    )
                }
            )
        remarks_text = (remarks or "").strip()
        if len(remarks_text) > 2000:
            raise ValidationError(
                {f"installments-{index - 1}-remarks": "Remarks must be 2000 characters or fewer."}
            )

        seq = sequence if sequence is not None else index
        if not isinstance(seq, int) or seq < 1:
            raise ValidationError(
                {f"installments-{index - 1}-sequence": "Installment sequence must be a positive integer."}
            )
        cleaned.append(
            InstallmentInput(
                amount=money,
                due_date=due_date,
                past_due_date_reason=reason_text if due_date < today else "",
                remarks=remarks_text,
                sequence=seq,
            )
        )

    sequences = [row.sequence for row in cleaned]
    if len(sequences) != len(set(sequences)):
        raise ValidationError("Installment sequences must be unique within the schedule.")

    # Deterministic order for persistence and FIFO foundation.
    cleaned.sort(key=lambda row: (row.due_date, row.sequence))
    return cleaned


def assess_schedule_eligibility(admission, *, summary: dict | None = None) -> dict:
    """Return eligibility metadata without mutating state."""
    summary = summary or admission_financial_summary(admission)
    agreed = summary["agreed_fee"]
    outstanding = summary["outstanding"]
    paid = summary["total_paid"]

    reasons = []
    eligible = True
    if admission.status != AdmissionStatus.ACTIVE:
        eligible = False
        reasons.append("Ordinary schedule configuration is only allowed for active admissions.")
    if outstanding < ZERO:
        eligible = False
        reasons.append(
            "Financial integrity exception: valid paid exceeds agreed fee. "
            "Schedule configuration is blocked."
        )
    elif agreed == ZERO:
        eligible = False
        reasons.append("No fee is due for this admission.")
    elif outstanding <= ZERO:
        eligible = False
        reasons.append("This admission is fully paid; a new positive schedule is not allowed.")

    return {
        "eligible": eligible,
        "reasons": reasons,
        "agreed_fee": agreed,
        "total_paid": paid,
        "outstanding": outstanding,
    }


def current_draft_schedule(admission) -> FeeSchedule | None:
    return (
        FeeSchedule.objects.filter(
            admission_id=admission.pk,
            status=FeeScheduleStatus.DRAFT,
        )
        .prefetch_related("installments")
        .order_by("-version", "-id")
        .first()
    )


def schedule_history_qs(admission):
    return (
        FeeSchedule.objects.filter(admission_id=admission.pk)
        .select_related("created_by", "supersedes")
        .prefetch_related("installments")
        .order_by("-version", "-id")
    )


def draft_is_stale(schedule: FeeSchedule, *, summary: dict | None = None) -> bool:
    """True when current authoritative balances differ from draft snapshots."""
    summary = summary or admission_financial_summary(schedule.admission)
    return (
        quantize_money(summary["agreed_fee"]) != schedule.agreed_fee_snapshot
        or quantize_money(summary["total_paid"]) != schedule.valid_paid_baseline_snapshot
        or quantize_money(summary["outstanding"]) != schedule.outstanding_baseline_snapshot
    )


def _baseline_last_payment_for(admission) -> Payment | None:
    return (
        Payment.objects.filter(admission_id=admission.pk, status=PaymentStatus.POSTED)
        .order_by("-pk")
        .first()
    )


def _next_version_locked(admission) -> int:
    current = (
        FeeSchedule.objects.filter(admission_id=admission.pk)
        .aggregate(max_version=Max("version"))
        .get("max_version")
    )
    return int(current or 0) + 1


def _persist_draft(
    *,
    admission,
    user,
    installments: list[InstallmentInput],
    summary: dict,
    version: int,
    supersedes: FeeSchedule | None,
    revision_reason: str,
    remarks: str,
    expected_outstanding: Decimal | None,
) -> FeeSchedule:
    outstanding = quantize_money(summary["outstanding"])
    if expected_outstanding is not None:
        expected = quantize_money(expected_outstanding)
        if expected != outstanding:
            raise ValidationError(
                {
                    "expected_outstanding": (
                        "Outstanding balance changed since this form was opened. "
                        f"Current outstanding is ₹{outstanding}. "
                        "Review the amounts and submit again."
                    )
                }
            )

    total_scheduled = quantize_money(sum((row.amount for row in installments), ZERO))
    if total_scheduled <= ZERO:
        raise ValidationError("Total scheduled amount must be greater than zero.")
    if total_scheduled > outstanding:
        raise ValidationError(
            {
                "__all__": (
                    f"Total scheduled amount ₹{total_scheduled} exceeds current "
                    f"outstanding ₹{outstanding}."
                )
            }
        )

    schedule = FeeSchedule(
        admission=admission,
        version=version,
        status=FeeScheduleStatus.DRAFT,
        supersedes=supersedes,
        revision_reason=(revision_reason or "").strip(),
        agreed_fee_snapshot=quantize_money(summary["agreed_fee"]),
        valid_paid_baseline_snapshot=quantize_money(summary["total_paid"]),
        outstanding_baseline_snapshot=outstanding,
        total_scheduled_amount=total_scheduled,
        baseline_last_payment=_baseline_last_payment_for(admission),
        remarks=(remarks or "").strip(),
        created_by=user,
        updated_by=user,
    )
    schedule.full_clean()
    try:
        schedule.save()
    except IntegrityError as exc:
        raise ValidationError(
            "Could not save the schedule version due to a concurrent update. Try again."
        ) from exc

    for row in installments:
        inst = FeeInstallment(
            schedule=schedule,
            sequence=row.sequence,
            installment_number=f"INST-{row.sequence}",
            amount=row.amount,
            due_date=row.due_date,
            past_due_date_reason=row.past_due_date_reason,
            remarks=row.remarks,
            created_by=user,
        )
        inst.full_clean()
        inst.save()

    return schedule


def create_draft_fee_schedule(
    *,
    admission,
    user,
    installments: Iterable[InstallmentInput | dict],
    remarks: str = "",
    expected_outstanding: Decimal | None = None,
) -> FeeSchedule:
    """Create the first draft schedule for an admission (version 1 or next if none draft)."""
    _authorize_configure(user)
    cleaned_rows = validate_installment_inputs(installments)

    with transaction.atomic():
        locked = (
            type(admission)
            .objects.select_for_update()
            .select_related("course", "batch")
            .get(pk=admission.pk)
        )
        existing_active = (
            FeeSchedule.objects.select_for_update()
            .filter(admission_id=locked.pk, status=FeeScheduleStatus.ACTIVE)
            .first()
        )
        if existing_active is not None:
            raise ValidationError(
                "An unexpected ACTIVE schedule exists. Operational revision is blocked "
                "until allocation and reconciliation are ready."
            )
        existing_draft = (
            FeeSchedule.objects.select_for_update()
            .filter(admission_id=locked.pk, status=FeeScheduleStatus.DRAFT)
            .order_by("-version", "-id")
            .first()
        )
        if existing_draft is not None:
            raise ValidationError(
                "A draft schedule already exists. Use Revise Draft instead of creating another."
            )

        summary = admission_financial_summary(locked)
        eligibility = assess_schedule_eligibility(locked, summary=summary)
        if not eligibility["eligible"]:
            raise ValidationError(eligibility["reasons"][0])

        version = _next_version_locked(locked)
        schedule = _persist_draft(
            admission=locked,
            user=user,
            installments=cleaned_rows,
            summary=summary,
            version=version,
            supersedes=None,
            revision_reason="",
            remarks=remarks,
            expected_outstanding=expected_outstanding,
        )
        emit_fee_schedule_audit(
            event="draft_created",
            schedule=schedule,
            user=user,
            metadata={
                "outstanding": str(schedule.outstanding_baseline_snapshot),
                "total_scheduled": str(schedule.total_scheduled_amount),
                "installment_count": len(cleaned_rows),
                "past_due_count": sum(1 for r in cleaned_rows if r.past_due_date_reason),
            },
        )
        return schedule


def revise_draft_fee_schedule(
    *,
    admission,
    user,
    installments: Iterable[InstallmentInput | dict],
    revision_reason: str,
    expected_previous_version: int | None = None,
    remarks: str = "",
    expected_outstanding: Decimal | None = None,
) -> FeeSchedule:
    """Supersede the current draft and create a replacement draft version."""
    _authorize_configure(user)
    reason = (revision_reason or "").strip()
    if not reason:
        raise ValidationError({"revision_reason": "A revision reason is required."})
    if len(reason) > 2000:
        raise ValidationError(
            {"revision_reason": "Revision reason must be 2000 characters or fewer."}
        )
    cleaned_rows = validate_installment_inputs(installments)

    with transaction.atomic():
        locked = (
            type(admission)
            .objects.select_for_update()
            .select_related("course", "batch")
            .get(pk=admission.pk)
        )
        existing_active = (
            FeeSchedule.objects.select_for_update()
            .filter(admission_id=locked.pk, status=FeeScheduleStatus.ACTIVE)
            .first()
        )
        if existing_active is not None:
            raise ValidationError(
                "An unexpected ACTIVE schedule exists. Operational revision is blocked "
                "until allocation and reconciliation are ready."
            )

        prior = (
            FeeSchedule.objects.select_for_update()
            .filter(admission_id=locked.pk, status=FeeScheduleStatus.DRAFT)
            .order_by("-version", "-id")
            .first()
        )
        if prior is None:
            raise ValidationError("No draft schedule exists to revise.")
        if (
            expected_previous_version is not None
            and prior.version != expected_previous_version
        ):
            raise ValidationError(
                "The draft schedule was changed by another user. Reload and try again."
            )

        # Lock installment rows deterministically before superseding.
        list(
            FeeInstallment.objects.select_for_update()
            .filter(schedule_id=prior.pk)
            .order_by("id")
        )

        summary = admission_financial_summary(locked)
        eligibility = assess_schedule_eligibility(locked, summary=summary)
        if not eligibility["eligible"]:
            raise ValidationError(eligibility["reasons"][0])

        prior.status = FeeScheduleStatus.SUPERSEDED
        prior.superseded_at = timezone.now()
        prior.updated_by = user
        prior.save(update_fields=["status", "superseded_at", "updated_by", "updated_at"])

        version = _next_version_locked(locked)
        schedule = _persist_draft(
            admission=locked,
            user=user,
            installments=cleaned_rows,
            summary=summary,
            version=version,
            supersedes=prior,
            revision_reason=reason,
            remarks=remarks,
            expected_outstanding=expected_outstanding,
        )
        emit_fee_schedule_audit(
            event="draft_revised",
            schedule=schedule,
            user=user,
            metadata={
                "previous_version": prior.version,
                "previous_schedule_id": prior.pk,
                "revision_reason_present": True,
                "outstanding": str(schedule.outstanding_baseline_snapshot),
                "total_scheduled": str(schedule.total_scheduled_amount),
                "installment_count": len(cleaned_rows),
                "past_due_count": sum(1 for r in cleaned_rows if r.past_due_date_reason),
            },
        )
        return schedule


def activate_fee_schedule(*, schedule: FeeSchedule, user) -> FeeSchedule:
    """Fail-closed activation entry point — always blocked in P017-B2.2."""
    _authorize_configure(user)
    assert_schedule_activation_allowed()
    # Unreachable while schedule_activation_is_ready() is False.
    raise ValidationError(SCHEDULE_ACTIVATION_BLOCKED_REASON)


def schedule_display_context(admission, *, user=None) -> dict:
    """Template-safe schedule summary for admission detail / fee dues."""
    summary = admission_financial_summary(admission)
    draft = current_draft_schedule(admission)
    can_configure = bool(user and can_configure_fee_schedules(user))
    eligibility = assess_schedule_eligibility(admission, summary=summary)
    unscheduled = ZERO
    stale = False
    installments = []
    if draft is not None:
        installments = list(draft.installments.all())
        unscheduled = quantize_money(
            draft.outstanding_baseline_snapshot - draft.total_scheduled_amount
        )
        stale = draft_is_stale(draft, summary=summary)
    history_count = FeeSchedule.objects.filter(admission_id=admission.pk).count()
    return {
        "summary": summary,
        "draft": draft,
        "installments": installments,
        "unscheduled_at_draft": unscheduled,
        "draft_is_stale": stale,
        "can_configure": can_configure,
        "eligible": eligibility["eligible"],
        "eligibility_reasons": eligibility["reasons"],
        "history_count": history_count,
        "activation_blocked_reason": SCHEDULE_ACTIVATION_BLOCKED_REASON,
        "activation_ready": schedule_activation_is_ready(),
    }
