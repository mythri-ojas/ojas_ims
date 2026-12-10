"""Shared official receipt presentation context for HTML, print, and PDF (P016-B3).

Reads only immutable Receipt snapshots (+ related Payment for collector display).
Does not mutate Payment, Receipt, or sequence state.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from django.utils import timezone
from django.utils.formats import date_format

from common.choices import PaymentMode, ReceiptStatus
from common.money import amount_in_words, format_inr
from common.receipt_branding import (
    centre_label_for_receipt,
    company_name_for_receipt,
    get_receipt_branding,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReceiptPresentation:
    """Immutable view-model shared by HTML preview and PDF renderer."""

    context: dict[str, Any]


def _payment_mode_label(code: str) -> str:
    try:
        return PaymentMode(code).label
    except ValueError:
        return code or "—"


def _format_date(value) -> str:
    if value is None:
        return "—"
    return date_format(value, "d M Y")


def _format_datetime(value) -> str:
    if value is None:
        return "—"
    local = timezone.localtime(value) if timezone.is_aware(value) else value
    return date_format(local, "d M Y H:i")


def _actor_display(user) -> str:
    if user is None:
        return "—"
    name = (user.get_full_name() or "").strip()
    return name or user.get_username()


def build_receipt_presentation(receipt, *, output_kind: str = "preview") -> dict[str, Any]:
    """Build a consistent presentation dict from a Receipt instance.

    ``output_kind`` is informational only (preview / print / pdf) and does not
    change financial values. First-delivery vs reprint cannot be proven without
    delivery tracking; copies always use Student Copy + Authorized copy.
    """
    branding = get_receipt_branding(receipt.template_version)
    payment = getattr(receipt, "payment", None)
    collected_by = getattr(payment, "collected_by", None) if payment is not None else None

    standard = receipt.standard_fee_snapshot
    if standard is None:
        standard_display = branding["standard_fee_unknown_label"]
    else:
        standard_display = format_inr(standard)

    is_void = receipt.status == ReceiptStatus.VOID
    status_label = "VOID" if is_void else "Issued"

    payment_date = receipt.payment_date_snapshot
    issued_date = timezone.localtime(receipt.issued_at).date() if receipt.issued_at else None
    show_original_payment_date = bool(
        payment_date and issued_date and payment_date != issued_date
    )

    words = amount_in_words(receipt.payment_amount_snapshot)

    context = {
        "receipt": receipt,
        "receipt_number": receipt.receipt_number,
        "status": receipt.status,
        "status_label": status_label,
        "is_void": is_void,
        "document_title": branding["document_title"],
        "company_name": company_name_for_receipt(receipt),
        "company_short_name": branding["company_short_name"],
        "address_lines": list(branding["address_lines"]),
        "phone": branding["phone"],
        "email": branding["email"],
        "website": branding["website"],
        "logo_static_path": branding["logo_static_path"],
        "centre_label_snapshot": centre_label_for_receipt(receipt),
        "student_name": receipt.student_name_snapshot,
        "admission_number": receipt.admission_number_snapshot,
        "course_name": receipt.course_name_snapshot,
        "batch_number": receipt.batch_number_snapshot or "—",
        "standard_fee_display": standard_display,
        "agreed_fee_display": format_inr(receipt.agreed_fee_snapshot),
        "previous_paid_display": format_inr(receipt.previous_valid_paid_snapshot),
        "current_payment_display": format_inr(receipt.payment_amount_snapshot),
        "total_paid_display": format_inr(receipt.total_valid_paid_snapshot),
        "outstanding_display": format_inr(receipt.outstanding_snapshot),
        "amount_in_words": words,
        "payment_mode": _payment_mode_label(receipt.payment_mode_snapshot),
        "payment_number": receipt.payment_number_snapshot,
        "payment_date_display": _format_date(payment_date),
        "issued_at_display": _format_datetime(receipt.issued_at),
        "show_original_payment_date": show_original_payment_date,
        "external_reference": (receipt.external_reference_snapshot or "").strip(),
        "received_by": _actor_display(collected_by) if collected_by else _actor_display(receipt.issued_by),
        "issued_by": _actor_display(receipt.issued_by),
        "copy_label": branding["copy_label"],
        "copy_note": branding["copy_note"],
        "footer_computer_generated": branding["footer_computer_generated"],
        "footer_thanks": branding["footer_thanks"],
        "omit_gstin": branding["omit_gstin"],
        "omit_cin": branding["omit_cin"],
        "omit_pan": branding["omit_pan"],
        "not_tax_invoice": branding["not_tax_invoice"],
        "template_version": receipt.template_version,
        "voided_at_display": _format_datetime(receipt.voided_at) if is_void else "",
        "voided_by": _actor_display(receipt.voided_by) if is_void else "",
        "void_reason": (receipt.void_reason or "").strip() if is_void else "",
        "output_kind": output_kind,
        "admission_pk": getattr(getattr(payment, "admission", None), "pk", None),
    }
    return context


def log_receipt_output_event(*, receipt, user, action: str) -> None:
    """Lightweight access log (audit app is empty). No financial mutation."""
    logger.info(
        "receipt_output action=%s receipt=%s payment=%s admission=%s actor_id=%s",
        action,
        receipt.receipt_number,
        receipt.payment_number_snapshot,
        receipt.admission_number_snapshot,
        getattr(user, "pk", None),
    )


def pdf_download_filename(receipt) -> str:
    number = receipt.receipt_number
    if receipt.status == ReceiptStatus.VOID:
        return f"{number}-VOID.pdf"
    return f"{number}.pdf"
