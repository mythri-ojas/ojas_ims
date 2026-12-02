"""P015-B2F: payment-time batch attribution and dashboard unallocated totals."""

from datetime import time, timedelta
from decimal import Decimal
from unittest import mock
import uuid

from django.db import IntegrityError, connection
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import (
    create_admission_with_optional_payment,
    save_new_admission,
)
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.batches.models import Batch
from apps.batches.services import save_new_batch
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from apps.faculty.models import Faculty
from apps.finance.models import Payment
from apps.finance.services import (
    collections_reconcile_with_unallocated,
    net_paid,
    outstanding_balance,
    record_payment,
    todays_batch_collections,
    todays_collection_summary,
    todays_unallocated_collections,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    AdmissionStatus,
    BatchStatus,
    EnquiryStatus,
    PaymentMode,
    PaymentStatus,
)


class BatchAtPaymentCaptureTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b2f_admin", role=User.Role.ADMIN)
        self.finance = make_user(username="b2f_fin", role=User.Role.FINANCE)
        self.manager = make_user(username="b2f_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="B2F Course", course_code="BF")
        self.admission = make_admission(
            course=self.course,
            user=self.manager,
            agreed_fee="10000.00",
            mobile="9876600001",
        )
        self.batch_a = self.admission.batch

    def test_record_payment_captures_current_batch(self):
        payment = record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-cap-1",
        )
        self.assertEqual(payment.batch_at_payment_id, self.batch_a.pk)

    def test_initial_payment_captures_selected_batch(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("admission_create"),
            {
                "student_name": "Initial Snap",
                "mobile": "9876600002",
                "email": "",
                "qualification": "",
                "batch": self.batch_a.pk,
                "admission_date": timezone.localdate().isoformat(),
                "agreed_fee": "9000.00",
                "remarks": "",
                "enquiry": "",
                "collect_initial_payment": "on",
                "amount": "1500.00",
                "mode": PaymentMode.CASH,
                "external_reference": "",
                "idempotency_key": uuid.uuid4().hex,
            },
        )
        self.assertEqual(response.status_code, 302)
        payment = Payment.objects.latest("id")
        self.assertEqual(payment.batch_at_payment_id, self.batch_a.pk)

    def test_conversion_initial_payment_captures_batch(self):
        enquiry = make_enquiry(
            user=self.admin,
            course=self.course,
            candidate_name="Convert Snap",
            mobile="9876600003",
            status=EnquiryStatus.INTERESTED,
        )
        admission, payment = create_admission_with_optional_payment(
            enquiry=enquiry,
            batch=self.batch_a,
            agreed_fee=Decimal("8000.00"),
            admission_date=timezone.localdate(),
            student_name="Convert Snap",
            mobile="9876600003",
            user=self.admin,
            initial_payment={
                "amount": Decimal("500.00"),
                "mode": PaymentMode.UPI,
                "payment_date": timezone.localdate(),
                "external_reference": "UPIB2F1",
                "remarks": "",
                "idempotency_key": uuid.uuid4().hex,
            },
        )
        self.assertIsNotNone(payment)
        self.assertEqual(payment.batch_at_payment_id, self.batch_a.pk)
        self.assertEqual(admission.batch_id, self.batch_a.pk)

    def test_batch_transfer_preserves_prior_payment_attribution(self):
        # Acceptance scenario: ₹5,000 on Batch A, transfer, ₹3,000 on Batch B.
        payment = record_payment(
            admission=self.admission,
            amount="5000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-xfer-old",
        )
        batch_b = make_batch_for_course(
            self.course,
            user=self.manager,
            name="B2F Faculty B",
            mobile="9000820002",
        )
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("admission_update", kwargs={"pk": self.admission.pk}),
            {
                "student_name": self.admission.student_name,
                "mobile": self.admission.mobile,
                "batch": batch_b.pk,
                "admission_date": self.admission.admission_date.isoformat(),
                "agreed_fee": "10000.00",
                "remarks": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.admission.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(self.admission.batch_id, batch_b.pk)
        self.assertEqual(payment.batch_at_payment_id, self.batch_a.pk)
        self.assertEqual(payment.amount, Decimal("5000.00"))
        self.assertEqual(payment.payment_number, "PAY-2026-0001")

        newer = record_payment(
            admission=self.admission,
            amount="3000.00",
            mode=PaymentMode.CARD,
            external_reference="CARD-B2F",
            user=self.finance,
            idempotency_key="b2f-xfer-new",
        )
        self.assertEqual(newer.batch_at_payment_id, batch_b.pk)
        self.assertEqual(net_paid(self.admission), Decimal("8000.00"))
        self.assertEqual(outstanding_balance(self.admission), Decimal("2000.00"))
        rows = {row["batch_id"]: row for row in todays_batch_collections()}
        self.assertEqual(rows[self.batch_a.pk]["total"], Decimal("5000.00"))
        self.assertEqual(rows[batch_b.pk]["total"], Decimal("3000.00"))

    def test_snapshot_frozen_on_save(self):
        payment = record_payment(
            admission=self.admission,
            amount="300.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b2f-freeze",
        )
        other = make_batch_for_course(
            self.course,
            user=self.manager,
            name="Other Faculty",
            mobile="9000820003",
        )
        payment.batch_at_payment = other
        payment.save()
        payment.refresh_from_db()
        self.assertEqual(payment.batch_at_payment_id, self.batch_a.pk)

    def test_protected_batch_delete(self):
        record_payment(
            admission=self.admission,
            amount="100.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-prot",
        )
        with self.assertRaises(ProtectedError):
            self.batch_a.delete()

    def test_historical_unknown_rows_remain_null(self):
        # Simulate pre-B2F row: no verified payment-time batch.
        orphan = Payment.objects.create(
            payment_number="PAY-2026-0099",
            admission=self.admission,
            batch_at_payment=None,
            amount=Decimal("250.00"),
            payment_date=timezone.localdate(),
            mode=PaymentMode.CASH,
            status=PaymentStatus.POSTED,
            collected_by=self.finance,
        )
        orphan.refresh_from_db()
        self.assertIsNone(orphan.batch_at_payment_id)

    def test_idempotent_and_overpay_still_enforced(self):
        first = record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-idem",
        )
        second = record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-idem",
        )
        self.assertEqual(first.pk, second.pk)
        with self.assertRaises(Exception):
            record_payment(
                admission=self.admission,
                amount="10000.00",
                mode=PaymentMode.CASH,
                user=self.finance,
                idempotency_key="b2f-over",
            )

    def test_atomic_rollback_leaves_no_payment(self):
        with mock.patch(
            "apps.finance.services.allocate_payment_number",
            side_effect=IntegrityError("forced"),
        ):
            with self.assertRaises(Exception):
                record_payment(
                    admission=self.admission,
                    amount="100.00",
                    mode=PaymentMode.CASH,
                    user=self.finance,
                    idempotency_key="b2f-roll",
                )
        self.assertFalse(
            Payment.objects.filter(idempotency_key="b2f-roll").exists()
        )


