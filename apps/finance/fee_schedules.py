"""Draft fee schedule configuration services (P017-B2.2+) and activation foundation.

Operational ACTIVE activation remains fail-closed through P017-B2.4 (RC16).
Reconciliation / review-resolution preparation is available; public activation
stays blocked until P017-B2.5 / B2A approval.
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

from common.choices import (
    AdmissionStatus,
    FeeChangeRequestStatus,
    FeeScheduleStatus,
    PaymentStatus,
)
from common.permissions import (
    can_configure_fee_schedules,
    can_resolve_fee_schedule_review,
    can_view_admissions,
)

from .models import FeeChangeRequest, FeeInstallment, FeeSchedule, FeeScheduleReviewEvent, Payment
from .services import ZERO, admission_financial_summary, net_paid, outstanding_balance, quantize_money

logger = logging.getLogger(__name__)

# Hard readiness gate — not env-bypassable (RC16 / OD22). Remains fail-closed until B2A.
SCHEDULE_ACTIVATION_BLOCKED_REASON = (
    "Schedule activation is unavailable until final P017-B2A acceptance. "
    "Installment due/overdue calculations are available; operational ACTIVE "
    "activation stays blocked."
)


@dataclass(frozen=True)
class InstallmentInput:
    amount: Decimal
    due_date: date
    past_due_date_reason: str = ""
    remarks: str = ""
    sequence: int | None = None


def schedule_activation_is_ready() -> bool:
    """Operational activation gate (RC16): remains False throughout P017-B2.4.

    Allocation + review-event models are necessary but not sufficient. An env
    flag alone must never enable incomplete activation (fail-closed).
    """
    from django.apps import apps

    try:
        apps.get_model("finance", "PaymentAllocation")
        apps.get_model("finance", "FeeScheduleBaselinePayment")
        apps.get_model("finance", "FeeScheduleReviewEvent")
    except LookupError:
        return False
    # B2.4 implements reconciliation foundation; operational release waits for B2.5/B2A.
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
    allow_empty: bool = False,
) -> list[InstallmentInput]:
    today = today or _business_today()
    raw = list(installments)
    if not raw:
        if allow_empty:
            return []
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


def _max_approved_fee_change_request_id(admission_id: int) -> int:
    value = (
        FeeChangeRequest.objects.filter(
            admission_id=admission_id,
            status=FeeChangeRequestStatus.APPROVED,
        )
        .order_by("-pk")
        .values_list("pk", flat=True)
        .first()
    )
    return int(value or 0)


def _max_review_event_id(admission_id: int) -> int:
    value = (
        FeeScheduleReviewEvent.objects.filter(admission_id=admission_id)
        .order_by("-pk")
        .values_list("pk", flat=True)
        .first()
    )
    return int(value or 0)


def draft_is_stale(schedule: FeeSchedule, *, summary: dict | None = None) -> bool:
    """True when draft financial basis is no longer current.

    Balance / max-POSTED-id checks are necessary but not sufficient. Durable
    watermarks detect fee-change and review-event history that returns to an
    identical final agreed/paid/outstanding state, and any payment identity
    created after the draft basis max (including later REVERSED payments).
    """
    if summary is None:
        admission = type(schedule.admission).objects.get(pk=schedule.admission_id)
        summary = admission_financial_summary(admission)
    if quantize_money(summary["agreed_fee"]) != schedule.agreed_fee_snapshot:
        return True
    if quantize_money(summary["total_paid"]) != schedule.valid_paid_baseline_snapshot:
        return True
    if quantize_money(summary["outstanding"]) != schedule.outstanding_baseline_snapshot:
        return True

    basis_max = schedule.draft_basis_max_payment_id
    max_any_payment = (
        Payment.objects.filter(admission_id=schedule.admission_id)
        .order_by("-pk")
        .values_list("pk", flat=True)
        .first()
    )
    # Identity frontier: any newer payment PK (POSTED or later REVERSED) is stale.
    if basis_max is not None:
        if (max_any_payment or 0) > int(basis_max):
            return True
    else:
        # Pre-watermark drafts: compare highest POSTED identity only.
        current_posted_max = (
            Payment.objects.filter(
                admission_id=schedule.admission_id, status=PaymentStatus.POSTED
            )
            .order_by("-pk")
            .values_list("pk", flat=True)
            .first()
        )
        if (current_posted_max or None) != (basis_max or None):
            return True

    # Reversal / eligibility change without a new higher PK: POSTED amount sum
    # under the captured identity frontier must still match the draft basis.
    if basis_max:
        still_posted = Payment.objects.filter(
            admission_id=schedule.admission_id,
            status=PaymentStatus.POSTED,
            pk__lte=basis_max,
        )
        posted_sum = quantize_money(
            sum((p.amount for p in still_posted), ZERO)
        )
        if posted_sum != schedule.valid_paid_baseline_snapshot:
            return True

    # Durable fee-change / review watermarks.
    # NULL = pre-0009 legacy draft without a durable frontier: fail closed and
    # require revise/revalidation (do not treat as fresh after identical-final-state history).
    basis_fcr = schedule.draft_basis_max_fee_change_request_id
    if basis_fcr is None:
        return True
    if _max_approved_fee_change_request_id(schedule.admission_id) > int(basis_fcr):
        return True

    basis_review = schedule.draft_basis_max_review_event_id
    if basis_review is None:
        return True
    if _max_review_event_id(schedule.admission_id) > int(basis_review):
        return True

    return False


def _baseline_last_payment_for(admission) -> Payment | None:
    return (
        Payment.objects.filter(admission_id=admission.pk, status=PaymentStatus.POSTED)
        .order_by("-pk")
        .first()
    )


def _max_payment_identity_id(admission) -> int | None:
    """Highest payment PK for the admission (any status) — draft identity frontier."""
    return (
        Payment.objects.filter(admission_id=admission.pk)
        .order_by("-pk")
        .values_list("pk", flat=True)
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
    allow_zero_total = outstanding == ZERO and len(installments) == 0
    if total_scheduled <= ZERO and not allow_zero_total:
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

    basis_payment = _baseline_last_payment_for(admission)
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
        baseline_last_payment=basis_payment,
        draft_basis_max_payment_id=_max_payment_identity_id(admission),
        draft_basis_max_fee_change_request_id=_max_approved_fee_change_request_id(
            admission.pk
        ),
        draft_basis_max_review_event_id=_max_review_event_id(admission.pk),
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
    """Public activation entry point — blocked throughout P017-B2.4 (RC16)."""
    _authorize_configure(user)
    assert_schedule_activation_allowed()
    raise ValidationError(SCHEDULE_ACTIVATION_BLOCKED_REASON)


def prepare_review_replacement_schedule(
    *,
    admission,
    user,
    installments: Iterable[InstallmentInput | dict] | None = None,
    revision_reason: str,
    remarks: str = "",
    expected_outstanding: Decimal | None = None,
    expected_previous_version: int | None = None,
) -> FeeSchedule:
    """Director/Admin: create a DRAFT replacement for a review-required ACTIVE schedule.

    Does not clear review, supersede current, or capture baseline. Empty installments
    are allowed only when authoritative outstanding is exactly 0.00 (BD-Z1).
    """
    from .fee_reconciliation import assert_can_resolve_review, current_schedule_for_reconciliation

    assert_can_resolve_review(user)
    reason = (revision_reason or "").strip()
    if not reason:
        raise ValidationError({"revision_reason": "A revision reason is required."})
    if len(reason) > 2000:
        raise ValidationError(
            {"revision_reason": "Revision reason must be 2000 characters or fewer."}
        )

    with transaction.atomic():
        locked = (
            type(admission)
            .objects.select_for_update()
            .select_related("course", "batch")
            .get(pk=admission.pk)
        )
        current = current_schedule_for_reconciliation(locked)
        if current is None:
            raise ValidationError("No operational schedule requires review resolution.")
        current = FeeSchedule.objects.select_for_update(of=("self",)).get(pk=current.pk)
        if not current.review_required:
            raise ValidationError("The current schedule does not require financial review.")
        if (
            expected_previous_version is not None
            and current.version != expected_previous_version
        ):
            raise ValidationError(
                "The current schedule changed. Reload and prepare the revision again."
            )

        existing_draft = (
            FeeSchedule.objects.select_for_update()
            .filter(admission_id=locked.pk, status=FeeScheduleStatus.DRAFT)
            .order_by("-version", "-id")
            .first()
        )
        if existing_draft is not None:
            raise ValidationError(
                "A draft schedule already exists. Revise or discard it before preparing "
                "a review replacement."
            )

        summary = admission_financial_summary(locked)
        outstanding = summary["outstanding"]
        rows_raw = list(installments or [])
        allow_empty = outstanding == ZERO
        if allow_empty and not rows_raw:
            cleaned_rows = []
        else:
            if outstanding <= ZERO and rows_raw:
                raise ValidationError(
                    "Outstanding is zero; do not create installments. Submit an empty "
                    "replacement schedule."
                )
            if outstanding > ZERO and not rows_raw:
                raise ValidationError(
                    "At least one installment is required when outstanding is positive."
                )
            cleaned_rows = validate_installment_inputs(
                rows_raw, allow_empty=allow_empty
            )

        if expected_outstanding is not None and quantize_money(expected_outstanding) != outstanding:
            raise ValidationError(
                {
                    "expected_outstanding": (
                        "Outstanding balance changed since this form was opened. "
                        f"Current outstanding is ₹{outstanding}."
                    )
                }
            )

        version = _next_version_locked(locked)
        schedule = _persist_draft(
            admission=locked,
            user=user,
            installments=cleaned_rows,
            summary=summary,
            version=version,
            supersedes=current,
            revision_reason=reason,
            remarks=remarks,
            expected_outstanding=outstanding,
        )
        # Explicit: do not clear review on current; do not supersede current yet.
        emit_fee_schedule_audit(
            event="review_replacement_draft_created",
            schedule=schedule,
            user=user,
            metadata={
                "current_schedule_id": current.pk,
                "current_version": current.version,
                "outstanding": str(outstanding),
                "installment_count": len(cleaned_rows),
                "empty_replacement": len(cleaned_rows) == 0,
                "review_still_required": True,
            },
        )
        return schedule


def execute_schedule_activation_transaction(
    *,
    schedule: FeeSchedule,
    user,
    resolution_remarks: str = "",
    allow_synthetic_verification: bool = False,
) -> FeeSchedule:
    """Atomic activation foundation (baseline + supersession + review resolution).

    Not a public operational entry point. Ordinary callers must use
    ``activate_fee_schedule`` which remains fail-closed. Isolated tests may set
    ``allow_synthetic_verification=True``; that flag must never be exposed to views.
    """
    from .fee_allocation import capture_fee_schedule_baseline_payments
    from .fee_reconciliation import (
        assert_can_resolve_review,
        resolve_open_review_events,
    )

    if not allow_synthetic_verification:
        assert_schedule_activation_allowed()
        raise ValidationError(SCHEDULE_ACTIVATION_BLOCKED_REASON)

    assert_can_resolve_review(user)
    remarks = (resolution_remarks or "").strip() or "Synthetic activation verification"

    def _activate() -> FeeSchedule:
        locked_admission = (
            type(schedule.admission)
            .objects.select_for_update(of=("self",))
            .get(pk=schedule.admission_id)
        )
        draft = FeeSchedule.objects.select_for_update(of=("self",)).get(pk=schedule.pk)
        if draft.status != FeeScheduleStatus.DRAFT:
            raise ValidationError("Only DRAFT schedules can be activated.")
        if draft.admission_id != locked_admission.pk:
            raise ValidationError("Schedule admission mismatch.")

        summary = admission_financial_summary(locked_admission)
        if draft_is_stale(draft, summary=summary):
            raise ValidationError(
                "This draft is stale relative to current financial values. "
                "Revalidate or prepare a revised schedule."
            )
        if quantize_money(draft.total_scheduled_amount) > summary["outstanding"]:
            raise ValidationError("Scheduled amount exceeds current outstanding.")
        if (
            summary["outstanding"] == ZERO
            and draft.total_scheduled_amount != ZERO
        ):
            raise ValidationError(
                "Outstanding is zero; only an empty replacement schedule may activate."
            )
        if (
            summary["outstanding"] > ZERO
            and draft.total_scheduled_amount == ZERO
        ):
            raise ValidationError(
                "Outstanding is positive; empty replacement schedule cannot activate."
            )

        prior = None
        if draft.supersedes_id:
            prior = FeeSchedule.objects.select_for_update(of=("self",)).get(
                pk=draft.supersedes_id
            )
        else:
            prior = (
                FeeSchedule.objects.select_for_update(of=("self",))
                .filter(
                    admission_id=locked_admission.pk,
                    status=FeeScheduleStatus.ACTIVE,
                )
                .first()
            )

        list(
            FeeInstallment.objects.select_for_update(of=("self",))
            .filter(schedule_id=draft.pk)
            .order_by("id")
        )

        when = timezone.now()
        # Supersede prior ACTIVE before activating replacement (one-ACTIVE constraint).
        if prior is not None and prior.pk != draft.pk:
            if prior.status == FeeScheduleStatus.ACTIVE or prior.review_required:
                resolve_open_review_events(
                    schedule=prior,
                    user=user,
                    replacement_schedule=draft,
                    remarks=remarks,
                    resolved_at=when,
                )
            prior.status = FeeScheduleStatus.SUPERSEDED
            prior.superseded_at = when
            prior.review_required = False
            prior.review_resolved_by = user
            prior.review_resolved_at = when
            prior.resolution_remarks = remarks
            prior.updated_by = user
            prior.save(
                update_fields=[
                    "status",
                    "superseded_at",
                    "review_required",
                    "review_resolved_by",
                    "review_resolved_at",
                    "resolution_remarks",
                    "updated_by",
                    "updated_at",
                ]
            )

        # Preserve draft snapshots; set activation snapshots separately.
        draft.activation_agreed_fee_snapshot = summary["agreed_fee"]
        draft.activation_valid_paid_baseline_snapshot = summary["total_paid"]
        draft.activation_outstanding_baseline_snapshot = summary["outstanding"]
        draft.status = FeeScheduleStatus.ACTIVE
        draft.activated_at = when
        draft.activated_by = user
        draft.review_required = False
        draft.review_resolved_by = user
        draft.review_resolved_at = when
        draft.resolution_remarks = remarks
        draft.updated_by = user
        draft.save()

        capture_fee_schedule_baseline_payments(
            schedule=draft,
            user=user,
            admission_already_locked=True,
        )

        emit_fee_schedule_audit(
            event="schedule_activated_synthetic",
            schedule=draft,
            user=user,
            metadata={
                "prior_schedule_id": getattr(prior, "pk", None),
                "activation_outstanding": str(summary["outstanding"]),
                "verification_only": True,
            },
        )
        return draft

    # Always open an atomic block (savepoint when nested) so failures roll back
    # supersession / activation / baseline together inside TestCase transactions.
    with transaction.atomic():
        return _activate()


def schedule_display_context(admission, *, user=None) -> dict:
    """Template-safe schedule summary for admission detail / fee dues."""
    from .fee_allocation import current_operational_schedule
    from .fee_installments import build_admission_due_breakdown, build_installment_financial_view

    summary = admission_financial_summary(admission)
    draft = current_draft_schedule(admission)
    active = current_operational_schedule(admission)
    can_configure = bool(user and can_configure_fee_schedules(user))
    eligibility = assess_schedule_eligibility(admission, summary=summary)
    unscheduled = ZERO
    stale = False
    installments = []
    installment_views = []
    if draft is not None:
        installments = list(draft.installments.all())
        unscheduled = quantize_money(
            draft.outstanding_baseline_snapshot - draft.total_scheduled_amount
        )
        stale = draft_is_stale(draft, summary=summary)
        installment_views = [
            build_installment_financial_view(inst, schedule_eligible=False)
            for inst in installments
        ]
    elif active is not None:
        installments = list(
            active.installments.all().order_by("due_date", "sequence", "id")
        )
        for inst in installments:
            inst.schedule = active
        installment_views = [
            build_installment_financial_view(inst) for inst in installments
        ]
    due_breakdown = build_admission_due_breakdown(
        admission, schedule=active, summary=summary
    )
    history_count = FeeSchedule.objects.filter(admission_id=admission.pk).count()
    return {
        "summary": summary,
        "draft": draft,
        "active_schedule": active,
        "installments": installments,
        "installment_views": installment_views,
        "due_breakdown": due_breakdown,
        "unscheduled_at_draft": unscheduled,
        "draft_is_stale": stale,
        "can_configure": can_configure,
        "eligible": eligibility["eligible"],
        "eligibility_reasons": eligibility["reasons"],
        "history_count": history_count,
        "activation_blocked_reason": SCHEDULE_ACTIVATION_BLOCKED_REASON,
        "activation_ready": schedule_activation_is_ready(),
    }
