"""P016-B1 official MOT receipt model and numbering foundation tests."""

from decimal import Decimal
from unittest import mock

from django.contrib.admin.sites import site
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.admin import ReceiptAdmin, ReceiptSequenceAdmin
from apps.finance.models import Payment, Receipt, ReceiptSequence
from apps.finance.services import (
    MOT_INITIAL_NEXT,
    create_official_receipt,
    detect_mot_collision,
    ensure_mot_receipt_sequence,
    format_mot_receipt_number,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import PaymentMode, PaymentStatus, ReceiptStatus
from common.permissions import can_print_receipts


class ReceiptNumberingFoundationTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="rcp_admin", role=User.Role.ADMIN)
        self.director = make_user(username="rcp_dir", role=User.Role.DIRECTOR)
        self.finance = make_user(username="rcp_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="rcp_cou", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Receipt Course", course_code="RC")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            student_name="Receipt Student",
            mobile="9876530001",
        )

    def _pay(self, amount, *, key, mode=PaymentMode.CASH):
        # Keep issuance off so numbering tests control create_official_receipt explicitly.
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=False,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=False,
        ):
            return record_payment(
                admission=self.admission,
                amount=amount,
                mode=mode,
                user=self.admin,
                idempotency_key=key,
                external_reference="" if mode == PaymentMode.CASH else f"REF-{key}",
            )

    def _issue(self, payment, *, user=None):
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=True,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
            RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
            RECEIPT_VOID_INTEGRATION_READY=True,
        ):
            return create_official_receipt(payment=payment, user=user or self.admin)

    def test_sequence_initialized_to_20270(self):
        seq = ensure_mot_receipt_sequence()
        self.assertEqual(seq.key, "MOT")
        self.assertEqual(seq.prefix, "MOT")
        self.assertEqual(seq.next_number, MOT_INITIAL_NEXT)
        self.assertEqual(ReceiptSequence.objects.filter(key="MOT").count(), 1)

    def test_initialization_idempotent_and_preserves_advanced(self):
        seq = ensure_mot_receipt_sequence()
        seq.next_number = 20300
        seq.save(update_fields=["next_number", "updated_at"])
        again = ensure_mot_receipt_sequence()
        self.assertEqual(again.next_number, 20300)
        self.assertEqual(ReceiptSequence.objects.filter(key="MOT").count(), 1)

    def test_first_and_subsequent_allocation(self):
        p1 = self._pay("5000.00", key="rcp-1")
        p2 = self._pay("3000.00", key="rcp-2")
        r1 = self._issue(p1)
        r2 = self._issue(p2)
        self.assertEqual(r1.receipt_number, "MOT20270")
        self.assertEqual(r2.receipt_number, "MOT20271")
        seq = ReceiptSequence.objects.get(key="MOT")
        self.assertEqual(seq.next_number, 20272)

    def test_no_annual_or_monthly_reset(self):
        ensure_mot_receipt_sequence()
        seq = ReceiptSequence.objects.get(key="MOT")
        seq.next_number = 20999
        seq.save(update_fields=["next_number", "updated_at"])
        # Calendar-year boundary must not reset MOT (unlike PAY-YYYY-).
        from datetime import date

        with mock.patch(
            "django.utils.timezone.localdate",
            return_value=date(2027, 1, 1),
        ):
            pay = self._pay("100.00", key="rcp-year")
            receipt = self._issue(pay)
        self.assertEqual(receipt.receipt_number, "MOT20999")
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, 21000)

    def test_no_financial_year_reset(self):
        """Indian FY boundary (31 Mar → 1 Apr) must not reset MOT."""
        from datetime import date

        ensure_mot_receipt_sequence()
        seq = ReceiptSequence.objects.get(key="MOT")
        seq.next_number = 20500
        seq.save(update_fields=["next_number", "updated_at"])
        with mock.patch(
            "django.utils.timezone.localdate",
            return_value=date(2027, 4, 1),
        ):
            pay = self._pay("100.00", key="rcp-fy")
            receipt = self._issue(pay)
        self.assertEqual(receipt.receipt_number, "MOT20500")
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, 20501)

    def test_number_expands_beyond_five_digits(self):
        self.assertEqual(format_mot_receipt_number(99999), "MOT99999")
        self.assertEqual(format_mot_receipt_number(100000), "MOT100000")
        ensure_mot_receipt_sequence()
        seq = ReceiptSequence.objects.get(key="MOT")
        seq.next_number = 100000
        seq.save(update_fields=["next_number", "updated_at"])
        pay = self._pay("100.00", key="rcp-wide")
        receipt = self._issue(pay)
        self.assertEqual(receipt.receipt_number, "MOT100000")

    def test_collision_detection(self):
        pay = self._pay("100.00", key="rcp-col")
        self._issue(pay)
        conflicts = detect_mot_collision(next_number=20270)
        self.assertIn("MOT20270", conflicts)

    def test_ensure_detects_conflict_when_sequence_missing(self):
        pay = self._pay("100.00", key="rcp-conflict-init")
        self._issue(pay)
        ReceiptSequence.objects.filter(key="MOT").delete()
        with self.assertRaises(ValidationError):
            ensure_mot_receipt_sequence(initial_next=20270)
        self.assertTrue(Receipt.objects.filter(receipt_number="MOT20270").exists())
        self.assertFalse(ReceiptSequence.objects.filter(key="MOT").exists())

    def test_duplicate_receipt_rejected(self):
        pay = self._pay("100.00", key="rcp-dup")
        self._issue(pay)
        with self.assertRaises(ValidationError):
            self._issue(pay)

    def test_reversed_payment_rejected(self):
        pay = self._pay("100.00", key="rcp-rev")
        reverse_payment(payment=pay, user=self.director, reason="Wrong entry")
        with self.assertRaises(ValidationError):
            self._issue(pay)

    def test_record_payment_does_not_auto_issue(self):
        before = Receipt.objects.count()
        self._pay("250.00", key="rcp-noauto")
        self.assertEqual(Receipt.objects.count(), before)

    def test_snapshot_math_and_unknown_standard_fee(self):
        self.assertIsNone(self.admission.standard_fee_at_admission)
        p1 = self._pay("4000.00", key="rcp-snap1")
        p2 = self._pay("2000.00", key="rcp-snap2")
        r2 = self._issue(p2, user=self.finance)
        self.assertEqual(r2.previous_valid_paid_snapshot, Decimal("4000.00"))
        self.assertEqual(r2.payment_amount_snapshot, Decimal("2000.00"))
        self.assertEqual(r2.total_valid_paid_snapshot, Decimal("6000.00"))
        self.assertEqual(r2.outstanding_snapshot, Decimal("9000.00"))
        self.assertIsNone(r2.standard_fee_snapshot)
        self.assertEqual(r2.payment_number_snapshot, p2.payment_number)
        self.assertEqual(r2.batch_number_snapshot, p2.batch_at_payment.batch_number)
        self.assertEqual(r2.status, ReceiptStatus.ISSUED)
        # First payment still has no receipt — no historical backfill.
        self.assertFalse(Receipt.objects.filter(payment=p1).exists())

    def test_immutability_of_number_and_snapshots(self):
        pay = self._pay("100.00", key="rcp-imm")
        receipt = self._issue(pay)
        original = receipt.receipt_number
        receipt.receipt_number = "MOT99999"
        receipt.student_name_snapshot = "Tampered"
        receipt.payment_amount_snapshot = Decimal("1.00")
        receipt.status = ReceiptStatus.VOID
        receipt.save()
        receipt.refresh_from_db()
        self.assertEqual(receipt.receipt_number, original)
        self.assertEqual(receipt.student_name_snapshot, "Receipt Student")
        self.assertEqual(receipt.payment_amount_snapshot, Decimal("100.00"))
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)

    def test_atomic_rollback_does_not_consume_number(self):
        ensure_mot_receipt_sequence()
        pay = self._pay("100.00", key="rcp-roll")
        before = ReceiptSequence.objects.get(key="MOT").next_number
        with mock.patch(
            "apps.finance.models.Receipt.save",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                self._issue(pay)
        self.assertEqual(Receipt.objects.count(), 0)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before)

    def test_void_does_not_decrement_sequence(self):
        pay = self._pay("100.00", key="rcp-voidseq")
        receipt = self._issue(pay)
        after_issue = ReceiptSequence.objects.get(key="MOT").next_number
        reverse_payment(
            payment=pay,
            user=self.director,
            reason="Test void metadata",
        )
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, ReceiptStatus.VOID)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, after_issue)

    def test_admin_protection(self):
        seq_admin = ReceiptSequenceAdmin(ReceiptSequence, site)
        rcp_admin = ReceiptAdmin(Receipt, site)
        request = type("R", (), {"user": self.admin})()
        self.assertFalse(seq_admin.has_add_permission(request))
        self.assertFalse(seq_admin.has_delete_permission(request))
        self.assertFalse(rcp_admin.has_add_permission(request))
        self.assertFalse(rcp_admin.has_delete_permission(request))
        self.assertIn("receipt_number", rcp_admin.readonly_fields)
        self.assertIn("next_number", seq_admin.readonly_fields)

    def test_print_permission_matrix(self):
        self.assertTrue(can_print_receipts(self.director))
        self.assertTrue(can_print_receipts(self.admin))
        self.assertTrue(can_print_receipts(self.finance))
        self.assertFalse(can_print_receipts(self.counsellor))

    def test_unique_receipt_number_constraint(self):
        p1 = self._pay("100.00", key="rcp-u1")
        p2 = self._pay("100.00", key="rcp-u2")
        r1 = self._issue(p1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Receipt.objects.create(
                    receipt_number=r1.receipt_number,
                    payment=p2,
                    status=ReceiptStatus.ISSUED,
                    issued_at=timezone.now(),
                    issued_by=self.admin,
                    student_name_snapshot="X",
                    admission_number_snapshot="ADM-X",
                    course_name_snapshot="C",
                    agreed_fee_snapshot=Decimal("15000.00"),
                    previous_valid_paid_snapshot=Decimal("0.00"),
                    payment_amount_snapshot=Decimal("100.00"),
                    total_valid_paid_snapshot=Decimal("100.00"),
                    outstanding_snapshot=Decimal("14900.00"),
                    payment_mode_snapshot=PaymentMode.CASH,
                    payment_date_snapshot=timezone.localdate(),
                    payment_number_snapshot=p2.payment_number,
                    company_name_snapshot="Co",
                    centre_name_snapshot="Centre",
                )


class ReceiptMigrationSeedTests(TestCase):
    def test_migration_seeded_sequence(self):
        seq = ReceiptSequence.objects.get(key="MOT")
        self.assertEqual(seq.next_number, MOT_INITIAL_NEXT)
        self.assertEqual(Receipt.objects.count(), 0)