class BatchAtPaymentDashboardTests(TestCase):
    def setUp(self):
        self.finance = make_user(username="b2f_dash", role=User.Role.FINANCE)
        self.manager = make_user(username="b2f_dash_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="B2F Dash Course", course_code="BD")
        self.admission = make_admission(
            course=self.course,
            user=self.manager,
            agreed_fee="10000.00",
            mobile="9876600101",
        )
        self.batch_a = self.admission.batch

    def test_batch_wise_uses_snapshot_not_current_admission_batch(self):
        payment = record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-dash-1",
        )
        batch_b = make_batch_for_course(
            self.course,
            user=self.manager,
            name="Dash Faculty B",
            mobile="9000820102",
        )
        Admission.objects.filter(pk=self.admission.pk).update(batch=batch_b)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.batch_id, batch_b.pk)
        payment.refresh_from_db()
        self.assertEqual(payment.batch_at_payment_id, self.batch_a.pk)

        rows = todays_batch_collections()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["batch_id"], self.batch_a.pk)
        self.assertEqual(rows[0]["cash"], Decimal("1000.00"))

    def test_unallocated_reconciles_with_summary(self):
        record_payment(
            admission=self.admission,
            amount="400.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-alloc",
        )
        Payment.objects.create(
            payment_number="PAY-2026-0888",
            admission=self.admission,
            batch_at_payment=None,
            amount=Decimal("150.00"),
            payment_date=timezone.localdate(),
            mode=PaymentMode.UPI,
            external_reference="UPI-UNK",
            status=PaymentStatus.POSTED,
            collected_by=self.finance,
        )
        Payment.objects.create(
            payment_number="PAY-2026-0889",
            admission=self.admission,
            batch_at_payment=None,
            amount=Decimal("50.00"),
            payment_date=timezone.localdate(),
            mode=PaymentMode.CASH,
            status=PaymentStatus.REVERSED,
            collected_by=self.finance,
            reversed_by=self.finance,
            reversed_at=timezone.now(),
            reversal_reason="Historical unallocated reversed sample",
        )
        summary = todays_collection_summary()
        rows = todays_batch_collections()
        unallocated = todays_unallocated_collections()
        self.assertEqual(summary["total"], Decimal("550.00"))
        self.assertEqual(unallocated["total"], Decimal("150.00"))
        self.assertEqual(unallocated["online"], Decimal("150.00"))
        self.assertTrue(
            collections_reconcile_with_unallocated(
                summary=summary,
                batch_rows=rows,
                unallocated=unallocated,
            )
        )
        context = build_dashboard_context(user=self.finance)
        self.assertTrue(context["collections_reconcile"])
        self.assertEqual(context["unallocated_collections"]["total"], Decimal("150.00"))
        self.client.force_login(self.finance)
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("Unallocated Historical Collections", html)

    def test_payment_history_shows_payment_batch(self):
        record_payment(
            admission=self.admission,
            amount="200.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-hist",
        )
        self.client.force_login(self.finance)
        response = self.client.get(
            reverse("admission_detail", kwargs={"pk": self.admission.pk})
        )
        self.assertContains(response, self.batch_a.batch_number)
        self.assertContains(response, "At payment")

    def test_query_budget_for_batch_collections(self):
        record_payment(
            admission=self.admission,
            amount="10.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="b2f-q",
        )
        with CaptureQueriesContext(connection) as captured:
            todays_batch_collections()
            todays_unallocated_collections()
            todays_collection_summary()
        self.assertLessEqual(len(captured), 6)
