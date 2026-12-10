"""Faculty compensation payout recording and reversal (P019-B4).

Never creates Expense / ExpensePayment / student Payment rows (EX20 / FC01).
"""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.centre_memberships import (
    can_access_centre,
    require_centre_access,
    scope_queryset_by_centre,
)
from common.permissions import (
    can_backdate_faculty_compensation_payouts,
    can_record_faculty_compensation_payouts,
    can_reverse_faculty_compensation_payouts,
    can_view_faculty_compensation_payouts,
)

from .faculty_compensation_agreements import business_today
from .models import (
    FacultyCompensationEntitlement,
    FacultyCompensationPayout,
    FacultyCompensationPayoutSequence,
)

logger = logging.getLogger(__name__)

MONEY_QUANTUM = Decimal("0.01")
REF_MAX = 64
REMARKS_MAX = 2000
REASON_MAX = 2000

SETTLEMENT_UNPAID = "UNPAID"
SETTLEMENT_PARTIAL = "PARTIALLY_PAID"
SETTLEMENT_FULL = "FULLY_PAID"
SETTLEMENT_NA = "NOT_APPLICABLE"


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def _parse_money(raw) -> Decimal:
    try:
        money = Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError, TypeError) as exc:
        raise ValidationError({"amount": "Enter a valid amount."}) from exc
    if money != _quantize(money):
        raise ValidationError({"amount": "Amount supports at most 2 decimal places."})
    money = _quantize(money)
    if money < MONEY_QUANTUM:
        raise ValidationError({"amount": "Amount must be at least ₹0.01."})
    if money > Decimal("9999999999.99"):
        raise ValidationError({"amount": "Amount exceeds the allowed maximum."})
    return money


def allocate_payout_number(*, when: date | None = None) -> str:
    """Allocate next FCPAY-YYYY-#### under row lock. Call inside an open transaction."""
    day = when or business_today()
    year = day.year
    seq = (
        FacultyCompensationPayoutSequence.objects.select_for_update(of=("self",))
        .filter(year=year)
        .first()
    )
    if seq is None:
        try:
            FacultyCompensationPayoutSequence.objects.create(year=year, next_value=1)
        except IntegrityError:
            pass
        seq = FacultyCompensationPayoutSequence.objects.select_for_update(
            of=("self",)
        ).get(year=year)
    if seq.next_value < 1:
        raise ValidationError("Faculty compensation payout sequence is invalid.")
    value = int(seq.next_value)
    width = 4 if value <= 9999 else len(str(value))
    number = f"FCPAY-{year}-{value:0{width}d}"
    if FacultyCompensationPayout.objects.filter(payout_number=number).exists():
        raise ValidationError(
            f"Payout number {number} already exists; refusing allocation."
        )
    seq.next_value = value + 1
    seq.save(update_fields=["next_value", "updated_at"])
    return number


def get_scoped_payouts(user):
    if not can_view_faculty_compensation_payouts(user):
        return FacultyCompensationPayout.objects.none()
    qs = FacultyCompensationPayout.objects.select_related(
        "entitlement", "centre", "recorded_by", "reversed_by"
    )
    return scope_queryset_by_centre(qs, user, field="centre_id")


def valid_paid_total(entitlement: FacultyCompensationEntitlement) -> Decimal:
    agg = entitlement.payouts.filter(
        status=FacultyCompensationPayout.Status.POSTED
    ).aggregate(total=Sum("amount"))
    return _quantize(agg["total"] or Decimal("0.00"))


def outstanding_balance(entitlement: FacultyCompensationEntitlement) -> Decimal | None:
    """Approved amount − valid POSTED payouts. None when not APPROVED."""
    if entitlement.approval_status != FacultyCompensationEntitlement.ApprovalStatus.APPROVED:
        return None
    approved = _quantize(entitlement.calculated_amount)
    paid = valid_paid_total(entitlement)
    return _quantize(approved - paid)


