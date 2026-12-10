"""Payment numbering, balance calculations, and atomic collection."""

from __future__ import annotations

import logging
import re
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, DecimalField, Max, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from common.branding import get_branding
from common.choices import (
    AdmissionPaymentStatus,
    AdmissionStatus,
    FeeChangeRequestStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)
from common.permissions import (
    can_approve_fee_change,
    can_request_fee_change,
    can_reverse_payments,
)

from .models import FeeChangeRequest, Payment, Receipt, ReceiptSequence

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
NON_CASH_MODES = {
    PaymentMode.UPI,
    PaymentMode.BANK_TRANSFER,
    PaymentMode.CARD,
}
REFERENCE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._/\-]{0,63}$")
logger = logging.getLogger(__name__)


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
    """Atomically lock admission, validate outstanding, allocate number, persist.

    When receipt issuance is active (cutover controls), creates one official MOT
    receipt in the same transaction for newly created payments only.
    Idempotent retries return the existing payment without allocating a new MOT
    (and without backfilling receipts onto historical payments).
    """
    key = (idempotency_key or "").strip() or None
    if key:
        existing = Payment.objects.filter(idempotency_key=key).first()
        if existing:
            # Historical / already-committed payment — never retrospective MOT.
            return existing

    last_error = None
    for _ in range(1, 100):
        try:
            with transaction.atomic():
                locked = (
                    type(admission)
                    .objects.select_for_update(of=("self",))
                    .get(pk=admission.pk)
                )
                locked = (
                    type(admission)
                    .objects.select_related("course", "batch")
                    .get(pk=locked.pk)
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
                # FIFO installment attribution (no-op without ACTIVE schedule).
                # Runs only on newly created payments — idempotent retries return
                # above and never retrospectively allocate historical payments.
                try:
                    from .fee_allocation import allocate_payment_fifo

                    allocate_payment_fifo(
                        payment=payment,
                        user=user,
                        admission_already_locked=True,
                    )
                except ValidationError:
                    raise
                except Exception as exc:
                    raise ValidationError(
                        "Payment could not be recorded because installment "
                        "allocation failed. No payment was saved. If money was "
                        "already received outside the system, reconcile manually "
                        "before retrying."
                    ) from exc
                try:
                    from .fee_reconciliation import record_payment_during_review_event

                    record_payment_during_review_event(
                        admission=locked,
                        payment=payment,
                        user=user,
                        paid_before=paid,
                        outstanding_before=outstanding,
                    )
                except ValidationError:
                    raise
                except Exception as exc:
                    raise ValidationError(
                        "Payment could not be recorded because schedule review "
                        "tracking failed. No payment was saved."
                    ) from exc
                if receipt_issuance_is_active():
                    try:
                        create_official_receipt(
                            payment=payment,
                            user=user,
                            admission_already_locked=True,
                        )
                    except ValidationError:
                        raise
                    except Exception as exc:
                        raise ValidationError(
                            "Payment could not be recorded because official receipt "
                            "issuance failed. No payment was saved. If money was "
                            "already received outside the system, reconcile manually "
                            "before retrying."
                        ) from exc
                paid_after = net_paid(locked)
                outstanding_after = outstanding_balance(locked, paid=paid_after)
                try:
                    from .fee_followup_lifecycle import (
                        evaluate_fee_followup_financial_transition,
                        payment_source_identity,
                    )

                    evaluate_fee_followup_financial_transition(
                        admission=locked,
                        outstanding_before=outstanding,
                        outstanding_after=outstanding_after,
                        source_event_identity=payment_source_identity(payment.pk),
                        financial_actor=user,
                        reason=(remarks or "").strip()
                        or f"Payment {payment.payment_number}",
                    )
                except ValidationError:
                    raise
                except Exception as exc:
                    raise ValidationError(
                        "Payment could not be recorded because fee follow-up "
                        "lifecycle evaluation failed. No payment was saved."
                    ) from exc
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


def void_official_receipt(
    *,
    receipt: Receipt,
    payment: Payment,
    user,
    reason: str,
    voided_at=None,
    authorized_reversal_context: bool = False,
) -> Receipt:
    """Internal ISSUED→VOID transition for official receipts (P016-B4).

    Not a public VOID endpoint. Must run inside ``reverse_payment`` after the
    associated payment is marked REVERSED, with locks already held.

    Preserves MOT number and all financial/identity snapshots. Does not touch
    ReceiptSequence.
    """
    if not authorized_reversal_context:
        raise ValidationError(
            "Official receipts may only be voided through authorized payment reversal."
        )
    if user is None or not getattr(user, "is_authenticated", False):
        raise ValidationError("An authenticated actor is required to void a receipt.")
    if receipt is None or not getattr(receipt, "pk", None):
        raise ValidationError("A valid receipt is required.")
    if payment is None or not getattr(payment, "pk", None):
        raise ValidationError("A valid payment is required.")
    if receipt.payment_id != payment.pk:
        raise ValidationError("Receipt does not belong to the expected payment.")
    if payment.status != PaymentStatus.REVERSED:
        raise ValidationError(
            "Receipt VOID requires the associated payment to be REVERSED."
        )

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError("A VOID reason is required.")
    if len(clean_reason) > 2000:
        raise ValidationError("VOID reason must be 2000 characters or fewer.")

    if receipt.status == ReceiptStatus.VOID:
        raise ValidationError("This receipt is already VOID.")
    if receipt.status != ReceiptStatus.ISSUED:
        raise ValidationError(
            f"Cannot void receipt in status {receipt.status}; expected ISSUED."
        )
    if receipt.voided_at or receipt.voided_by_id or (receipt.void_reason or "").strip():
        raise ValidationError(
            "Inconsistent receipt state: ISSUED receipt already has VOID metadata."
        )

    when = voided_at or timezone.now()
    receipt.status = ReceiptStatus.VOID
    receipt.voided_by = user
    receipt.voided_at = when
    receipt.void_reason = clean_reason
    receipt._allow_official_void_transition = True
    receipt.save(
        update_fields=[
            "status",
            "voided_by",
            "voided_at",
            "void_reason",
            "updated_at",
        ]
    )
    logger.info(
        "receipt_void receipt=%s payment=%s admission=%s actor_id=%s "
        "from=ISSUED to=VOID",
        receipt.receipt_number,
        payment.payment_number,
        getattr(payment, "admission_id", None),
        getattr(user, "pk", None),
    )
    return receipt


def reverse_payment(*, payment, user, reason: str) -> Payment:
    """Director-only full reversal: POSTED → REVERSED with immutable originals.

    When an official ISSUED receipt exists, voids it atomically in the same
    transaction (P016-B4). Lock order: admission → payment → receipt.
    ReceiptSequence is never locked or mutated during reversal.
    """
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

        associated_receipt = None
        try:
            associated_receipt = Receipt.objects.select_for_update(of=("self",)).get(
                payment_id=locked.pk
            )
        except Receipt.DoesNotExist:
            associated_receipt = None

        if associated_receipt is not None:
            if associated_receipt.status == ReceiptStatus.VOID:
                raise ValidationError(
                    "Inconsistent financial state: payment is POSTED but its official "
                    f"receipt {associated_receipt.receipt_number} is already VOID. "
                    "Reversal is blocked until this inconsistency is investigated."
                )
            if associated_receipt.status != ReceiptStatus.ISSUED:
                raise ValidationError(
                    "Inconsistent financial state: associated receipt "
                    f"{associated_receipt.receipt_number} has unexpected status "
                    f"{associated_receipt.status}. Reversal is blocked."
                )
            if (
                associated_receipt.voided_at
                or associated_receipt.voided_by_id
                or (associated_receipt.void_reason or "").strip()
            ):
                raise ValidationError(
                    "Inconsistent financial state: ISSUED receipt already has VOID "
                    "metadata. Reversal is blocked."
                )

        operation_at = timezone.now()
        locked.status = PaymentStatus.REVERSED
        locked.reversed_by = user
        locked.reversed_at = operation_at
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

        if associated_receipt is not None:
            void_official_receipt(
                receipt=associated_receipt,
                payment=locked,
                user=user,
                reason=clean_reason,
                voided_at=operation_at,
                authorized_reversal_context=True,
            )

        # P017-B2.4 reconciliation (allocation reverse + schedule review).
        # Must succeed inside this atomic TX or the whole reversal rolls back.
        # After status flip, net_paid excludes this payment; reconstruct pre-reversal.
        paid_before = quantize_money(net_paid(admission) + quantize_money(locked.amount))
        outstanding_before = outstanding_balance(admission, paid=paid_before)
        try:
            from .fee_reconciliation import flag_schedule_review_for_payment_reversal

            flag_schedule_review_for_payment_reversal(
                admission=admission,
                payment=locked,
                user=user,
                reason=clean_reason,
                paid_before=paid_before,
                outstanding_before=outstanding_before,
                agreed_fee=quantize_money(admission.agreed_fee),
                reversed_at=operation_at,
            )
        except ValidationError:
            raise
        except Exception as exc:
            raise ValidationError(
                "Payment could not be reversed because schedule reconciliation "
                "failed. No payment, receipt, or allocation changes were saved."
            ) from exc

        outstanding_after = outstanding_balance(admission)
        try:
            from .fee_followup_lifecycle import (
                evaluate_fee_followup_financial_transition,
                payment_reversal_source_identity,
            )

            evaluate_fee_followup_financial_transition(
                admission=admission,
                outstanding_before=outstanding_before,
                outstanding_after=outstanding_after,
                source_event_identity=payment_reversal_source_identity(locked.pk),
                financial_actor=user,
                reason=clean_reason,
            )
        except ValidationError:
            raise
        except Exception as exc:
            raise ValidationError(
                "Payment could not be reversed because fee follow-up "
                "lifecycle evaluation failed. No payment changes were saved."
            ) from exc

        logger.info(
            "payment_reversal payment=%s admission=%s actor_id=%s "
            "receipt=%s from=POSTED to=REVERSED",
            locked.payment_number,
            admission.pk,
            getattr(user, "pk", None),
            associated_receipt.receipt_number if associated_receipt else None,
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
        from common.choices import FeeFollowUpReopenReviewStatus, FeeFollowUpStatus

        from .models import FeeFollowUp, FeeFollowUpReopenReview

        paid_locked = net_paid(locked)
        try:
            outstanding_locked = outstanding_balance(locked, paid=paid_locked)
        except ValidationError as exc:
            raise ValidationError(
                "This admission has a financial integrity issue; fee-change "
                "requests cannot be submitted."
            ) from exc
        has_open_followup = FeeFollowUp.objects.filter(
            admission_id=locked.pk,
            status=FeeFollowUpStatus.OPEN,
        ).exists()
        has_pending_reopen = FeeFollowUpReopenReview.objects.filter(
            admission_id=locked.pk,
            status=FeeFollowUpReopenReviewStatus.PENDING,
        ).exists()
        if not (
            admission_has_financial_history(locked)
            or outstanding_locked <= ZERO
            or has_open_followup
            or has_pending_reopen
        ):
            raise ValidationError(
                "Fee-change requests apply after payment history exists, when "
                "outstanding is zero, or while follow-up workflow is active. "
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

        agreed_before = current_fee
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

        try:
            from .fee_reconciliation import flag_schedule_review_for_fee_change

            flag_schedule_review_for_fee_change(
                admission=admission,
                user=reviewer,
                reason=locked_request.reason,
                agreed_before=agreed_before,
                agreed_after=proposed,
                paid=paid,
                source_fee_change_request=locked_request,
                direct=False,
                triggered_at=locked_request.reviewed_at,
            )
        except ValidationError:
            raise
        except Exception as exc:
            raise ValidationError(
                "Fee-change approval could not complete because schedule "
                "reconciliation failed. No fee or review changes were saved."
            ) from exc

        outstanding_before = quantize_money(agreed_before - paid)
        outstanding_after = outstanding_balance(admission, paid=paid)
        try:
            from .fee_followup_lifecycle import (
                evaluate_fee_followup_financial_transition,
                fee_change_source_identity,
                fee_increase_source_identity,
            )

            if proposed < agreed_before:
                source_identity = fee_change_source_identity(locked_request.pk)
            else:
                source_identity = fee_increase_source_identity(locked_request.pk)

            evaluate_fee_followup_financial_transition(
                admission=admission,
                outstanding_before=outstanding_before,
                outstanding_after=outstanding_after,
                source_event_identity=source_identity,
                financial_actor=reviewer,
                reason=locked_request.reason,
            )
        except ValidationError:
            raise
        except Exception as exc:
            raise ValidationError(
                "Fee-change approval could not complete because follow-up "
                "lifecycle evaluation failed. No fee changes were saved."
            ) from exc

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


# ---------------------------------------------------------------------------
# P016 — Official MOT receipt foundation + B2 cutover / issuance controls
# ---------------------------------------------------------------------------

MOT_SEQUENCE_KEY = "MOT"
MOT_PREFIX = "MOT"
MOT_INITIAL_NEXT = 20270
MOT_NUMBER_PATTERN = re.compile(r"^MOT([1-9]\d*)$")
RECEIPT_TEMPLATE_VERSION = "receipt-v1"
UNKNOWN_BATCH_LABEL = ""


def receipt_issuance_is_active() -> bool:
    """Return True only when cutover controls permit MOT allocation.

    - Disabled by default (`RECEIPT_ISSUANCE_ENABLED=False`).
    - Live path: ENABLED + EXTERNAL_REGISTER_VERIFIED + VOID_INTEGRATION_READY.
    - Synthetic/test path: ENABLED + RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED
      (does **not** mark external verification complete).
    - ENABLED alone without live or synthetic clearance → inactive (gate).
    """
    if not getattr(settings, "RECEIPT_ISSUANCE_ENABLED", False):
        return False
    external_ok = getattr(settings, "RECEIPT_EXTERNAL_REGISTER_VERIFIED", False)
    void_ok = getattr(settings, "RECEIPT_VOID_INTEGRATION_READY", False)
    if external_ok and void_ok:
        return True
    if getattr(settings, "RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED", False):
        return True
    return False


def payment_official_receipt(payment) -> Receipt | None:
    """Return the OneToOne official receipt if present, else None."""
    if payment is None or not getattr(payment, "pk", None):
        return None
    try:
        return payment.official_receipt
    except Receipt.DoesNotExist:
        return None


def receipt_live_activation_blocked_reason() -> str | None:
    """Explain why live MOT issuance cannot be activated (None if live-ready)."""
    if not getattr(settings, "RECEIPT_ISSUANCE_ENABLED", False):
        return "Receipt issuance is disabled (RECEIPT_ISSUANCE_ENABLED=False)."
    if not getattr(settings, "RECEIPT_EXTERNAL_REGISTER_VERIFIED", False):
        return (
            "External receipt register verification is pending. Confirm MOT20270 "
            "and higher numbers are clear before live activation."
        )
    if not getattr(settings, "RECEIPT_VOID_INTEGRATION_READY", False):
        return (
            "Automatic receipt VOID on payment reversal is not marked ready "
            "(RECEIPT_VOID_INTEGRATION_READY=False). Do not enable live issuance."
        )
    return None


def format_mot_receipt_number(sequence_value: int) -> str:
    """Build MOT{n} with no fixed digit width (MOT20270, MOT100000, …)."""
    if not isinstance(sequence_value, int) or sequence_value < 1:
        raise ValidationError("Receipt sequence value must be a positive integer.")
    return f"{MOT_PREFIX}{sequence_value}"


def parse_mot_sequence(receipt_number: str) -> int:
    match = MOT_NUMBER_PATTERN.fullmatch((receipt_number or "").strip())
    if not match:
        raise ValidationError("Receipt number must match MOT followed by a positive integer.")
    return int(match.group(1))


def highest_allocated_mot_sequence() -> int | None:
    """Largest MOT integer already present on Receipt rows, or None."""
    highest = None
    for number in Receipt.objects.values_list("receipt_number", flat=True).iterator():
        match = MOT_NUMBER_PATTERN.fullmatch(number or "")
        if not match:
            continue
        value = int(match.group(1))
        if highest is None or value > highest:
            highest = value
    return highest


def detect_mot_collision(*, next_number: int) -> list[str]:
    """Return existing receipt_numbers that conflict with allocating from next_number."""
    conflicts = []
    candidate = format_mot_receipt_number(next_number)
    if Receipt.objects.filter(receipt_number=candidate).exists():
        conflicts.append(candidate)
    # Any stored number whose sequence is already at/above next implies cutover risk.
    highest = highest_allocated_mot_sequence()
    if highest is not None and highest >= next_number:
        for number in Receipt.objects.values_list("receipt_number", flat=True):
            match = MOT_NUMBER_PATTERN.fullmatch(number or "")
            if match and int(match.group(1)) >= next_number and number not in conflicts:
                conflicts.append(number)
    return sorted(conflicts)


def ensure_mot_receipt_sequence(*, initial_next: int = MOT_INITIAL_NEXT) -> ReceiptSequence:
    """Idempotent sequence bootstrap. Never lowers an advanced counter."""
    if initial_next < 1:
        raise ValidationError("Initial MOT next number must be positive.")

    conflicts = detect_mot_collision(next_number=initial_next)
    existing = ReceiptSequence.objects.filter(key=MOT_SEQUENCE_KEY).first()
    if existing is None and conflicts:
        raise ValidationError(
            "Cannot initialize MOT sequence: conflicting receipt numbers already exist: "
            + ", ".join(conflicts)
        )

    seq, created = ReceiptSequence.objects.get_or_create(
        key=MOT_SEQUENCE_KEY,
        defaults={
            "prefix": MOT_PREFIX,
            "next_number": initial_next,
        },
    )
    if created:
        return seq

    # Never reset / overwrite an advanced sequence downward.
    if seq.prefix != MOT_PREFIX:
        raise ValidationError("MOT sequence prefix mismatch.")
    if seq.next_number < initial_next:
        # Existing row somehow below approved start — only bump if no collision at start.
        start_conflicts = detect_mot_collision(next_number=initial_next)
        if start_conflicts:
            raise ValidationError(
                "Cannot raise MOT sequence to approved start; collisions: "
                + ", ".join(start_conflicts)
            )
        seq.next_number = initial_next
        seq.save(update_fields=["next_number", "updated_at"])
    return seq


def validate_receipt_financial_snapshot(
    *,
    payment: Payment,
    previous_valid_paid,
    payment_amount,
    total_valid_paid,
    outstanding,
    agreed_fee,
) -> dict:
    prev = quantize_money(previous_valid_paid)
    current = quantize_money(payment_amount)
    total = quantize_money(total_valid_paid)
    due = quantize_money(outstanding)
    agreed = quantize_money(agreed_fee)

    if current < CENT:
        raise ValidationError({"payment_amount_snapshot": "Payment amount must be at least 0.01."})
    if prev < ZERO or total < ZERO or due < ZERO or agreed < ZERO:
        raise ValidationError("Receipt financial snapshots cannot be negative.")
    if current != quantize_money(payment.amount):
        raise ValidationError("Payment amount snapshot must match the payment amount.")
    if total != quantize_money(prev + current):
        raise ValidationError("Total paid at issuance must equal previous paid plus current payment.")
    if due != quantize_money(agreed - total):
        raise ValidationError("Outstanding at issuance must equal agreed fee minus total paid.")
    return {
        "previous_valid_paid_snapshot": prev,
        "payment_amount_snapshot": current,
        "total_valid_paid_snapshot": total,
        "outstanding_snapshot": due,
        "agreed_fee_snapshot": agreed,
    }


def build_issuance_snapshot_for_payment(payment: Payment) -> dict:
    """Derive issuance-time snapshot from authoritative payment + balances.

    Expects the payment to already be POSTED and included in net_paid.
    previous = net_paid − payment.amount.
    """
    if payment.status != PaymentStatus.POSTED:
        raise ValidationError("Only posted payments are eligible for official receipts.")
    admission = payment.admission
    paid_including = net_paid(admission)
    current = quantize_money(payment.amount)
    previous = quantize_money(paid_including - current)
    if previous < ZERO:
        raise ValidationError("Computed previous valid paid cannot be negative.")
    total = paid_including
    outstanding = outstanding_balance(admission, paid=total)
    if outstanding < ZERO:
        raise ValidationError("Outstanding cannot be negative under overpayment policy.")

    validated = validate_receipt_financial_snapshot(
        payment=payment,
        previous_valid_paid=previous,
        payment_amount=current,
        total_valid_paid=total,
        outstanding=outstanding,
        agreed_fee=admission.agreed_fee,
    )
    brand = get_branding()
    batch_number = ""
    if payment.batch_at_payment_id and payment.batch_at_payment:
        batch_number = payment.batch_at_payment.batch_number
    standard = admission.standard_fee_at_admission
    return {
        **validated,
        "student_name_snapshot": admission.student_name,
        "admission_number_snapshot": admission.admission_number,
        "course_name_snapshot": admission.course.name,
        "batch_number_snapshot": batch_number,
        "standard_fee_snapshot": standard,
        "payment_mode_snapshot": payment.mode,
        "external_reference_snapshot": payment.external_reference or "",
        "payment_date_snapshot": payment.payment_date,
        "payment_number_snapshot": payment.payment_number,
        "company_name_snapshot": brand["company_name"],
        "centre_name_snapshot": brand["centre_label"],
        "template_version": RECEIPT_TEMPLATE_VERSION,
    }


def create_official_receipt(
    *,
    payment,
    user,
    admission_already_locked: bool = False,
) -> Receipt:
    """Allocate MOT + persist Receipt in one atomic transaction.

    Lock order: admission → payment → sequence → receipt insert.
    When called from ``record_payment``, pass ``admission_already_locked=True``.
    Not an HTTP endpoint. Receipt row is the durable issuance audit record
    (audit app has no event model yet).

    P021-B4 / F-FIN-02: issuance safety gates are enforced here as well as
    at the ``record_payment`` caller so direct helper invocation cannot bypass
    RECEIPT_* cutover controls.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        raise ValidationError("An authenticated issuer is required.")
    if payment is None or not getattr(payment, "pk", None):
        raise ValidationError("A valid payment is required.")
    if not receipt_issuance_is_active():
        reason = receipt_live_activation_blocked_reason()
        raise ValidationError(
            reason
            or "Official receipt issuance is not active under current RECEIPT_* settings."
        )

    def _issue() -> Receipt:
        if admission_already_locked:
            admission = type(payment.admission).objects.get(pk=payment.admission_id)
        else:
            admission = (
                type(payment.admission)
                .objects.select_for_update(of=("self",))
                .get(pk=payment.admission_id)
            )
        locked_payment = Payment.objects.select_for_update(of=("self",)).get(
            pk=payment.pk
        )
        locked_payment = (
            Payment.objects.select_related(
                "admission",
                "admission__course",
                "batch_at_payment",
            ).get(pk=locked_payment.pk)
        )
        if locked_payment.admission_id != admission.pk:
            raise ValidationError("Payment does not belong to the locked admission.")
        if locked_payment.status != PaymentStatus.POSTED:
            raise ValidationError("Only posted payments may receive an original receipt.")
        if Receipt.objects.filter(payment_id=locked_payment.pk).exists():
            raise ValidationError("This payment already has an official receipt.")

        ensure_mot_receipt_sequence()
        sequence = ReceiptSequence.objects.select_for_update(of=("self",)).get(
            key=MOT_SEQUENCE_KEY
        )
        if sequence.next_number < 1:
            raise ValidationError("MOT sequence next_number is invalid.")

        allocated_value = int(sequence.next_number)
        receipt_number = format_mot_receipt_number(allocated_value)
        if Receipt.objects.filter(receipt_number=receipt_number).exists():
            raise ValidationError(
                f"Receipt number {receipt_number} already exists; refusing allocation."
            )

        snapshot = build_issuance_snapshot_for_payment(locked_payment)
        sequence.next_number = allocated_value + 1
        sequence.save(update_fields=["next_number", "updated_at"])

        receipt = Receipt(
            receipt_number=receipt_number,
            payment=locked_payment,
            status=ReceiptStatus.ISSUED,
            issued_at=timezone.now(),
            issued_by=user,
            template_version=snapshot["template_version"],
            student_name_snapshot=snapshot["student_name_snapshot"],
            admission_number_snapshot=snapshot["admission_number_snapshot"],
            course_name_snapshot=snapshot["course_name_snapshot"],
            batch_number_snapshot=snapshot["batch_number_snapshot"],
            standard_fee_snapshot=snapshot["standard_fee_snapshot"],
            agreed_fee_snapshot=snapshot["agreed_fee_snapshot"],
            previous_valid_paid_snapshot=snapshot["previous_valid_paid_snapshot"],
            payment_amount_snapshot=snapshot["payment_amount_snapshot"],
            total_valid_paid_snapshot=snapshot["total_valid_paid_snapshot"],
            outstanding_snapshot=snapshot["outstanding_snapshot"],
            payment_mode_snapshot=snapshot["payment_mode_snapshot"],
            external_reference_snapshot=snapshot["external_reference_snapshot"],
            payment_date_snapshot=snapshot["payment_date_snapshot"],
            payment_number_snapshot=snapshot["payment_number_snapshot"],
            company_name_snapshot=snapshot["company_name_snapshot"],
            centre_name_snapshot=snapshot["centre_name_snapshot"],
        )
        try:
            receipt.save()
        except IntegrityError as exc:
            raise ValidationError(
                "Could not create official receipt due to a uniqueness conflict."
            ) from exc
        return receipt

    if admission_already_locked:
        # Participate in caller's open transaction (record_payment).
        return _issue()
    with transaction.atomic():
        return _issue()
