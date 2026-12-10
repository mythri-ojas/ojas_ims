"""Indian currency formatting and amount-in-words (P016-B3)."""

from decimal import Decimal

from django.test import SimpleTestCase

from common.money import amount_in_words, format_inr


class FormatInrTests(SimpleTestCase):
    def test_indian_grouping_examples(self):
        self.assertEqual(format_inr("500"), "₹500.00")
        self.assertEqual(format_inr("1500"), "₹1,500.00")
        self.assertEqual(format_inr("15000"), "₹15,000.00")
        self.assertEqual(format_inr("125000"), "₹1,25,000.00")
        self.assertEqual(format_inr("1250000.50"), "₹12,50,000.50")
        self.assertEqual(format_inr(None), "—")


class AmountInWordsTests(SimpleTestCase):
    def test_rupees_only(self):
        self.assertEqual(amount_in_words("500.00"), "Rupees Five Hundred Only")
        self.assertEqual(amount_in_words("3000.00"), "Rupees Three Thousand Only")
        self.assertEqual(
            amount_in_words("125000.00"),
            "Rupees One Lakh Twenty-Five Thousand Only",
        )

    def test_paise(self):
        self.assertEqual(
            amount_in_words("1500.50"),
            "Rupees One Thousand Five Hundred and Fifty Paise Only",
        )
        self.assertEqual(amount_in_words("0.50"), "Fifty Paise Only")

    def test_crore_and_decimal(self):
        self.assertEqual(
            amount_in_words(Decimal("10000000.00")),
            "Rupees One Crore Only",
        )

    def test_rejects_negative(self):
        with self.assertRaises(ValueError):
            amount_in_words("-1.00")
