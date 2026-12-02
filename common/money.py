"""Indian Rupee display helpers. Monetary math stays in Decimal services."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ZERO = Decimal("0.00")
PAISE = Decimal("0.01")

_ONES = (
    "",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
)
_TENS = (
    "",
    "",
    "Twenty",
    "Thirty",
    "Forty",
    "Fifty",
    "Sixty",
    "Seventy",
    "Eighty",
    "Ninety",
)


def _quantize_money(amount) -> Decimal:
    return Decimal(amount).quantize(PAISE, rounding=ROUND_HALF_UP)


def _indian_group_integer(digits: str) -> str:
    """Group an integer digit string using Indian thousand/lakh/crore commas."""
    if len(digits) <= 3:
        return digits
    last3 = digits[-3:]
    rest = digits[:-3]
    parts: list[str] = []
    while len(rest) > 2:
        parts.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.insert(0, rest)
    return ",".join([*parts, last3])


def format_inr(amount) -> str:
    """Format a Decimal-compatible amount as ₹ with Indian grouping and two decimals.

    Examples: ₹500.00, ₹1,500.00, ₹15,000.00, ₹1,25,000.00, ₹12,50,000.50
    """
    if amount is None:
        return "—"
    try:
        value = _quantize_money(amount)
    except (InvalidOperation, TypeError, ValueError):
        return "—"
    sign = "-" if value < 0 else ""
    absolute = abs(value)
    whole_str, frac = f"{absolute:.2f}".split(".")
    return f"{sign}₹{_indian_group_integer(whole_str)}.{frac}"


def _two_digit_words(n: int) -> str:
    if n < 20:
        return _ONES[n]
    tens, ones = divmod(n, 10)
    if ones == 0:
        return _TENS[tens]
    return f"{_TENS[tens]}-{_ONES[ones]}"


def _three_digit_words(n: int) -> str:
    if n <= 0:
        return ""
    hundreds, rem = divmod(n, 100)
    parts: list[str] = []
    if hundreds:
        parts.append(f"{_ONES[hundreds]} Hundred")
    if rem:
        parts.append(_two_digit_words(rem))
    return " ".join(parts)


def _integer_to_indian_words(n: int) -> str:
    if n == 0:
        return "Zero"
    if n < 0:
        raise ValueError("Negative amounts are not supported for amount-in-words.")
    crore, rem = divmod(n, 10000000)
    lakh, rem = divmod(rem, 100000)
    thousand, rem = divmod(rem, 1000)
    parts: list[str] = []
    if crore:
        parts.append(f"{_integer_to_indian_words(crore)} Crore")
    if lakh:
        parts.append(f"{_three_digit_words(lakh)} Lakh")
    if thousand:
        parts.append(f"{_three_digit_words(thousand)} Thousand")
    if rem:
        parts.append(_three_digit_words(rem))
    return " ".join(p for p in parts if p)


def amount_in_words(amount) -> str:
    """Convert a rupee amount to Indian English words for the current payment.

    Examples:
    - 500.00 → Rupees Five Hundred Only
    - 1500.50 → Rupees One Thousand Five Hundred and Fifty Paise Only
    - 0.50 → Fifty Paise Only
    """
    try:
        value = _quantize_money(amount)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Amount must be a valid Decimal money value.") from exc
    if value < ZERO:
        raise ValueError("Negative amounts are not supported for amount-in-words.")

    rupees = int(value)
    paise = int((value - Decimal(rupees)) * 100)

    if rupees == 0 and paise == 0:
        return "Rupees Zero Only"
    if rupees == 0:
        return f"{_two_digit_words(paise)} Paise Only"
    rupee_words = _integer_to_indian_words(rupees)
    if paise == 0:
        return f"Rupees {rupee_words} Only"
    return f"Rupees {rupee_words} and {_two_digit_words(paise)} Paise Only"