def settlement_status(entitlement: FacultyCompensationEntitlement) -> str:
    if entitlement.approval_status != FacultyCompensationEntitlement.ApprovalStatus.APPROVED:
        return SETTLEMENT_NA
    approved = _quantize(entitlement.calculated_amount)
    paid = valid_paid_total(entitlement)
    if paid < Decimal("0.00"):
        # Fail-closed signal for inconsistent financial state.
        raise ValidationError("Inconsistent payout total detected for this entitlement.")
    if paid == Decimal("0.00"):
        return SETTLEMENT_UNPAID if approved > 0 else SETTLEMENT_FULL
    if paid < approved:
        return SETTLEMENT_PARTIAL
    if paid == approved:
        return SETTLEMENT_FULL
    raise ValidationError(
        "Valid payouts exceed the approved entitlement amount; further mutation blocked."
    )


def settlement_summary(entitlement: FacultyCompensationEntitlement) -> dict:
    paid = valid_paid_total(entitlement)
    outstanding = outstanding_balance(entitlement)
    try:
        status = settlement_status(entitlement)
    except ValidationError:
        status = "INCONSISTENT"
    return {
        "approved_amount": _quantize(entitlement.calculated_amount),
        "valid_paid": paid,
        "outstanding": outstanding,
        "settlement_status": status,
    }


def _normalize_mode(mode: str) -> str:
    raw = (mode or "").strip().upper()
    if raw not in FacultyCompensationPayout.Mode.values:
        raise ValidationError({"mode": "Select a valid payment mode."})
    return raw


def _normalize_reference(mode: str, reference: str) -> str:
    ref = (reference or "").strip()
    if mode != FacultyCompensationPayout.Mode.CASH and not ref:
        raise ValidationError(
            {"transaction_reference": "Transaction reference is required for non-cash modes."}
        )
    if len(ref) > REF_MAX:
        raise ValidationError(
            {"transaction_reference": f"Reference cannot exceed {REF_MAX} characters."}
        )
    return ref


def _normalize_payment_date(
    *, actor, payment_date: date | None, backdate_reason: str
) -> tuple[date, str]:
    pay_date = payment_date or business_today()
    today = business_today()
    if pay_date > today:
        raise ValidationError({"payment_date": "Payment date cannot be in the future."})
    reason = (backdate_reason or "").strip()
    if pay_date < today:
        if not can_backdate_faculty_compensation_payouts(actor):
            raise ValidationError(
                {
                    "payment_date": (
                        "Only Director or Admin may record a backdated faculty payout."
                    )
                }
            )
        if not reason:
            raise ValidationError(
                {"backdate_reason": "A backdate reason is required for past payment dates."}
            )
        if len(reason) > REASON_MAX:
            raise ValidationError(
                {"backdate_reason": f"Reason cannot exceed {REASON_MAX} characters."}
            )
    return pay_date, reason


def _require_record_actor(actor) -> None:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_record_faculty_compensation_payouts(actor):
        raise ValidationError(
            "You do not have permission to record faculty compensation payouts."
        )


