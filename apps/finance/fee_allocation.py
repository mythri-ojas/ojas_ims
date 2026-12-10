"""Baseline payment identity and FIFO allocation services (P017-B2.3).

Payment remains the authoritative collection ledger. Allocation rows are
attribution only. Operational ACTIVE activation stays fail-closed until B2.4.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum

from common.choices import (
    FeeScheduleStatus,
    PaymentAllocationStatus,
    PaymentStatus,
)

from .models import (
    FeeInstallment,
    FeeSchedule,
    FeeScheduleBaselinePayment,
    Payment,
    PaymentAllocation,
)
from .services import ZERO, net_paid, outstanding_balance, quantize_money

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BaselineCaptureResult:
    schedule: FeeSchedule
    payments: tuple[Payment, ...]
    valid_paid_baseline: Decimal
    outstanding_baseline: Decimal


@dataclass(frozen=True)
class AllocationLine:
    installment: FeeInstallment
    amount: Decimal


@dataclass(frozen=True)
class AllocationResult:
    payment: Payment
    schedule: FeeSchedule | None
    allocations: tuple[PaymentAllocation, ...]
    allocated_total: Decimal
    unscheduled_applied: Decimal
    skipped_reason: str = ""


def emit_allocation_audit(*, event: str, payment: Payment, user, metadata: dict | None = None):
    """Mandatory transactional audit checkpoint for allocation / baseline.

    Durable history lives on FeeScheduleBaselinePayment / PaymentAllocation.
    If this hook raises, the surrounding atomic operation must roll back.
    """
    meta = metadata or {}
    logger.info(
        "fee_allocation_audit event=%s payment_id=%s admission_id=%s "
        "actor_id=%s meta_keys=%s",
        event,
        getattr(payment, "pk", None),
        getattr(payment, "admission_id", None),
        getattr(user, "pk", None),
        sorted(meta.keys()),
    )


def eligible_posted_payments_for_admission(admission):
    """POSTED payments for an admission by durable identity (pk ascending)."""
    return Payment.objects.filter(
        admission_id=admission.pk,
        status=PaymentStatus.POSTED,
    ).order_by("pk")


def payment_is_schedule_baseline_member(*, payment: Payment, schedule: FeeSchedule) -> bool:
    return FeeScheduleBaselinePayment.objects.filter(
        schedule_id=schedule.pk,
        payment_id=payment.pk,
    ).exists()


def current_operational_schedule(admission) -> FeeSchedule | None:
    return (
        FeeSchedule.objects.filter(
            admission_id=admission.pk,
            status=FeeScheduleStatus.ACTIVE,
        )
        .order_by("-version", "-id")
        .first()
    )


def valid_allocation_qs(*, payment=None, installment=None, schedule=None):
    """ACTIVE allocations whose Payment is still POSTED (defensive validity)."""
    qs = PaymentAllocation.objects.filter(
        status=PaymentAllocationStatus.ACTIVE,
        payment__status=PaymentStatus.POSTED,
    )
    if payment is not None:
        qs = qs.filter(payment_id=payment.pk)
    if installment is not None:
        qs = qs.filter(installment_id=installment.pk)
    if schedule is not None:
        qs = qs.filter(installment__schedule_id=schedule.pk)
    return qs


def allocated_total_for_payment(payment: Payment) -> Decimal:
    total = valid_allocation_qs(payment=payment).aggregate(total=Sum("amount")).get(
        "total"
    )
    return quantize_money(total or ZERO)


def allocated_total_for_installment(installment: FeeInstallment) -> Decimal:
    total = valid_allocation_qs(installment=installment).aggregate(
        total=Sum("amount")
    ).get("total")
    return quantize_money(total or ZERO)


def remaining_installment_amount(installment: FeeInstallment) -> Decimal:
    remaining = quantize_money(installment.amount) - allocated_total_for_installment(
        installment
    )
    if remaining < ZERO:
        raise ValidationError(
            f"Installment {installment.pk} is over-allocated relative to its amount."
        )
    return remaining


def fifo_installments_for_schedule(schedule: FeeSchedule):
    """Deterministic FIFO: due_date → sequence → id."""
    return list(
        FeeInstallment.objects.filter(schedule_id=schedule.pk)
        .select_for_update(of=("self",))
        .order_by("due_date", "sequence", "id")
    )


def capture_fee_schedule_baseline_payments(
    *,
    schedule: FeeSchedule,
    user,
    admission_already_locked: bool = False,
    allow_unactivated_for_verification: bool = False,
) -> BaselineCaptureResult:
    """Capture exact eligible POSTED payment identities for a schedule baseline.

    Ordinary callers must not treat this as operational activation. Default path
    requires an ACTIVE schedule (synthetic fixtures or future activation txn).
    Verification-only path may capture onto a non-ACTIVE schedule without
    changing status or bypassing ``assert_schedule_activation_allowed``.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        raise ValidationError("An authenticated actor is required for baseline capture.")
    if schedule is None or not getattr(schedule, "pk", None):
        raise ValidationError("A persisted fee schedule is required.")

    def _capture() -> BaselineCaptureResult:
        admission_model = type(schedule.admission)
        if admission_already_locked:
            admission = admission_model.objects.get(pk=schedule.admission_id)
        else:
            admission = admission_model.objects.select_for_update(of=("self",)).get(
                pk=schedule.admission_id
            )

        locked_schedule = FeeSchedule.objects.select_for_update(of=("self",)).get(
            pk=schedule.pk
        )
        if locked_schedule.admission_id != admission.pk:
            raise ValidationError("Schedule admission mismatch under lock.")

        if locked_schedule.status != FeeScheduleStatus.ACTIVE:
            if not allow_unactivated_for_verification:
                raise ValidationError(
                    "Baseline capture for operational membership requires an "
                    "ACTIVE schedule. Use the verification-only path only in "
                    "isolated tests; activation remains blocked until B2.4."
                )

        if FeeScheduleBaselinePayment.objects.filter(
            schedule_id=locked_schedule.pk
        ).exists():
            raise ValidationError(
                "Baseline payments are already captured for this schedule version."
            )

        payments = list(eligible_posted_payments_for_admission(admission))
        for payment in payments:
            if payment.admission_id != admission.pk:
                raise ValidationError(
                    "Cross-admission payment cannot join a fee schedule baseline."
                )
            if payment.status != PaymentStatus.POSTED:
                raise ValidationError(
                    "Only POSTED payments may join a fee schedule baseline."
                )

        paid = net_paid(admission)
        outstanding = outstanding_balance(admission, paid=paid)
        agreed = quantize_money(admission.agreed_fee)

        # Stale draft snapshots must not be silently overwritten. Report mismatch
        # so future activation can revalidate (section 11).
        snapshot_mismatch = (
            locked_schedule.agreed_fee_snapshot != agreed
            or locked_schedule.valid_paid_baseline_snapshot != paid
            or locked_schedule.outstanding_baseline_snapshot != outstanding
        )
        if snapshot_mismatch and not allow_unactivated_for_verification:
            raise ValidationError(
                "Schedule baseline snapshots are stale relative to current "
                "authoritative balances. Revalidate before activation."
            )

        rows = [
            FeeScheduleBaselinePayment(
                schedule=locked_schedule,
                payment=payment,
                captured_by=user,
            )
            for payment in payments
        ]
        for row in rows:
            # Cross-record invariant check before insert.
            if row.payment.admission_id != locked_schedule.admission_id:
                raise ValidationError(
                    "Baseline payment must belong to the same admission as the schedule."
                )
            row.full_clean()

        FeeScheduleBaselinePayment.objects.bulk_create(rows)

        highest = payments[-1] if payments else None
        locked_schedule.baseline_last_payment = highest
        # Verification path may refresh snapshots to match capture-time truth
        # without claiming operational activation.
        if allow_unactivated_for_verification and snapshot_mismatch:
            locked_schedule.agreed_fee_snapshot = agreed
            locked_schedule.valid_paid_baseline_snapshot = paid
            locked_schedule.outstanding_baseline_snapshot = outstanding
        locked_schedule.updated_by = user
        locked_schedule.save(
            update_fields=[
                "baseline_last_payment",
                "agreed_fee_snapshot",
                "valid_paid_baseline_snapshot",
                "outstanding_baseline_snapshot",
                "updated_by",
                "updated_at",
            ]
        )

        emit_allocation_audit(
            event="baseline_capture",
            payment=highest or Payment(admission_id=admission.pk),
            user=user,
            metadata={
                "schedule_id": locked_schedule.pk,
                "schedule_version": locked_schedule.version,
                "payment_ids": [p.pk for p in payments],
                "valid_paid_baseline": str(paid),
                "outstanding_baseline": str(outstanding),
                "verification_only": allow_unactivated_for_verification,
            },
        )

        return BaselineCaptureResult(
            schedule=locked_schedule,
            payments=tuple(payments),
            valid_paid_baseline=paid,
            outstanding_baseline=outstanding,
        )

    if transaction.get_connection().in_atomic_block:
        return _capture()
    with transaction.atomic():
        return _capture()


