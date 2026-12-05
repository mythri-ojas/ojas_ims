"""Expense payment recording and reversal (P018-B4)."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.core.centre_memberships import require_centre_access
from apps.core.models import Centre
from common.permissions import (
    can_record_expense_payments,
    can_reverse_expense_payments,
    can_view_expenses,
)

from .expenses import ZERO, emit_expense_audit, get_scoped_expenses
from .services import quantize_money
from .fee_followups import business_today
from .models import Expense, ExpenseAttachment, ExpensePayment, ExpensePaymentSequence

REFERENCE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._/\-]{0,63}$")
NON_CASH_MODES = frozenset(
    {
        ExpensePayment.Mode.UPI,
        ExpensePayment.Mode.BANK_TRANSFER,
        ExpensePayment.Mode.CARD,
    }
)


class ExpenseDerivedPaymentStatus:
    UNPAID = "UNPAID"
    PARTIALLY_PAID = "PARTIALLY_PAID"
    FULLY_PAID = "FULLY_PAID"
    N_A = "N_A"


def allocate_exppay_number(*, when: date | None = None) -> str:
    """Allocate next EXPPAY-YYYY-#### under row lock. Call inside an open transaction."""
    day = when or business_today()
    year = day.year
    seq = (
        ExpensePaymentSequence.objects.select_for_update(of=("self",))
        .filter(year=year)
        .first()
    )
    if seq is None:
        try:
            ExpensePaymentSequence.objects.create(year=year, next_value=1)
        except IntegrityError:
            pass
        seq = ExpensePaymentSequence.objects.select_for_update(of=("self",)).get(year=year)
    if seq.next_value < 1:
        raise ValidationError("Expense payment sequence next_value is invalid.")
    value = int(seq.next_value)
    width = 4 if value <= 9999 else len(str(value))
    number = f"EXPPAY-{year}-{value:0{width}d}"
    if ExpensePayment.objects.filter(payment_number=number).exists():
        raise ValidationError(
            f"Expense payment number {number} already exists; refusing allocation."
        )
    seq.next_value = value + 1
    seq.save(update_fields=["next_value", "updated_at"])
    return number


def posted_payments_qs(expense: Expense):
    return ExpensePayment.objects.filter(
        expense_id=expense.pk,
        status=ExpensePayment.Status.POSTED,
    )


def valid_paid_amount(expense: Expense) -> Decimal:
    total = posted_payments_qs(expense).aggregate(total=Sum("amount")).get("total")
    return quantize_money(total or ZERO)


def outstanding_payable(expense: Expense) -> Decimal | None:
    if expense.approval_status != Expense.ApprovalStatus.APPROVED:
        return None
    paid = valid_paid_amount(expense)
    return quantize_money(expense.amount - paid)


def derive_payment_status(expense: Expense) -> str:
    if expense.approval_status != Expense.ApprovalStatus.APPROVED:
        return ExpenseDerivedPaymentStatus.N_A
    paid = valid_paid_amount(expense)
    approved = quantize_money(expense.amount)
    if paid <= ZERO:
        return ExpenseDerivedPaymentStatus.UNPAID
    outstanding = quantize_money(approved - paid)
    if outstanding > ZERO:
        return ExpenseDerivedPaymentStatus.PARTIALLY_PAID
    if outstanding == ZERO:
        return ExpenseDerivedPaymentStatus.FULLY_PAID
    raise ValidationError(
        f"Expense {expense.expense_number} paid total exceeds approved amount."
    )


def expense_payment_summary_stats(user) -> dict:
    if not can_view_expenses(user):
        return {
            "posted_count": 0,
            "posted_amount": ZERO,
            "unpaid_approved_count": 0,
            "unpaid_approved_amount": ZERO,
        }
    from .expense_listing import _annotate_paid_amount

    approved_qs = get_scoped_expenses(user).filter(
        approval_status=Expense.ApprovalStatus.APPROVED
    )
    scoped_expense_ids = approved_qs.values("pk")
    pay_qs = ExpensePayment.objects.filter(
        expense_id__in=scoped_expense_ids,
        status=ExpensePayment.Status.POSTED,
    )
    pay_agg = pay_qs.aggregate(
        posted_count=Count("id"),
        posted_amount=Sum("amount"),
    )
    unpaid_agg = _annotate_paid_amount(approved_qs).filter(paid_amount=0).aggregate(
        unpaid_count=Count("id"),
        unpaid_amount=Sum("amount"),
    )
    return {
        "posted_count": pay_agg["posted_count"] or 0,
        "posted_amount": quantize_money(pay_agg.get("posted_amount") or ZERO),
        "unpaid_approved_count": unpaid_agg["unpaid_count"] or 0,
        "unpaid_approved_amount": quantize_money(
            unpaid_agg.get("unpaid_amount") or ZERO
        ),
    }


def _normalize_reference(value: str) -> str:
    return " ".join((value or "").strip().split())


