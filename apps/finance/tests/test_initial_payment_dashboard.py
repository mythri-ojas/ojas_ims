"""P015-B2: optional initial payment on admission create and dashboard collections."""

from datetime import timedelta
from decimal import Decimal
from unittest import mock
import uuid

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import create_admission_with_optional_payment
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from apps.finance.models import Payment
from apps.finance.services import (
    admission_financial_summary,
    collections_reconcile_with_unallocated,
    outstanding_balance,
    payment_status_for,
    record_payment,
    todays_batch_collections,
    todays_collection_summary,
    todays_unallocated_collections,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    AdmissionPaymentStatus,
    EnquiryStatus,
    PaymentMode,
    PaymentStatus,
)
from common.permissions import can_offer_initial_payment, can_view_dashboard_finance


class InitialPaymentPermissionTests(TestCase):
    def test_offer_requires_manage_and_collect(self):
        admin = make_user(username="ip_admin", role=User.Role.ADMIN)
        director = make_user(username="ip_dir", role=User.Role.DIRECTOR)
        manager = make_user(username="ip_mgr", role=User.Role.MANAGER)
        finance = make_user(username="ip_fin", role=User.Role.FINANCE)
        counsellor = make_user(username="ip_cou", role=User.Role.COUNSELLOR)
        self.assertTrue(can_offer_initial_payment(admin))
        self.assertTrue(can_offer_initial_payment(director))
        self.assertFalse(can_offer_initial_payment(manager))
        self.assertFalse(can_offer_initial_payment(finance))
        self.assertFalse(can_offer_initial_payment(counsellor))
        self.assertTrue(can_view_dashboard_finance(counsellor))
        self.assertTrue(can_view_dashboard_finance(finance))


class InitialPaymentAdmissionTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="ip_adm2", role=User.Role.ADMIN)
        self.manager = make_user(username="ip_mgr2", role=User.Role.MANAGER)
        self.course = make_course(name="Initial Pay Course", course_code="IP")
        self.course.standard_fee = Decimal("20000.00")
        self.course.save(update_fields=["standard_fee"])
        self.batch = make_batch_for_course(
            self.course,
            user=self.manager,
            name="IP Faculty",
            mobile="9000810001",
        )
        self.batch.max_capacity = 5
        self.batch.save(update_fields=["max_capacity"])

    def _payload(self, **overrides):
        data = {
            "student_name": "Initial Student",
            "mobile": "9876520001",
            "email": "",
            "qualification": "",
            "batch": self.batch.pk,
            "admission_date": timezone.localdate().isoformat(),
            "agreed_fee": "15000.00",
            "remarks": "",
            "enquiry": "",
        }
        data.update(overrides)
        return data

    def test_admission_without_initial_payment(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("admission_create"), self._payload())
        self.assertEqual(response.status_code, 302)
        admission = Admission.objects.get()
        self.assertEqual(admission.standard_fee_at_admission, Decimal("20000.00"))
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(outstanding_balance(admission), Decimal("15000.00"))
        self.assertEqual(
            payment_status_for(admission),
            AdmissionPaymentStatus.UNPAID,
        )

    def test_admission_with_cash_initial_payment(self):
        self.client.force_login(self.admin)
        key = uuid.uuid4().hex
        response = self.client.post(
            reverse("admission_create"),
            self._payload(
                collect_initial_payment="on",
                amount="5000.00",
                mode=PaymentMode.CASH,
                external_reference="",
                remarks="Opening cash",
                idempotency_key=key,
            ),
        )
        self.assertEqual(response.status_code, 302)
        admission = Admission.objects.get()
        payment = Payment.objects.get()
        self.assertEqual(payment.mode, PaymentMode.CASH)
        self.assertEqual(payment.amount, Decimal("5000.00"))
        self.assertEqual(payment.status, PaymentStatus.POSTED)
        self.assertEqual(outstanding_balance(admission), Decimal("10000.00"))
        self.assertEqual(
            payment_status_for(admission),
            AdmissionPaymentStatus.PARTIALLY_PAID,
        )
        detail = self.client.get(reverse("admission_detail", kwargs={"pk": admission.pk}))
        self.assertContains(detail, payment.payment_number)
        self.assertContains(detail, "internal identifiers")

    def test_admission_with_online_initial_payment(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("admission_create"),
            self._payload(
                mobile="9876520002",
                collect_initial_payment="on",
                amount="7500.00",
                mode=PaymentMode.UPI,
                external_reference="UPIREF9001",
                remarks="",
                idempotency_key=uuid.uuid4().hex,
            ),
        )
        self.assertEqual(response.status_code, 302)
        payment = Payment.objects.get()
        self.assertEqual(payment.mode, PaymentMode.UPI)
        self.assertEqual(payment.external_reference, "UPIREF9001")

    def test_missing_transaction_reference_rejected(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("admission_create"),
            self._payload(
                mobile="9876520003",
                collect_initial_payment="on",
                amount="1000.00",
                mode=PaymentMode.CARD,
                external_reference="",
                idempotency_key=uuid.uuid4().hex,
            ),
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Admission.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
        self.assertIn("external_reference", response.context["payment_form"].errors)

    def test_invalid_and_overpayment_rejected(self):
        self.client.force_login(self.admin)
        invalid = self.client.post(
            reverse("admission_create"),
            self._payload(
                mobile="9876520004",
                collect_initial_payment="on",
                amount="0.00",
                mode=PaymentMode.CASH,
                idempotency_key=uuid.uuid4().hex,
            ),
        )
        self.assertEqual(invalid.status_code, 400)
        over = self.client.post(
            reverse("admission_create"),
            self._payload(
                mobile="9876520005",
                collect_initial_payment="on",
                amount="15000.01",
                mode=PaymentMode.CASH,
                idempotency_key=uuid.uuid4().hex,
            ),
        )
        self.assertEqual(over.status_code, 400)
        self.assertEqual(Admission.objects.count(), 0)

    def test_duplicate_submission_protection(self):
        self.client.force_login(self.admin)
        key = "dup-initial-key-1"
        first = self.client.post(
            reverse("admission_create"),
            self._payload(
                mobile="9876520006",
                collect_initial_payment="on",
                amount="2000.00",
                mode=PaymentMode.CASH,
                idempotency_key=key,
            ),
        )
        self.assertEqual(first.status_code, 302)
        admission = Admission.objects.get()
        # Same key via service path returns same payment; second create uses new admission.
        again = record_payment(
            admission=admission,
            amount="2000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key=key,
        )
        self.assertEqual(Payment.objects.filter(admission=admission).count(), 1)
        self.assertEqual(again.amount, Decimal("2000.00"))

    def test_unauthorized_manager_initial_payment_rejected(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("admission_create"),
            self._payload(
                mobile="9876520007",
                collect_initial_payment="on",
                amount="1000.00",
                mode=PaymentMode.CASH,
                idempotency_key=uuid.uuid4().hex,
            ),
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Admission.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    def test_manager_create_without_payment_still_works(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("admission_create"),
            self._payload(mobile="9876520008"),
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Payment.objects.count(), 0)

    def test_atomic_rollback_after_payment_failure(self):
        admission_stub = Admission(
            student_name="Rollback Student",
            mobile="9876520009",
            course=self.course,
            batch=self.batch,
            admission_date=timezone.localdate(),
            agreed_fee=Decimal("15000.00"),
            created_by=self.admin,
            updated_by=self.admin,
        )
        with mock.patch(
            "apps.finance.services.record_payment",
            side_effect=ValidationError("forced payment failure"),
        ):
            with self.assertRaises(ValidationError):
                create_admission_with_optional_payment(
                    admission=admission_stub,
                    user=self.admin,
                    initial_payment={
                        "amount": Decimal("1000.00"),
                        "mode": PaymentMode.CASH,
                        "payment_date": timezone.localdate(),
                        "external_reference": "",
                        "remarks": "",
                        "idempotency_key": uuid.uuid4().hex,
                    },
                )
        self.assertEqual(Admission.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    def test_atomic_enquiry_conversion_rollback(self):
        enquiry = make_enquiry(
            user=self.admin,
            course=self.course,
            candidate_name="Convert Fail",
            mobile="9876520010",
            status=EnquiryStatus.INTERESTED,
        )
        with mock.patch(
            "apps.finance.services.record_payment",
            side_effect=ValidationError("forced payment failure"),
        ):
            with self.assertRaises(ValidationError):
                create_admission_with_optional_payment(
                    enquiry=enquiry,
                    batch=self.batch,
                    agreed_fee=Decimal("15000.00"),
                    admission_date=timezone.localdate(),
                    student_name="Convert Fail",
                    mobile="9876520010",
                    user=self.admin,
                    initial_payment={
                        "amount": Decimal("1000.00"),
                        "mode": PaymentMode.CASH,
                        "payment_date": timezone.localdate(),
                        "external_reference": "",
                        "remarks": "",
                        "idempotency_key": uuid.uuid4().hex,
                    },
                )
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.INTERESTED)
        self.assertEqual(Admission.objects.count(), 0)

    def test_conversion_with_initial_payment(self):
        enquiry = make_enquiry(
            user=self.admin,
            course=self.course,
            candidate_name="Convert Pay",
            mobile="9876520011",
            status=EnquiryStatus.INTERESTED,
        )
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("admission_create"),
            self._payload(
                student_name="Convert Pay",
                mobile="9876520011",
                enquiry=enquiry.pk,
                collect_initial_payment="on",
                amount="3000.00",
                mode=PaymentMode.BANK_TRANSFER,
                external_reference="NEFT9988",
                idempotency_key=uuid.uuid4().hex,
            ),
        )
        self.assertEqual(response.status_code, 302)
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.CONVERTED)
        admission = Admission.objects.get()
        self.assertEqual(admission.enquiry_id, enquiry.pk)
        self.assertEqual(Payment.objects.filter(admission=admission).count(), 1)

    def test_capacity_still_enforced_with_initial_payment(self):
        self.batch.max_capacity = 1
        self.batch.save(update_fields=["max_capacity"])
        self.client.force_login(self.admin)
        first = self.client.post(
            reverse("admission_create"),
            self._payload(
                mobile="9876520012",
                collect_initial_payment="on",
                amount="500.00",
                mode=PaymentMode.CASH,
                idempotency_key=uuid.uuid4().hex,
            ),
        )
        self.assertEqual(first.status_code, 302)
        blocked = self.client.post(
            reverse("admission_create"),
            self._payload(
                student_name="Overflow",
                mobile="9876520013",
                collect_initial_payment="on",
                amount="500.00",
                mode=PaymentMode.CASH,
                idempotency_key=uuid.uuid4().hex,
            ),
        )
        self.assertEqual(blocked.status_code, 400)
        self.assertEqual(Admission.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 1)


