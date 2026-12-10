"""Frozen official fee-receipt branding by template version (P016-B3).

Contact lines (address/phone/email/website) are not stored on the Receipt row.
They are keyed by ``Receipt.template_version`` so future branding edits do not
silently rewrite historical faces. Company/centre names still prefer the
immutable receipt snapshots when present.

Shell centre spelling (Anantapuramu) is intentionally separate from the
approved receipt address locality spelling (Ananthapur).
"""

from __future__ import annotations

from types import MappingProxyType

from django.conf import settings

from common.branding import LOGO_ORIGINAL_STATIC_PATH, get_branding

# Matches finance.services.RECEIPT_TEMPLATE_VERSION for newly issued receipts.
RECEIPT_BRANDING_V1 = MappingProxyType(
    {
        "template_version": "receipt-v1",
        "document_title": "FEE PAYMENT RECEIPT",
        "company_name": "Mythri Ojas Technologies Private Limited",
        "company_short_name": "Mythri Ojas",
        "address_lines": (
            "1st Floor, Raghuveera Towers, Kamalanagar, Ananthapur",
        ),
        "phone": "78991 83931",
        "email": "info@mythriojas.com",
        "website": "https://mythriojas.com",
        "logo_static_path": LOGO_ORIGINAL_STATIC_PATH,
        "footer_computer_generated": "This is a computer-generated receipt.",
        "footer_thanks": "Thank you for choosing Mythri Ojas.",
        "copy_label": "Student Copy",
        "copy_note": "Authorized copy",
        "omit_gstin": True,
        "omit_cin": True,
        "omit_pan": True,
        "not_tax_invoice": True,
        "standard_fee_unknown_label": "Not recorded",
        # Statutory registered-office / CIN disclosures remain an organizational
        # verification item before production use; omitted from this face by decision.
        "statutory_disclosure_pending": True,
    }
)

_RECEIPT_BRANDING_BY_VERSION = {
    "receipt-v1": RECEIPT_BRANDING_V1,
}


def get_receipt_branding(template_version: str | None = None) -> MappingProxyType:
    """Return frozen receipt branding for a template version (default receipt-v1)."""
    key = (template_version or "receipt-v1").strip() or "receipt-v1"
    branding = _RECEIPT_BRANDING_BY_VERSION.get(key)
    if branding is None:
        # Unknown future versions fall back to v1 layout constants rather than inventing
        # new legal lines; company display still uses receipt snapshots in presentation.
        branding = RECEIPT_BRANDING_V1
    return branding


def receipt_logo_filesystem_path() -> str:
    """Absolute filesystem path to the original logo for PDF embedding."""
    return str(settings.BASE_DIR / "static" / LOGO_ORIGINAL_STATIC_PATH)


def company_name_for_receipt(receipt) -> str:
    """Prefer immutable snapshot; fall back to frozen branding / product branding."""
    snap = (getattr(receipt, "company_name_snapshot", None) or "").strip()
    if snap:
        return snap
    return get_receipt_branding(getattr(receipt, "template_version", None))["company_name"]


def centre_label_for_receipt(receipt) -> str:
    """Centre snapshot is preserved for audit; receipt address uses branding locality."""
    snap = (getattr(receipt, "centre_name_snapshot", None) or "").strip()
    if snap:
        return snap
    return get_branding()["centre_label"]