def allocate_payment_fifo(
    *,
    payment: Payment,
    user,
    admission_already_locked: bool = False,
) -> AllocationResult:
    """Allocate a newly posted payment across the current ACTIVE schedule (FIFO).

    No-op when no operational ACTIVE schedule exists, when the payment is a
    baseline member, or when the schedule is review-required (B2.4 decision:
    do not silently allocate against inconsistent commitments; payment collection
    itself is not blocked by this service).
    """
    if payment is None or not getattr(payment, "pk", None):
        raise ValidationError("A persisted payment is required for allocation.")

    def _allocate() -> AllocationResult:
        admission_model = type(payment.admission)
        if admission_already_locked:
            admission = admission_model.objects.get(pk=payment.admission_id)
        else:
            admission = admission_model.objects.select_for_update(of=("self",)).get(
                pk=payment.admission_id
            )

        locked_payment = Payment.objects.select_for_update(of=("self",)).get(
            pk=payment.pk
        )
        if locked_payment.admission_id != admission.pk:
            raise ValidationError("Payment admission mismatch under lock.")
        if locked_payment.status != PaymentStatus.POSTED:
            raise ValidationError("Only POSTED payments are eligible for allocation.")

        # Idempotent: existing allocations for this payment → return them.
        existing = list(
            PaymentAllocation.objects.filter(payment_id=locked_payment.pk)
            .select_related("installment", "installment__schedule")
            .order_by("id")
        )
        if existing:
            schedule = existing[0].installment.schedule
            total = quantize_money(sum((row.amount for row in existing), ZERO))
            return AllocationResult(
                payment=locked_payment,
                schedule=schedule,
                allocations=tuple(existing),
                allocated_total=total,
                unscheduled_applied=ZERO,
                skipped_reason="already_allocated",
            )

        schedule = (
            FeeSchedule.objects.select_for_update(of=("self",))
            .filter(
                admission_id=admission.pk,
                status=FeeScheduleStatus.ACTIVE,
            )
            .order_by("-version", "-id")
            .first()
        )
        if schedule is None:
            return AllocationResult(
                payment=locked_payment,
                schedule=None,
                allocations=(),
                allocated_total=ZERO,
                unscheduled_applied=ZERO,
                skipped_reason="no_operational_schedule",
            )

        if user is None or not getattr(user, "is_authenticated", False):
            raise ValidationError(
                "An authenticated actor is required for payment allocation."
            )

        if schedule.review_required:
            # P017-B2.4 decision: payment collection may succeed; confirmed
            # installment attribution is deferred while review is open.
            emit_allocation_audit(
                event="allocation_skipped_review_required",
                payment=locked_payment,
                user=user,
                metadata={
                    "schedule_id": schedule.pk,
                    "schedule_version": schedule.version,
                },
            )
            return AllocationResult(
                payment=locked_payment,
                schedule=schedule,
                allocations=(),
                allocated_total=ZERO,
                unscheduled_applied=ZERO,
                skipped_reason="review_required",
            )

        if payment_is_schedule_baseline_member(
            payment=locked_payment, schedule=schedule
        ):
            emit_allocation_audit(
                event="allocation_skipped_baseline_member",
                payment=locked_payment,
                user=user,
                metadata={
                    "schedule_id": schedule.pk,
                    "schedule_version": schedule.version,
                },
            )
            return AllocationResult(
                payment=locked_payment,
                schedule=schedule,
                allocations=(),
                allocated_total=ZERO,
                unscheduled_applied=ZERO,
                skipped_reason="baseline_member",
            )

        installments = fifo_installments_for_schedule(schedule)
        # Lock existing allocation rows for these installments deterministically.
        if installments:
            list(
                PaymentAllocation.objects.select_for_update(of=("self",))
                .filter(
                    installment_id__in=[inst.pk for inst in installments],
                    status=PaymentAllocationStatus.ACTIVE,
                )
                .order_by("id")
            )

        available = quantize_money(locked_payment.amount)
        already_on_payment = allocated_total_for_payment(locked_payment)
        remaining_payment = available - already_on_payment
        if remaining_payment < ZERO:
            raise ValidationError(
                "Existing allocations already exceed the payment amount."
            )
        if remaining_payment == ZERO:
            return AllocationResult(
                payment=locked_payment,
                schedule=schedule,
                allocations=(),
                allocated_total=ZERO,
                unscheduled_applied=ZERO,
                skipped_reason="payment_fully_attributed",
            )

        created: list[PaymentAllocation] = []
        for installment in installments:
            if remaining_payment <= ZERO:
                break
            if installment.schedule_id != schedule.pk:
                raise ValidationError("Installment does not belong to the locked schedule.")
            if installment.schedule.admission_id != admission.pk:
                raise ValidationError(
                    "Cross-admission allocation is not permitted."
                )
            rem_inst = remaining_installment_amount(installment)
            if rem_inst <= ZERO:
                continue
            chunk = min(remaining_payment, rem_inst)
            chunk = quantize_money(chunk)
            if chunk < Decimal("0.01"):
                continue
            row = PaymentAllocation(
                payment=locked_payment,
                installment=installment,
                amount=chunk,
                status=PaymentAllocationStatus.ACTIVE,
                created_by=user,
            )
            row.full_clean()
            row.save()
            created.append(row)
            remaining_payment = quantize_money(remaining_payment - chunk)

        allocated_total = quantize_money(
            sum((row.amount for row in created), ZERO)
        )
        if allocated_total > available:
            raise ValidationError(
                "Total allocation cannot exceed the payment amount."
            )

        # Unscheduled remainder stays as unallocated payment amount reducing
        # admission outstanding — no fake installment / no allocation row.
        unscheduled_applied = remaining_payment

        # Aggregate reconciliation checks.
        for installment in {row.installment for row in created}:
            if allocated_total_for_installment(installment) > quantize_money(
                installment.amount
            ):
                raise ValidationError(
                    "Total valid allocation cannot exceed installment amount."
                )
        if allocated_total_for_payment(locked_payment) > available:
            raise ValidationError(
                "Total valid allocation cannot exceed payment amount."
            )

        emit_allocation_audit(
            event="allocation_success",
            payment=locked_payment,
            user=user,
            metadata={
                "schedule_id": schedule.pk,
                "schedule_version": schedule.version,
                "allocated_total": str(allocated_total),
                "unscheduled_applied": str(unscheduled_applied),
                "lines": [
                    {
                        "installment_id": row.installment_id,
                        "amount": str(row.amount),
                    }
                    for row in created
                ],
            },
        )

        return AllocationResult(
            payment=locked_payment,
            schedule=schedule,
            allocations=tuple(created),
            allocated_total=allocated_total,
            unscheduled_applied=unscheduled_applied,
            skipped_reason="",
        )

    try:
        if transaction.get_connection().in_atomic_block:
            return _allocate()
        with transaction.atomic():
            return _allocate()
    except IntegrityError as exc:
        raise ValidationError(
            "Payment allocation could not be persisted (integrity conflict)."
        ) from exc


def scheduled_remaining_for_schedule(schedule: FeeSchedule) -> Decimal:
    installments = FeeInstallment.objects.filter(schedule_id=schedule.pk)
    total = ZERO
    for inst in installments:
        total = quantize_money(total + remaining_installment_amount(inst))
    return total


def unscheduled_outstanding_for_admission(admission, *, schedule: FeeSchedule | None = None) -> Decimal:
    """Authoritative outstanding minus remaining scheduled commitments.

    Unscheduled balance is derived, never stored as a fake installment.
    """
    schedule = schedule or current_operational_schedule(admission)
    outstanding = outstanding_balance(admission)
    if schedule is None:
        return outstanding
    scheduled_remaining = scheduled_remaining_for_schedule(schedule)
    unscheduled = quantize_money(outstanding - scheduled_remaining)
    if unscheduled < ZERO:
        # Over-allocation relative to outstanding is an integrity signal.
        return ZERO
    return unscheduled