class DashboardCollectionsTests(TestCase):
    def setUp(self):
        self.finance = make_user(username="dash_col_fin", role=User.Role.FINANCE)
        self.manager = make_user(username="dash_col_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="Dash Collect Course", course_code="DC")
        self.admission = make_admission(
            course=self.course,
            user=self.manager,
            agreed_fee="10000.00",
            mobile="9876530001",
        )
        self.batch = self.admission.batch

    def test_latest_admissions_payment_status(self):
        record_payment(
            admission=self.admission,
            amount="4000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="dash-stat-1",
        )
        context = build_dashboard_context(user=self.finance)
        self.assertTrue(context["show_admission_payment_status"])
        latest = context["latest_admissions"][0]
        self.assertEqual(
            latest.finance["payment_status"],
            AdmissionPaymentStatus.PARTIALLY_PAID,
        )
        self.assertEqual(latest.finance["payment_status_label"], "Partially Paid")

    def test_todays_collections_cash_online_and_reconciliation(self):
        other = make_admission(
            course=make_course(name="Dash Collect B", course_code="DB"),
            user=self.manager,
            agreed_fee="8000.00",
            mobile="9876530002",
        )
        record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="col-cash",
        )
        record_payment(
            admission=self.admission,
            amount="1500.00",
            mode=PaymentMode.UPI,
            external_reference="UPI-COL-1",
            user=self.finance,
            idempotency_key="col-upi",
        )
        record_payment(
            admission=other,
            amount="2000.00",
            mode=PaymentMode.CARD,
            external_reference="CARD-COL-1",
            user=self.finance,
            idempotency_key="col-card",
        )
        yesterday = timezone.localdate() - timedelta(days=1)
        old = record_payment(
            admission=other,
            amount="999.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="col-old",
        )
        Payment.objects.filter(pk=old.pk).update(payment_date=yesterday)
        reversed_pay = record_payment(
            admission=other,
            amount="50.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="col-rev",
        )
        Payment.objects.filter(pk=reversed_pay.pk).update(
            status=PaymentStatus.REVERSED,
            reversed_by=self.finance,
            reversed_at=timezone.now(),
            reversal_reason="Test exclusion from valid collections",
        )

        summary = todays_collection_summary()
        self.assertEqual(summary["cash"], Decimal("1000.00"))
        self.assertEqual(summary["online"], Decimal("3500.00"))
        self.assertEqual(summary["total"], Decimal("4500.00"))
        self.assertTrue(summary["reconciles"])

        rows = todays_batch_collections()
        unallocated = todays_unallocated_collections()
        self.assertEqual(unallocated["total"], Decimal("0.00"))
        self.assertTrue(
            collections_reconcile_with_unallocated(
                summary=summary,
                batch_rows=rows,
                unallocated=unallocated,
            )
        )
        self.assertTrue(all(r["reconciles"] for r in rows))

        context = build_dashboard_context(user=self.finance)
        self.assertEqual(context["finance_summary"]["total"], Decimal("4500.00"))
        self.assertEqual(len(context["batch_collections"]), 2)
        self.assertTrue(context["collections_reconcile"])

    def test_dashboard_hides_finance_without_user(self):
        context = build_dashboard_context()
        self.assertFalse(context["finance_section_available"])
        self.assertIsNone(context["finance_summary"])

    def test_dashboard_finance_query_budget(self):
        record_payment(
            admission=self.admission,
            amount="100.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="q-budget",
        )
        with CaptureQueriesContext(connection) as captured:
            context = build_dashboard_context(user=self.finance)
        self.assertLessEqual(len(captured), context["dashboard_query_budget"] + 3)
        summary = admission_financial_summary(self.admission)
        self.assertEqual(summary["outstanding"], Decimal("9900.00"))
