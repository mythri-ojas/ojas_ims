"""Indian Rupee display helpers. Monetary math stays in Decimal services."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation


def format_inr(amount) -> str:
    """Format a Decimal-compatible amount as ₹ with two decimal places."""
    if amount is None:
        return "—"
    try:
        value = Decimal(amount).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return "—"
    return f"₹{value:,.2f}"