def _default_recipient(expense: Expense) -> str:
    if expense.incurred_by_id:
        user = expense.incurred_by
        name = (getattr(user, "get_full_name", lambda: "")() or "").strip()
        if name:
            return name[:200]
        return (user.username or "")[:200]
    if expense.created_by_id:
        user = expense.created_by
        name = (getattr(user, "get_full_name", lambda: "")() or "").strip()
        if name:
            return name[:200]
        return (user.username or "")[:200]
    return ""


def _resolve_payment_kind(
    expense: Expense,
    *,
    payment_kind: str | None,
    is_retrospective: bool | None,
) -> tuple[str, bool]:
    funding = expense.funding_classification
    if funding == Expense.FundingClassification.ORG_OBLIGATION:
        kind = ExpensePayment.PaymentKind.VENDOR_SETTLEMENT
        retro = False
    elif funding == Expense.FundingClassification.ORG_ALREADY_PAID:
        kind = ExpensePayment.PaymentKind.RETROSPECTIVE_ORG
        retro = True
    elif funding == Expense.FundingClassification.EMPLOYEE_FUNDED:
        kind = ExpensePayment.PaymentKind.REIMBURSEMENT
        retro = False
    else:
        kind = ExpensePayment.PaymentKind.VENDOR_SETTLEMENT
        retro = False
    if payment_kind:
        kind = payment_kind
        if kind == ExpensePayment.PaymentKind.RETROSPECTIVE_ORG:
            retro = True
        elif kind == ExpensePayment.PaymentKind.VENDOR_SETTLEMENT:
            retro = False
    if is_retrospective is not None:
        retro = is_retrospective
    if funding == Expense.FundingClassification.ORG_ALREADY_PAID:
        if kind != ExpensePayment.PaymentKind.RETROSPECTIVE_ORG:
            raise ValidationError(
                "This expense was already paid by the organization; "
                "use a retrospective payment only."
            )
        retro = True
    if funding == Expense.FundingClassification.EMPLOYEE_FUNDED:
        if kind != ExpensePayment.PaymentKind.REIMBURSEMENT:
            raise ValidationError(
                "Employee-funded claims must be settled via reimbursement."
            )
    if funding == Expense.FundingClassification.ORG_OBLIGATION:
        if kind != ExpensePayment.PaymentKind.VENDOR_SETTLEMENT:
            raise ValidationError(
                "Organization obligations must use vendor settlement."
            )
    return kind, retro


def _has_payment_proof(expense: Expense, payment: ExpensePayment | None = None) -> bool:
    on_expense = expense.attachments.filter(
        is_active=True,
        document_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF,
    ).exists()
    if on_expense:
        return True
    if payment is not None:
        return payment.attachments.filter(
            is_active=True,
            document_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF,
        ).exists()
    return False


def _validate_payment_inputs(
    *,
    expense: Expense,
    amount,
    mode: str,
    payment_date: date | None,
    transaction_reference: str,
    backdate_reason: str,
    recipient: str,
    payment_kind: str,
) -> tuple[Decimal, str, str, date, str, str]:
    try:
        money = quantize_money(amount)
    except (InvalidOperation, TypeError, ValidationError) as exc:
        raise ValidationError({"amount": "Enter a valid amount."}) from exc
    if money < Decimal("0.01"):
        raise ValidationError({"amount": "Amount must be at least 0.01."})
    clean_mode = (mode or "").strip()
    if clean_mode not in ExpensePayment.Mode.values:
        raise ValidationError({"mode": "Select a valid payment mode."})
    pay_date = payment_date or business_today()
    today = business_today()
    if pay_date > today:
        raise ValidationError({"payment_date": "Payment date cannot be in the future."})
    clean_backdate = (backdate_reason or "").strip()
    if pay_date < today and not clean_backdate:
        raise ValidationError(
            {"backdate_reason": "A backdate reason is required for past payment dates."}
        )
    reference = _normalize_reference(transaction_reference)
    if clean_mode in NON_CASH_MODES:
        if not reference:
            raise ValidationError(
                {"transaction_reference": "Reference is required for non-cash payments."}
            )
        if not REFERENCE_PATTERN.match(reference):
            raise ValidationError(
                {"transaction_reference": "Enter a valid transaction reference."}
            )
    clean_recipient = (recipient or "").strip()
    if payment_kind == ExpensePayment.PaymentKind.REIMBURSEMENT:
        if not clean_recipient:
            clean_recipient = _default_recipient(expense)
        if not clean_recipient:
            raise ValidationError(
                {"recipient": "Recipient is required for reimbursements."}
            )
    elif payment_kind == ExpensePayment.PaymentKind.VENDOR_SETTLEMENT and not clean_recipient:
        clean_recipient = (expense.vendor_name or "").strip()[:200]
    return money, clean_mode, reference, pay_date, clean_backdate, clean_recipient


def _payment_snapshots(expense: Expense) -> dict:
    return {
        "expense_number_snapshot": expense.expense_number or "",
        "centre_id_snapshot": expense.centre_id,
        "centre_code_snapshot": expense.centre_code_snapshot,
        "centre_name_snapshot": expense.centre_name_snapshot,
        "approved_amount_snapshot": expense.amount,
    }


