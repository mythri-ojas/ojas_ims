"""P016-B2 automatic receipt issuance + payment integration tests."""

from datetime import date
from decimal import Decimal
from unittest import mock

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import create_admission_with_optional_payment
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.enquiries.models import Enquiry
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.models import Receipt, ReceiptSequence
from apps.finance.services import (
    MOT_INITIAL_NEXT,
    approve_fee_change_request,
    create_fee_change_request,
    create_official_receipt,
    payment_official_receipt,
    receipt_issuance_is_active,
    receipt_live_activation_blocked_reason,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    AdmissionStatus,
    EnquiryStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)


def _enable_synthetic(**extra):
    opts = {
        "RECEIPT_ISSUANCE_ENABLED": True,
        "RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED": True,
        "RECEIPT_EXTERNAL_REGISTER_VERIFIED": False,
        "RECEIPT_VOID_INTEGRATION_READY": False,
    }
    opts.update(extra)
    return override_settings(**opts)


class ReceiptIssuanceIntegrationTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="iss_admin", role=User.Role.ADMIN)
        self.director = make_user(username="iss_dir", role=User.Role.DIRECTOR)
        self.counsellor = make_user(username="iss_cou", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Issue Course", course_code="IC")
        self.batch = make_batch_for_course(
            self.course, user=self.admin, mobile="9000111222", name="Issue Faculty"
        )

    def test_issuance_disabled_by_default(self):
        self.assertFalse(receipt_issuance_is_active())
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541001",
        )
        before = ReceiptSequence.objects.get(key="MOT").next_number
        pay = record_payment(
            admission=adm,
            amount="5000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-off-1",
        )
        self.assertIsNone(payment_official_receipt(pay))
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before)

    def test_void_ready_alone_does_not_enable_live_issuance(self):
        """P016-B4A: VOID readiness is not a cutover by itself."""
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=False,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=False,
            RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
            RECEIPT_VOID_INTEGRATION_READY=True,
        ):
            self.assertFalse(receipt_issuance_is_active())
            reason = receipt_live_activation_blocked_reason()
            self.assertIn("RECEIPT_ISSUANCE_ENABLED=False", reason or "")

    def test_external_gate_blocks_live_without_clearance(self):
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=True,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=False,
            RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
            RECEIPT_VOID_INTEGRATION_READY=False,
        ):
            self.assertFalse(receipt_issuance_is_active())
            reason = receipt_live_activation_blocked_reason()
            self.assertIn("External receipt register", reason or "")

    @_enable_synthetic()
    def test_scenario_a_admission_without_payment(self):
        before = ReceiptSequence.objects.get(key="MOT").next_number
        admission = Admission(
            student_name="No Pay Student",
            mobile="9876541002",
            course=self.course,
            batch=self.batch,
            admission_date=date.today(),
            agreed_fee=Decimal("15000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.admin,
            updated_by=self.admin,
        )
        admission, payment = create_admission_with_optional_payment(
            admission=admission,
            user=self.admin,
            initial_payment=None,
        )
        self.assertIsNone(payment)
        self.assertEqual(Receipt.objects.count(), 0)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before)

    @_enable_synthetic()
    def test_scenario_b_first_initial_payment(self):
        admission = Admission(
            student_name="Initial Pay",
            mobile="9876541003",
            course=self.course,
            batch=self.batch,
            admission_date=date.today(),
            agreed_fee=Decimal("15000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.admin,
            updated_by=self.admin,
        )
        admission, payment = create_admission_with_optional_payment(
            admission=admission,
            user=self.admin,
            initial_payment={
                "amount": Decimal("5000.00"),
                "mode": PaymentMode.CASH,
                "external_reference": "",
                "remarks": "",
                "idempotency_key": "iss-init-1",
            },
        )
        receipt = payment_official_receipt(payment)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt.receipt_number, "MOT20270")
        self.assertEqual(receipt.previous_valid_paid_snapshot, Decimal("0.00"))
        self.assertEqual(receipt.payment_amount_snapshot, Decimal("5000.00"))
        self.assertEqual(receipt.total_valid_paid_snapshot, Decimal("5000.00"))
        self.assertEqual(receipt.outstanding_snapshot, Decimal("10000.00"))
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, 20271)

    @_enable_synthetic()
    def test_scenario_c_installment(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541004",
        )
        p1 = record_payment(
            admission=adm,
            amount="5000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-c1",
        )
        p2 = record_payment(
            admission=adm,
            amount="3000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-c2",
        )
        r1 = payment_official_receipt(p1)
        r2 = payment_official_receipt(p2)
        self.assertEqual(r1.receipt_number, "MOT20270")
        self.assertEqual(r2.receipt_number, "MOT20271")
        self.assertEqual(r2.previous_valid_paid_snapshot, Decimal("5000.00"))
        self.assertEqual(r2.total_valid_paid_snapshot, Decimal("8000.00"))
        self.assertEqual(r2.outstanding_snapshot, Decimal("7000.00"))
        r1.refresh_from_db()
        self.assertEqual(r1.receipt_number, "MOT20270")

    @_enable_synthetic()
    def test_scenario_d_idempotent_retry(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541005",
        )
        first = record_payment(
            admission=adm,
            amount="3000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-dup",
        )
        seq_after = ReceiptSequence.objects.get(key="MOT").next_number
        second = record_payment(
            admission=adm,
            amount="3000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-dup",
        )
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(payment_official_receipt(first).pk, payment_official_receipt(second).pk)
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, seq_after)

    @_enable_synthetic()
    def test_scenario_e_receipt_failure_rolls_back_admission(self):
        admission = Admission(
            student_name="Rollback Student",
            mobile="9876541006",
            course=self.course,
            batch=self.batch,
            admission_date=date.today(),
            agreed_fee=Decimal("15000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.admin,
            updated_by=self.admin,
        )
        before_seq = ReceiptSequence.objects.get(key="MOT").next_number
        with mock.patch(
            "apps.finance.services.create_official_receipt",
            side_effect=ValidationError("forced receipt failure"),
        ):
            with self.assertRaises(ValidationError):
                create_admission_with_optional_payment(
                    admission=admission,
                    user=self.admin,
                    initial_payment={
                        "amount": Decimal("5000.00"),
                        "mode": PaymentMode.CASH,
                        "external_reference": "",
                        "remarks": "",
                        "idempotency_key": "iss-fail-1",
                    },
                )
        self.assertFalse(Admission.objects.filter(mobile="9876541006").exists())
        self.assertEqual(Receipt.objects.count(), 0)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before_seq)

    def test_scenario_f_disabled_payment_ok(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541007",
        )
        before = ReceiptSequence.objects.get(key="MOT").next_number
        pay = record_payment(
            admission=adm,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-f",
        )
        self.assertEqual(pay.status, PaymentStatus.POSTED)
        self.assertIsNone(payment_official_receipt(pay))
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before)

    @_enable_synthetic()
    def test_scenario_g_historical_retry_no_backfill(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541008",
        )
        with override_settings(RECEIPT_ISSUANCE_ENABLED=False):
            old = record_payment(
                admission=adm,
                amount="2000.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="iss-hist",
            )
        self.assertIsNone(payment_official_receipt(old))
        before = ReceiptSequence.objects.get(key="MOT").next_number
        again = record_payment(
            admission=adm,
            amount="2000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-hist",
        )
        self.assertEqual(again.pk, old.pk)
        self.assertIsNone(payment_official_receipt(again))
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before)

    @_enable_synthetic()
    def test_scenario_h_fee_change_then_new_receipt(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541009",
        )
        p1 = record_payment(
            admission=adm,
            amount="5000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-h1",
        )
        p2 = record_payment(
            admission=adm,
            amount="3000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-h2",
        )
        r_old = payment_official_receipt(p1)
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee="12000.00",
            reason="Approved reduction for tests",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.admin)
        adm.refresh_from_db()
        self.assertEqual(adm.agreed_fee, Decimal("12000.00"))
        p3 = record_payment(
            admission=adm,
            amount="2000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-h3",
        )
        r_new = payment_official_receipt(p3)
        self.assertEqual(r_new.agreed_fee_snapshot, Decimal("12000.00"))
        self.assertEqual(r_new.previous_valid_paid_snapshot, Decimal("8000.00"))
        self.assertEqual(r_new.total_valid_paid_snapshot, Decimal("10000.00"))
        self.assertEqual(r_new.outstanding_snapshot, Decimal("2000.00"))
        r_old.refresh_from_db()
        self.assertEqual(r_old.agreed_fee_snapshot, Decimal("15000.00"))
        self.assertEqual(payment_official_receipt(p2).agreed_fee_snapshot, Decimal("15000.00"))

    @_enable_synthetic()
    def test_scenario_i_batch_transfer(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541010",
        )
        p1 = record_payment(
            admission=adm,
            amount="4000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-i1",
        )
        batch_a = p1.batch_at_payment_id
        batch_b = make_batch_for_course(
            self.course, user=self.admin, mobile="9000222333", name="Transfer Fac"
        )
        adm.batch = batch_b
        adm.save(update_fields=["batch", "updated_at"])
        p2 = record_payment(
            admission=adm,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-i2",
        )
        r1 = payment_official_receipt(p1)
        r2 = payment_official_receipt(p2)
        self.assertEqual(p1.batch_at_payment_id, batch_a)
        self.assertEqual(p2.batch_at_payment_id, batch_b.pk)
        self.assertEqual(r1.batch_number_snapshot, p1.batch_at_payment.batch_number)
        self.assertEqual(r2.batch_number_snapshot, batch_b.batch_number)

    @_enable_synthetic()
    def test_scenario_j_reversal_auto_voids_issued_receipt(self):
        """P016-B4: temporary ISSUED reverse guard replaced by atomic VOID."""
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541011",
        )
        with_receipt = record_payment(
            admission=adm,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="iss-j1",
        )
        receipt = payment_official_receipt(with_receipt)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)
        reverse_payment(
            payment=with_receipt,
            user=self.director,
            reason="Authorized reverse voids receipt",
        )
        with_receipt.refresh_from_db()
        receipt.refresh_from_db()
        self.assertEqual(with_receipt.status, PaymentStatus.REVERSED)
        self.assertEqual(receipt.status, ReceiptStatus.VOID)
        self.assertEqual(receipt.void_reason, "Authorized reverse voids receipt")
        self.assertEqual(receipt.voided_by_id, self.director.pk)

        with override_settings(RECEIPT_ISSUANCE_ENABLED=False):
            no_receipt = record_payment(
                admission=adm,
                amount="500.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="iss-j2",
            )
        reverse_payment(
            payment=no_receipt,
            user=self.director,
            reason="Allowed without receipt",
        )
        no_receipt.refresh_from_db()
        self.assertEqual(no_receipt.status, PaymentStatus.REVERSED)
        self.assertIsNone(payment_official_receipt(no_receipt))

    @_enable_synthetic()
    def test_scenario_conversion_with_receipt(self):
        enquiry = Enquiry.objects.create(
            candidate_name="Convert Candidate",
            mobile="9876541012",
            course=self.course,
            status=EnquiryStatus.INTERESTED,
            created_by=self.counsellor,
        )
        admission, payment = create_admission_with_optional_payment(
            enquiry=enquiry,
            batch=self.batch,
            agreed_fee=Decimal("10000.00"),
            admission_date=date.today(),
            student_name="Convert Candidate",
            mobile="9876541012",
            email="",
            qualification="",
            remarks="",
            user=self.admin,
            initial_payment={
                "amount": Decimal("2500.00"),
                "mode": PaymentMode.UPI,
                "external_reference": "UPI123456",
                "remarks": "",
                "idempotency_key": "iss-conv-1",
            },
        )
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.CONVERTED)
        self.assertIsNotNone(payment_official_receipt(payment))

    def test_collect_payment_message_includes_receipt_when_enabled(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            mobile="9876541013",
        )
        self.client.force_login(self.admin)
        with _enable_synthetic():
            response = self.client.post(
                reverse("collect_payment", kwargs={"admission_pk": adm.pk}),
                {
                    "amount": "1500.00",
                    "mode": PaymentMode.CASH,
                    "payment_date": date.today().isoformat(),
                    "external_reference": "",
                    "remarks": "",
                    "idempotency_key": "iss-http-1",
                },
            )
        self.assertEqual(response.status_code, 302)
        detail = self.client.get(reverse("admission_detail", kwargs={"pk": adm.pk}))
        self.assertContains(detail, "MOT20270")
        self.assertContains(detail, "Official receipt")
