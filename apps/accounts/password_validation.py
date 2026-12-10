"""Additional password validators for P021-B1.

Minimum length is configured via Django MinimumLengthValidator(min_length=15).
This module adds an upper bound that still permits passwords of at least 64 characters.
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class MaximumLengthValidator:
    """Reject extremely long passwords (DoS), while allowing ≥64 characters."""

    def __init__(self, max_length=256):
        self.max_length = int(max_length)

    def validate(self, password, user=None):
        if password is not None and len(password) > self.max_length:
            raise ValidationError(
                _("This password is too long. It must contain at most %(max_length)d characters."),
                code="password_too_long",
                params={"max_length": self.max_length},
            )

    def get_help_text(self):
        return _(
            "Your password must contain at most %(max_length)d characters."
            % {"max_length": self.max_length}
        )