@transaction.atomic
def record_faculty_payout(
    *,
    actor,
    entitlement: FacultyCompensationEntitlement,
    amount,
    mode: str,
    payment_date: date | None = None,
    transaction_reference: str = "",
    remarks: str = "",
    backdate_reason: str = "",
    idempotency_key: str | None = None,
) -> FacultyCompensationPayout:
    _require_record_actor(actor)
    key = (idempotency_key or "").strip() or None
    if key:
        existing = FacultyCompensationPayout.objects.filter(idempotency_key=key).first()
        if existing:
            return existing

    locked = (
        FacultyCompensationEntitlement.objects.select_for_update(of=("self",))
        .select_related("centre", "faculty", "course", "batch", "agreement")
        .get(pk=entitlement.pk)
    )
    require_centre_access(actor, locked.centre)
    if locked.approval_status != FacultyCompensationEntitlement.ApprovalStatus.APPROVED:
        raise ValidationError("Only approved entitlements can receive payouts.")

    money = _parse_money(amount)
    clean_mode = _normalize_mode(mode)
    reference = _normalize_reference(clean_mode, transaction_reference)
    pay_date, clean_backdate = _normalize_payment_date(
        actor=actor, payment_date=payment_date, backdate_reason=backdate_reason
    )
    notes = (remarks or "").strip()
    if len(notes) > REMARKS_MAX:
        raise ValidationError({"remarks": f"Remarks cannot exceed {REMARKS_MAX} characters."})

    outstanding = outstanding_balance(locked)
    if outstanding is None:
        raise ValidationError("Outstanding balance is not defined for this entitlement.")
    if outstanding < Decimal("0.00"):
        raise ValidationError(
            "Inconsistent outstanding balance; further payouts are blocked."
        )
    if outstanding == Decimal("0.00"):
        raise ValidationError("This entitlement is already fully settled.")
    if money > outstanding:
        raise ValidationError(
            {"amount": f"Amount cannot exceed outstanding balance (₹{outstanding})."}
        )

    if key:
        existing = FacultyCompensationPayout.objects.filter(idempotency_key=key).first()
        if existing:
            return existing

    payout = FacultyCompensationPayout(
        payout_number=allocate_payout_number(when=pay_date),
        entitlement=locked,
        amount=money,
        payment_date=pay_date,
        mode=clean_mode,
        transaction_reference=reference,
        status=FacultyCompensationPayout.Status.POSTED,
        remarks=notes,
        backdate_reason=clean_backdate,
        recorded_by=actor,
        idempotency_key=key,
        centre=locked.centre,
        centre_code_snapshot=locked.centre_code_snapshot,
        centre_name_snapshot=locked.centre_name_snapshot,
        faculty_id_snapshot=locked.faculty_id,
        faculty_name_snapshot=locked.faculty_name_snapshot,
        course_id_snapshot=locked.course_id,
        course_name_snapshot=locked.course_name_snapshot,
        course_code_snapshot=locked.course_code_snapshot,
        batch_id_snapshot=locked.batch_id,
        batch_number_snapshot=locked.batch_number_snapshot,
        entitlement_number_snapshot=locked.entitlement_number or "",
        agreement_number_snapshot=locked.agreement_number_snapshot,
        scheme_snapshot=locked.scheme_snapshot,
        approved_amount_snapshot=_quantize(locked.calculated_amount),
    )
    try:
        payout.full_clean()
        payout.save()
    except IntegrityError:
        if key:
            existing = FacultyCompensationPayout.objects.filter(idempotency_key=key).first()
            if existing:
                return existing
        raise
    logger.info(
        "faculty_compensation_payout_recorded id=%s number=%s actor_id=%s amount=%s",
        payout.pk,
        payout.payout_number,
        getattr(actor, "pk", None),
        payout.amount,
    )
    return payout


@transaction.atomic
def reverse_faculty_payout(
    *, actor, payout: FacultyCompensationPayout, reason: str
) -> FacultyCompensationPayout:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_reverse_faculty_compensation_payouts(actor):
        raise ValidationError(
            "You do not have permission to reverse faculty compensation payouts."
        )
    reason_text = (reason or "").strip()
    if not reason_text:
        raise ValidationError({"reason": "A reversal reason is required."})
    if len(reason_text) > REASON_MAX:
        raise ValidationError({"reason": f"Reason cannot exceed {REASON_MAX} characters."})

    locked = (
        FacultyCompensationPayout.objects.select_for_update(of=("self",))
        .select_related("entitlement", "centre")
        .get(pk=payout.pk)
    )
    require_centre_access(actor, locked.centre, allow_inactive_historical=True)
    if locked.status == FacultyCompensationPayout.Status.REVERSED:
        raise ValidationError("This payout has already been reversed.")
    if locked.status != FacultyCompensationPayout.Status.POSTED:
        raise ValidationError("Only posted payouts can be reversed.")

    # Lock entitlement to serialize balance mutations.
    FacultyCompensationEntitlement.objects.select_for_update(of=("self",)).get(
        pk=locked.entitlement_id
    )
    locked.status = FacultyCompensationPayout.Status.REVERSED
    locked.reversed_by = actor
    locked.reversed_at = timezone.now()
    locked.reversal_reason = reason_text
    locked.save(
        update_fields=["status", "reversed_by", "reversed_at", "reversal_reason"]
    )
    logger.info(
        "faculty_compensation_payout_reversed id=%s number=%s actor_id=%s",
        locked.pk,
        locked.payout_number,
        getattr(actor, "pk", None),
    )
    return locked


def has_posted_payouts(entitlement: FacultyCompensationEntitlement) -> bool:
    return entitlement.payouts.filter(
        status=FacultyCompensationPayout.Status.POSTED
    ).exists()


def has_any_payout_history(entitlement: FacultyCompensationEntitlement) -> bool:
    return entitlement.payouts.exists()
