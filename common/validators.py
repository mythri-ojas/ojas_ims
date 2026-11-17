import re

from django.core.exceptions import ValidationError


MOBILE_REGEX = re.compile(r"^[6-9]\d{9}$")


def validate_indian_mobile(value: str) -> None:
    """Validate a 10-digit Indian mobile number starting with 6-9."""
    if not value or not MOBILE_REGEX.fullmatch(str(value).strip()):
        raise ValidationError(
            "Enter a valid 10-digit Indian mobile number.",
            code="invalid_mobile",
        )
