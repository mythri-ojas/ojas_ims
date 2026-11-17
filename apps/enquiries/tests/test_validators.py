from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from common.validators import validate_indian_mobile


class IndianMobileValidatorTests(SimpleTestCase):
    def test_accepts_valid_mobile(self):
        validate_indian_mobile("9876543210")

    def test_rejects_short_mobile(self):
        with self.assertRaises(ValidationError):
            validate_indian_mobile("98765")

    def test_rejects_mobile_starting_below_six(self):
        with self.assertRaises(ValidationError):
            validate_indian_mobile("5876543210")