@transaction.atomic
def record_expense_payment(
    *,
    actor,
    expense: Expense,
    amount,
    payment_date: date | None = None,
    mode: str,
    transaction_reference: str = "",
    remarks: str = "",
    backdate_reason: str = "",
    recipient: str = "",
    idempotency_key: str | None = None,
    payment_kind: str | None = None,
    is_retrospective: bool | None = None,
) -> ExpensePayment:
    if not can_record_expense_payments(actor):
        raise ValidationError("You do not have permission to record expense payments.")
    key = (idempotency_key or "").strip() or None
    if key:
        existing = ExpensePayment.objects.filter(idempotency_key=key).first()
        if existing:
            return existing

    Centre.objects.select_for_update().get(pk=expense.centre_id)
    locked = Expense.objects.select_for_update().get(pk=expense.pk)
    require_centre_access(actor, locked.centre, allow_inactive_historical=True)

    if locked.approval_status != Expense.ApprovalStatus.APPROVED:
        raise ValidationError("Only approved expenses can receive payments.")

    if key:
        existing = ExpensePayment.objects.filter(idempotency_key=key).first()
        if existing:
            return existing

    kind, retro = _resolve_payment_kind(
        locked, payment_kind=payment_kind, is_retrospective=is_retrospective
    )
    money, clean_mode, reference, pay_date, clean_backdate, clean_recipient = (
        _validate_payment_inputs(
            expense=locked,
            amount=amount,
            mode=mode,
            payment_date=payment_date,
            transaction_reference=transaction_reference,
            backdate_reason=backdate_reason,
            recipient=recipient,
            payment_kind=kind,
        )
    )
    outstanding = outstanding_payable(locked)
    if outstanding is None:
        raise ValidationError("Outstanding payable is not defined for this expense.")
    if money > outstanding:
        raise ValidationError(
            {"amount": f"Amount cannot exceed outstanding payable ({outstanding})."}
        )

    if kind == ExpensePayment.PaymentKind.RETROSPECTIVE_ORG and not _has_payment_proof(
        locked
    ):
        raise ValidationError(
            "An active payment proof attachment is required for retrospective payments."
        )

    source = ""
    if kind == ExpensePayment.PaymentKind.REIMBURSEMENT:
        source = ExpensePayment.SourceOfFunds.ORG_BANK
    elif clean_mode == ExpensePayment.Mode.CASH:
        source = ExpensePayment.SourceOfFunds.ORG_CASH
    else:
        source = ExpensePayment.SourceOfFunds.ORG_BANK

    payment = ExpensePayment(
        payment_number=allocate_exppay_number(when=pay_date),
        expense=locked,
        amount=money,
        payment_date=pay_date,
        mode=clean_mode,
        transaction_reference=reference,
        recipient=clean_recipient,
        payment_kind=kind,
        source_of_funds=source,
        status=ExpensePayment.Status.POSTED,
        remarks=(remarks or "").strip(),
        backdate_reason=clean_backdate,
        is_retrospective=retro,
        recorded_by=actor,
        idempotency_key=key,
        **_payment_snapshots(locked),
    )
    try:
        payment.full_clean()
        payment.save()
    except IntegrityError:
        if key:
            existing = ExpensePayment.objects.filter(idempotency_key=key).first()
            if existing:
                return existing
        raise
    emit_expense_audit(
        event="expense_payment_recorded",
        expense=locked,
        user=actor,
        metadata={"payment_id": payment.pk, "payment_number": payment.payment_number},
    )
    return payment


@transaction.atomic
def reverse_expense_payment(*, actor, payment: ExpensePayment, reason: str) -> ExpensePayment:
    if not can_reverse_expense_payments(actor):
        raise ValidationError("You do not have permission to reverse expense payments.")
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValidationError({"reversal_reason": "A reversal reason is required."})

    locked = ExpensePayment.objects.select_for_update(of=("self",)).get(pk=payment.pk)
    expense = Expense.objects.select_for_update().get(pk=locked.expense_id)
    Centre.objects.select_for_update().get(pk=expense.centre_id)
    require_centre_access(actor, expense.centre, allow_inactive_historical=True)

    if locked.status != ExpensePayment.Status.POSTED:
        raise ValidationError("Only posted expense payments can be reversed.")
    if locked.reversed_at or locked.reversed_by_id or (locked.reversal_reason or "").strip():
        raise ValidationError("Payment already has reversal metadata.")

    now = timezone.now()
    locked.status = ExpensePayment.Status.REVERSED
    locked.reversed_by = actor
    locked.reversed_at = now
    locked.reversal_reason = clean_reason
    locked.save(
        update_fields=[
            "status",
            "reversed_by",
            "reversed_at",
            "reversal_reason",
        ]
    )
    emit_expense_audit(
        event="expense_payment_reversed",
        expense=expense,
        user=actor,
        metadata={"payment_id": locked.pk, "payment_number": locked.payment_number},
    )
    return locked