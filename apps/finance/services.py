"""Payment numbering, balance calculations, and atomic collection."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, DecimalField, Max, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from common.choices import (
    AdmissionPaymentStatus,
    AdmissionStatus,
    FeeChangeRequestStatus,
    PaymentMode,
    PaymentStatus,
)
from common.permissions import (
    can_approve_fee_change,
    can_request_fee_change,
    can_reverse_payments,
)

from .models import FeeChangeRequest, Payment

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
NON_CASH_MODES = {
    PaymentMode.UPI,
    PaymentMode.BANK_TRANSFER,
    PaymentMode.CARD,
}
REFERENCE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._/\-]{0,63}$")


def quantize_money(value) -> Decimal:
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError("Enter a valid amount.") from exc
    return amount.quantize(CENT)


def allocate_payment_number(*, when=None) -> str:
    """Next PAY-YYYY-####(+) for the application-local calendar year.

    Four digits is the minimum padding. Sequences above 9999 continue without
    wrapping (e.g. PAY-2026-10000). Numbers are never reused.
    """
    day = when or timezone.localdate()
    year = day.year
    prefix = f"PAY-{year}-"
    latest = (
        Payment.objects.filter(payment_number__startswith=prefix)
        .aggregate(Max("payment_number"))
        .get("payment_number__max")
    )
    next_number = 1
    if latest:
        try:
            next_number = int(latest.rsplit("-", 1)[-1]) + 1
        except ValueError:
            next_number = (
                Payment.objects.filter(payment_number__startswith=prefix).count() + 1
            )
    width = 4 if next_number <= 9999 else len(str(next_number))
    return f"{prefix}{next_number:0{width}d}"


def normalize_external_reference(value: str) -> str:
    return " ".join((value or "").strip().split())


def posted_payments_qs(admission):
    return Payment.objects.filter(
        admission_id=admission.pk,
        status=PaymentStatus.POSTED,
    )


def net_paid(admission) -> Decimal:
    total = posted_payments_qs(admission).aggregate(total=Sum("amount")).get("total")
    return quantize_money(total or ZERO)


def outstanding_balance(admission, *, paid: Decimal | None = None) -> Decimal:
    paid_amount = net_paid(admission) if paid is None else quantize_money(paid)
    return quantize_money(admission.agreed_fee) - paid_amount


def payment_status_for(admission, *, paid: Decimal | None = None, outstanding: Decimal | None = None):
    agreed = quantize_money(admission.agreed_fee)
    paid_amount = net_paid(admission) if paid is None else quantize_money(paid)
    due = (
        outstanding_balance(admission, paid=paid_amount)
        if outstanding is None
        else quantize_money(outstanding)
    )
    if agreed == ZERO:
        return AdmissionPaymentStatus.NO_FEE_DUE
    if paid_amount <= ZERO:
        return AdmissionPaymentStatus.UNPAID
    if due > ZERO:
        return AdmissionPaymentStatus.PARTIALLY_PAID
    if due == ZERO:
        return AdmissionPaymentStatus.FULLY_PAID
    # Negative outstanding is an inconsistency — surface, do not clamp.
    raise ValidationError(
        f"Inconsistent balance for {admission.admission_number}: "
        f"net paid {paid_amount} exceeds agreed fee {agreed}."
    )


def admission_financial_summary(admission) -> dict:
    paid = net_paid(admission)
    outstanding = outstanding_balance(admission, paid=paid)
    status = payment_status_for(admission, paid=paid, outstanding=outstanding)
    return {
        "agreed_fee": quantize_money(admission.agreed_fee),
        "total_paid": paid,
        "outstanding": outstanding,
        "payment_status": status,
        "payment_status_label": AdmissionPaymentStatus(status).label,
        "has_posted_payments": posted_payments_qs(admission).exists(),
    }


def admission_has_financial_history(admission) -> bool:
    return Payment.objects.filter(admission_id=admission.pk).exists()


def annotate_financials(queryset):
    """Annotate total_paid from POSTED payments to avoid N+1 on list views."""
    from django.db.models import DecimalField, Q, Value
    from django.db.models.functions import Coalesce

    return queryset.annotate(
        annotated_total_paid=Coalesce(
            Sum(
                "payments__amount",
                filter=Q(payments__status=PaymentStatus.POSTED),
            ),
            Value(ZERO),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    )


def financial_summary_from_annotation(admission) -> dict:
    paid = quantize_money(getattr(admission, "annotated_total_paid", None) or ZERO)
    outstanding = quantize_money(admission.agreed_fee) - paid
    status = payment_status_for(admission, paid=paid, outstanding=outstanding)
    return {
        "agreed_fee": quantize_money(admission.agreed_fee),
        "total_paid": paid,
        "outstanding": outstanding,
        "payment_status": status,
        "payment_status_label": AdmissionPaymentStatus(status).label,
    }


def validate_payment_inputs(
    *,
    admission,
    amount,
    mode,
    external_reference,
    payment_date,
    outstanding: Decimal,
) -> tuple[Decimal, str, str]:
    if admission.status != AdmissionStatus.ACTIVE:
        raise ValidationError("Payments cannot be recorded against cancelled admissions.")

    money = quantize_money(amount)
    if money <= ZERO:
        raise ValidationError({"amount": "Payment amount must be greater than zero."})
    if money > outstanding:
        raise ValidationError(
            {
                "amount": (
                    f"Amount exceeds outstanding balance of ₹{outstanding}."
                )
            }
        )

    if mode not in PaymentMode.values:
        raise ValidationError({"mode": "Select a valid payment mode."})

    reference = normalize_external_reference(external_reference)
    if mode in NON_CASH_MODES and not reference:
        raise ValidationError(
            {"external_reference": "Transaction reference is required for non-cash payments."}
        )
    if reference and not REFERENCE_PATTERN.fullmatch(reference):
        raise ValidationError(
            {
                "external_reference": (
                    "Use letters, numbers, spaces, or . _ / - only (max 64 characters)."
                )
            }
        )

    today = timezone.localdate()
    if payment_date is None:
        payment_date = today
    if payment_date > today:
        raise ValidationError({"payment_date": "Payment date cannot be in the future."})
    # Backdated payments are not approved for P015-B1 — current date only.
    if payment_date != today:
        raise ValidationError(
            {
                "payment_date": (
                    "Only today's date is allowed until backdated payment rules are approved."
                )
            }
        )

    return money, mode, reference


def record_payment(
    *,
    admission,
    amount,
    mode,
    payment_date=None,
    external_reference="",
    remarks="",
    user=None,
    idempotency_key=None,
) -> Payment:
    """Atomically lock admission, validate outstanding, allocate number, persist."""
    key = (idempotency_key or "").strip() or None
    if key:
        existing = Payment.objects.filter(idempotency_key=key).first()
        if existing:
            return existing

    last_error = None
    for _ in range(1, 100):
        try:
            with transaction.atomic():
                locked = (
                    type(admission)
                    .objects.select_for_update()
                    .select_related("course", "batch")
                    .get(pk=admission.pk)
                )
                if key:
                    existing = Payment.objects.filter(idempotency_key=key).first()
                    if existing:
                        return existing

                paid = net_paid(locked)
                outstanding = outstanding_balance(locked, paid=paid)
                money, clean_mode, reference = validate_payment_inputs(
                    admission=locked,
                    amount=amount,
                    mode=mode,
                    external_reference=external_reference,
                    payment_date=payment_date,
                    outstanding=outstanding,
                )
                # Snapshot from locked admission only — never from caller/frontend.
                batch_snapshot = locked.batch
                if batch_snapshot is None:
                    raise ValidationError(
                        "Admission has no batch; cannot record a payment without "
                        "payment-time batch attribution."
                    )
                payment = Payment(
                    payment_number=allocate_payment_number(),
                    admission=locked,
                    batch_at_payment=batch_snapshot,
                    amount=money,
                    payment_date=payment_date or timezone.localdate(),
                    mode=clean_mode,
                    external_reference=reference,
                    status=PaymentStatus.POSTED,
                    remarks=(remarks or "").strip(),
                    collected_by=user,
                    idempotency_key=key,
                )
                payment.save()
                return payment
        except IntegrityError as exc:
            last_error = exc
            continue
    raise ValidationError(
        f"Could not save payment with a unique identifier ({last_error})."
    )


ONLINE_MODES = {
    PaymentMode.UPI,
    PaymentMode.BANK_TRANSFER,
    PaymentMode.CARD,
}


def todays_posted_payments(*, on_date=None):
    day = on_date or timezone.localdate()
    return Payment.objects.filter(
        status=PaymentStatus.POSTED,
        payment_date=day,
    )


def todays_collection_summary(*, on_date=None) -> dict:
    """Cash / online / total for POSTED payments on the local payment_date."""
    data = _mode_aggregates(todays_posted_payments(on_date=on_date))
    data["payment_date"] = on_date or timezone.localdate()
    return data


def _mode_aggregates(qs) -> dict:
    aggregates = qs.aggregate(
        total=Coalesce(Sum("amount"), Value(ZERO), output_field=DecimalField()),
        cash=Coalesce(
            Sum("amount", filter=Q(mode=PaymentMode.CASH)),
            Value(ZERO),
            output_field=DecimalField(),
        ),
        online=Coalesce(
            Sum("amount", filter=Q(mode__in=list(ONLINE_MODES))),
            Value(ZERO),
            output_field=DecimalField(),
        ),
        payment_count=Count("id"),
    )
    total = quantize_money(aggregates["total"] or ZERO)
    cash = quantize_money(aggregates["cash"] or ZERO)
    online = quantize_money(aggregates["online"] or ZERO)
    return {
        "total": total,
        "cash": cash,
        "online": online,
        "payment_count": aggregates["payment_count"] or 0,
        "reconciles": cash + online == total,
    }


def todays_unallocated_collections(*, on_date=None) -> dict:
    """POSTED payments with unknown payment-time batch (null snapshot)."""
    qs = todays_posted_payments(on_date=on_date).filter(batch_at_payment__isnull=True)
    data = _mode_aggregates(qs)
    data["label"] = "Unallocated Historical Collections"
    return data


def todays_batch_collections(*, on_date=None) -> list[dict]:
    """Group today's POSTED payments by payment-time batch snapshot.

    Null ``batch_at_payment`` rows are excluded here and reported separately as
    unallocated historical collections. Do not fall back to admission.batch.
    """
    day = on_date or timezone.localdate()
    rows = (
        todays_posted_payments(on_date=day)
        .filter(batch_at_payment__isnull=False)
        .values(
            "batch_at_payment_id",
            "batch_at_payment__batch_number",
            "batch_at_payment__course__name",
        )
        .annotate(
            cash=Coalesce(
                Sum("amount", filter=Q(mode=PaymentMode.CASH)),
                Value(ZERO),
                output_field=DecimalField(),
            ),
            online=Coalesce(
                Sum("amount", filter=Q(mode__in=list(ONLINE_MODES))),
                Value(ZERO),
                output_field=DecimalField(),
            ),
            total=Coalesce(Sum("amount"), Value(ZERO), output_field=DecimalField()),
        )
        .order_by("batch_at_payment__batch_number", "batch_at_payment_id")
    )
    result = []
    for row in rows:
        cash = quantize_money(row["cash"] or ZERO)
        online = quantize_money(row["online"] or ZERO)
        total = quantize_money(row["total"] or ZERO)
        result.append(
            {
                "batch_id": row["batch_at_payment_id"],
                "batch_number": row["batch_at_payment__batch_number"],
                "course_name": row["batch_at_payment__course__name"],
                "cash": cash,
                "online": online,
                "total": total,
                "reconciles": cash + online == total,
                "unallocated": False,
            }
        )
    return result


def collections_reconcile_with_unallocated(
    *,
    summary: dict,
    batch_rows: list[dict],
    unallocated: dict,
) -> bool:
    """Batch-wise attributed + unallocated must equal overall summary totals."""
    attributed_cash = sum((r["cash"] for r in batch_rows), ZERO)
    attributed_online = sum((r["online"] for r in batch_rows), ZERO)
    attributed_total = sum((r["total"] for r in batch_rows), ZERO)
    return (
        attributed_cash + unallocated["cash"] == summary["cash"]
        and attributed_online + unallocated["online"] == summary["online"]
        and attributed_total + unallocated["total"] == summary["total"]
    )


def _local_day_bounds(day):
    """Inclusive start / exclusive end for a local calendar day in aware datetimes."""
    from datetime import datetime, time as dtime, timedelta

    start = timezone.make_aware(datetime.combine(day, dtime.min))
    end = start + timedelta(days=1)
    return start, end


def todays_gross_recorded_collections(*, on_date=None) -> dict:
    """Gross recorded amounts by original payment_date (includes later-reversed)."""
    day = on_date or timezone.localdate()
    data = _mode_aggregates(Payment.objects.filter(payment_date=day))
    data["payment_date"] = day
    data["label"] = "Gross recorded collections"
    return data


def todays_reversals_qs(*, on_date=None):
    """REVERSED payments whose actual reversed_at falls on the local calendar day."""
    day = on_date or timezone.localdate()
    start, end = _local_day_bounds(day)
    return Payment.objects.filter(
        status=PaymentStatus.REVERSED,
        reversed_at__gte=start,
        reversed_at__lt=end,
    )


def todays_reversal_adjustments(*, on_date=None) -> dict:
    """Accounting corrections by reversal timestamp (not outgoing refunds)."""
    day = on_date or timezone.localdate()
    data = _mode_aggregates(todays_reversals_qs(on_date=day))
    data["payment_date"] = day
    data["label"] = "Reversal adjustments"
    return data


def todays_net_recorded_activity(*, on_date=None) -> dict:
    """Gross recorded collections minus same-day reversal adjustments (may be negative)."""
    day = on_date or timezone.localdate()
    gross = todays_gross_recorded_collections(on_date=day)
    adjustments = todays_reversal_adjustments(on_date=day)
    cash = quantize_money(gross["cash"] - adjustments["cash"])
    online = quantize_money(gross["online"] - adjustments["online"])
    total = quantize_money(gross["total"] - adjustments["total"])
    return {
        "payment_date": day,
        "label": "Net recorded financial activity",
        "cash": cash,
        "online": online,
        "total": total,
        "gross": gross,
        "adjustments": adjustments,
        "reconciles": cash + online == total,
        "payment_count": gross["payment_count"],
        "reversal_count": adjustments["payment_count"],
    }


def todays_batch_reversal_adjustments(*, on_date=None) -> list[dict]:
    """Reversal adjustments grouped by original payment-time batch (never current batch)."""
    day = on_date or timezone.localdate()
    rows = (
        todays_reversals_qs(on_date=day)
        .filter(batch_at_payment__isnull=False)
        .values(
            "batch_at_payment_id",
            "batch_at_payment__batch_number",
            "batch_at_payment__course__name",
        )
        .annotate(
            cash=Coalesce(
                Sum("amount", filter=Q(mode=PaymentMode.CASH)),
                Value(ZERO),
                output_field=DecimalField(),
            ),
            online=Coalesce(
                Sum("amount", filter=Q(mode__in=list(ONLINE_MODES))),
                Value(ZERO),
                output_field=DecimalField(),
            ),
            total=Coalesce(Sum("amount"), Value(ZERO), output_field=DecimalField()),
        )
        .order_by("batch_at_payment__batch_number", "batch_at_payment_id")
    )
    result = []
    for row in rows:
        cash = quantize_money(row["cash"] or ZERO)
        online = quantize_money(row["online"] or ZERO)
        total = quantize_money(row["total"] or ZERO)
        result.append(
            {
                "batch_id": row["batch_at_payment_id"],
                "batch_number": row["batch_at_payment__batch_number"],
                "course_name": row["batch_at_payment__course__name"],
                "cash": cash,
                "online": online,
                "total": total,
                "reconciles": cash + online == total,
                "unallocated": False,
            }
        )
    return result


def todays_unallocated_reversal_adjustments(*, on_date=None) -> dict:
    qs = todays_reversals_qs(on_date=on_date).filter(batch_at_payment__isnull=True)
    data = _mode_aggregates(qs)
    data["label"] = "Unallocated Historical Reversal Adjustments"
    return data


def reverse_payment(*, payment, user, reason: str) -> Payment:
    """Director-only full reversal: POSTED → REVERSED with immutable originals."""
    if not can_reverse_payments(user):
        raise ValidationError("You do not have permission to reverse payments.")

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reversal_reason": "A reversal reason is required."})
    if len(clean_reason) > 2000:
        raise ValidationError(
            {"reversal_reason": "Reversal reason must be 2000 characters or fewer."}
        )

    with transaction.atomic():
        # Admission-first locking (consistent with record_payment / fee approval).
        # Lock only the admission row — avoid FOR UPDATE on nullable outer joins (PostgreSQL).
        admission = (
            type(payment.admission)
            .objects.select_for_update(of=("self",))
            .get(pk=payment.admission_id)
        )
        locked = Payment.objects.select_for_update(of=("self",)).get(pk=payment.pk)
        if locked.admission_id != admission.pk:
            raise ValidationError("Payment does not belong to the expected admission.")
        if locked.status != PaymentStatus.POSTED:
            raise ValidationError("Only posted payments can be reversed.")
        if locked.reversed_at or locked.reversed_by_id or locked.reversal_reason:
            raise ValidationError("Payment already has reversal metadata.")

        locked.status = PaymentStatus.REVERSED
        locked.reversed_by = user
        locked.reversed_at = timezone.now()
        locked.reversal_reason = clean_reason
        locked.save(
            update_fields=[
                "status",
                "reversed_by",
                "reversed_at",
                "reversal_reason",
                "updated_at",
            ]
        )
        # Touch admission lock; balances are derived from POSTED payments.
        _ = admission.pk
        return locked


# ---------------------------------------------------------------------------
# P015-B3 / B8 — Fee change request & approval
# ---------------------------------------------------------------------------


def pending_fee_change_for(admission) -> FeeChangeRequest | None:
    return (
        FeeChangeRequest.objects.filter(
            admission_id=admission.pk,
            status=FeeChangeRequestStatus.PENDING,
        )
        .order_by("-requested_at", "-id")
        .first()
    )


def fee_change_request_counts() -> dict:
    """Workspace summary counts from live FeeChangeRequest rows."""
    data = FeeChangeRequest.objects.aggregate(
        pending=Count("id", filter=Q(status=FeeChangeRequestStatus.PENDING)),
        approved=Count("id", filter=Q(status=FeeChangeRequestStatus.APPROVED)),
        rejected=Count("id", filter=Q(status=FeeChangeRequestStatus.REJECTED)),
    )
    return {
        "pending": data["pending"] or 0,
        "approved": data["approved"] or 0,
        "rejected": data["rejected"] or 0,
    }


def validate_proposed_agreed_fee(
    *,
    admission,
    proposed_fee,
    paid: Decimal | None = None,
) -> Decimal:
    """Server-side fee proposal rules (request + approval revalidation)."""
    if admission.status != AdmissionStatus.ACTIVE:
        raise ValidationError("Fee changes are not allowed for cancelled admissions.")

    proposed = quantize_money(proposed_fee)
    if proposed < ZERO:
        raise ValidationError({"proposed_agreed_fee": "Proposed fee cannot be negative."})

    current = quantize_money(admission.agreed_fee)
    if proposed == current:
        raise ValidationError(
            {"proposed_agreed_fee": "Proposed fee must differ from the current agreed fee."}
        )

    paid_amount = net_paid(admission) if paid is None else quantize_money(paid)
    if proposed < paid_amount:
        raise ValidationError(
            {
                "proposed_agreed_fee": (
                    f"Proposed fee cannot be below net collected amount of ₹{paid_amount}."
                )
            }
        )
    return proposed


def assess_fee_change_staleness(request_obj: FeeChangeRequest, admission) -> dict:
    """Describe whether a PENDING request is still financially/approvable."""
    paid = net_paid(admission)
    current_fee = quantize_money(admission.agreed_fee)
    original = quantize_money(request_obj.original_agreed_fee)
    proposed = quantize_money(request_obj.proposed_agreed_fee)
    reasons = []
    if request_obj.status != FeeChangeRequestStatus.PENDING:
        reasons.append("This request is no longer pending.")
    if admission.status != AdmissionStatus.ACTIVE:
        reasons.append("Admission is cancelled.")
    if current_fee != original:
        reasons.append(
            f"Agreed fee changed since request (was ₹{original}, now ₹{current_fee})."
        )
    if proposed < paid:
        reasons.append(
            f"Proposed fee ₹{proposed} is below current net collected ₹{paid}."
        )
    return {
        "is_stale": bool(reasons),
        "reasons": reasons,
        "current_agreed_fee": current_fee,
        "original_agreed_fee": original,
        "proposed_agreed_fee": proposed,
        "total_paid": paid,
        "outstanding": current_fee - paid,
        "proposed_outstanding": proposed - paid,
    }


def apply_agreed_fee_from_approval(*, admission, new_fee, user=None) -> None:
    """Sole authorized write path for post-payment agreed_fee changes.

    Callers must already hold an admission-row lock inside transaction.atomic.
    Does not accept a client-controlled bypass flag.
    """
    admission.agreed_fee = quantize_money(new_fee)
    update_fields = ["agreed_fee", "updated_at"]
    if user is not None and hasattr(admission, "updated_by_id"):
        admission.updated_by = user
        update_fields.append("updated_by")
    admission.save(update_fields=update_fields)


def create_fee_change_request(
    *,
    admission,
    proposed_agreed_fee,
    reason,
    user,
) -> FeeChangeRequest:
    """Counsellor creates a PENDING request; does not mutate Admission.agreed_fee."""
    if not can_request_fee_change(user):
        raise ValidationError("You do not have permission to request a fee change.")

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reason": "A request reason is required."})
    if len(clean_reason) > 2000:
        raise ValidationError({"reason": "Reason must be 2000 characters or fewer."})

    with transaction.atomic():
        locked = (
            type(admission)
            .objects.select_for_update()
            .select_related("course", "batch")
            .get(pk=admission.pk)
        )
        if locked.status != AdmissionStatus.ACTIVE:
            raise ValidationError("Fee changes are not allowed for cancelled admissions.")
        if not admission_has_financial_history(locked):
            raise ValidationError(
                "Fee-change requests apply after payment history exists. "
                "Edit the agreed fee on the admission form before the first payment."
            )
        if pending_fee_change_for(locked):
            raise ValidationError(
                "A pending fee-change request already exists for this admission."
            )

        original = quantize_money(locked.agreed_fee)
        paid = net_paid(locked)
        proposed = validate_proposed_agreed_fee(
            admission=locked,
            proposed_fee=proposed_agreed_fee,
            paid=paid,
        )
        request_obj = FeeChangeRequest(
            admission=locked,
            original_agreed_fee=original,
            proposed_agreed_fee=proposed,
            reason=clean_reason,
            status=FeeChangeRequestStatus.PENDING,
            requested_by=user,
        )
        try:
            request_obj.save()
        except IntegrityError as exc:
            raise ValidationError(
                "A pending fee-change request already exists for this admission."
            ) from exc
        return request_obj


def approve_fee_change_request(
    *,
    request_obj: FeeChangeRequest,
    reviewer,
    review_remarks: str = "",
) -> FeeChangeRequest:
    """Atomic approval: revalidate, update agreed_fee, mark APPROVED."""
    if not can_approve_fee_change(reviewer):
        raise ValidationError("You do not have permission to approve fee changes.")

    remarks = (review_remarks or "").strip()
    if len(remarks) > 2000:
        raise ValidationError({"review_remarks": "Remarks must be 2000 characters or fewer."})

    with transaction.atomic():
        # Admission-first locking order (consistent with record_payment).
        admission = (
            type(request_obj.admission)
            .objects.select_for_update()
            .select_related("course", "batch")
            .get(pk=request_obj.admission_id)
        )
        locked_request = (
            FeeChangeRequest.objects.select_for_update()
            .select_related("requested_by")
            .get(pk=request_obj.pk)
        )

        if locked_request.status != FeeChangeRequestStatus.PENDING:
            raise ValidationError("Only pending fee-change requests can be approved.")

        if locked_request.requested_by_id == reviewer.pk:
            raise ValidationError("You cannot approve a fee-change request you submitted.")

        if admission.status != AdmissionStatus.ACTIVE:
            raise ValidationError(
                "Cannot approve: admission is cancelled. Reject the request instead."
            )

        current_fee = quantize_money(admission.agreed_fee)
        original = quantize_money(locked_request.original_agreed_fee)
        if current_fee != original:
            raise ValidationError(
                "Cannot approve: agreed fee changed since this request was submitted. "
                "Reject the stale request and ask for a new one."
            )

        paid = net_paid(admission)
        proposed = validate_proposed_agreed_fee(
            admission=admission,
            proposed_fee=locked_request.proposed_agreed_fee,
            paid=paid,
        )

        apply_agreed_fee_from_approval(
            admission=admission,
            new_fee=proposed,
            user=reviewer,
        )

        locked_request.status = FeeChangeRequestStatus.APPROVED
        locked_request.reviewed_by = reviewer
        locked_request.reviewed_at = timezone.now()
        locked_request.review_remarks = remarks
        locked_request.save(
            update_fields=[
                "status",
                "reviewed_by",
                "reviewed_at",
                "review_remarks",
            ]
        )
        # Derived payment status must remain consistent after fee revision.
        payment_status_for(admission, paid=paid)
        return locked_request


def reject_fee_change_request(
    *,
    request_obj: FeeChangeRequest,
    reviewer,
    review_remarks: str,
) -> FeeChangeRequest:
    """Reject PENDING request without changing Admission.agreed_fee or payments."""
    if not can_approve_fee_change(reviewer):
        raise ValidationError("You do not have permission to reject fee changes.")

    remarks = (review_remarks or "").strip()
    if not remarks:
        raise ValidationError({"review_remarks": "A rejection reason is required."})
    if len(remarks) > 2000:
        raise ValidationError({"review_remarks": "Remarks must be 2000 characters or fewer."})

    with transaction.atomic():
        admission = (
            type(request_obj.admission)
            .objects.select_for_update()
            .get(pk=request_obj.admission_id)
        )
        locked_request = FeeChangeRequest.objects.select_for_update().get(
            pk=request_obj.pk
        )
        if locked_request.status != FeeChangeRequestStatus.PENDING:
            raise ValidationError("Only pending fee-change requests can be rejected.")

        # Self-rejection of one's own request is not an approval bypass; still
        # disallow self-review for consistency with no-self-approval.
        if locked_request.requested_by_id == reviewer.pk:
            raise ValidationError("You cannot review a fee-change request you submitted.")

        locked_request.status = FeeChangeRequestStatus.REJECTED
        locked_request.reviewed_by = reviewer
        locked_request.reviewed_at = timezone.now()
        locked_request.review_remarks = remarks
        locked_request.save(
            update_fields=[
                "status",
                "reviewed_by",
                "reviewed_at",
                "review_remarks",
            ]
        )
        # Touch admission lock only; fee and payments unchanged.
        _ = admission.pk
        return locked_request
