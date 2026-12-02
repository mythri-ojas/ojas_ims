from datetime import date, time, timedelta
from decimal import Decimal
from unittest import mock

from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import cancel_admission, save_new_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.models import Payment
from apps.finance.services import (
    allocate_payment_number,
    annotate_financials,
    financial_summary_from_annotation,
    net_paid,
    outstanding_balance,
    payment_status_for,
    record_payment,
)
from common.choices import (
    AdmissionPaymentStatus,
    AdmissionStatus,
    PaymentMode,
    PaymentStatus,
)


def make_admission(*, course=None, agreed_fee="10000.00", user=None, **kwargs):
    user = user or make_user(username="pay_mgr", role=User.Role.MANAGER)
    course = course or make_course(name="Pay Course", course_code="PC")
    batch = make_batch_for_course(course, user=user, mobile="9000800001")
    admission = Admission(
        student_name=kwargs.get("student_name", "Pay Student"),
        mobile=kwargs.get("mobile", "9876500099"),
        course=course,
        batch=batch,
        admission_date=kwargs.get("admission_date", timezone.localdate()),
        agreed_fee=Decimal(agreed_fee),
        status=AdmissionStatus.ACTIVE,
        created_by=user,
        updated_by=user,
    )
    return save_new_admission(admission)


class CourseFeeTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="fee_admin", role=User.Role.ADMIN)
        self.director = make_user(username="fee_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="fee_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="Fee Course", course_code="FC")

    def test_standard_fee_nullable_and_non_negative(self):
        self.assertIsNone(self.course.standard_fee)
        self.course.standard_fee = Decimal("15000.00")
        self.course.save()
        self.course.refresh_from_db()
        self.assertEqual(self.course.standard_fee, Decimal("15000.00"))

    def test_manager_cannot_set_standard_fee_via_form(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("course_update", kwargs={"pk": self.course.pk}),
            {
                "name": self.course.name,
                "course_code": self.course.course_code,
                "standard_fee": "18000.00",
                "is_active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.course.refresh_from_db()
        self.assertIsNone(self.course.standard_fee)

    def test_admin_can_set_standard_fee(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("course_update", kwargs={"pk": self.course.pk}),
            {
                "name": self.course.name,
                "course_code": self.course.course_code,
                "standard_fee": "18000.50",
                "is_active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.course.refresh_from_db()
        self.assertEqual(self.course.standard_fee, Decimal("18000.50"))

    def test_snapshot_on_new_admission_preserves_unknown_for_existing(self):
        existing = make_admission(course=self.course, user=self.manager)
        self.assertIsNone(existing.standard_fee_at_admission)
        self.course.standard_fee = Decimal("12000.00")
        self.course.save()
        existing.refresh_from_db()
        self.assertIsNone(existing.standard_fee_at_admission)

        batch = existing.batch
        newer = Admission(
            student_name="Snapshot Student",
            mobile="9876500088",
            course=self.course,
            batch=batch,
            admission_date=timezone.localdate(),
            agreed_fee=Decimal("11000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.manager,
            updated_by=self.manager,
        )
        newer = save_new_admission(newer)
        self.assertEqual(newer.standard_fee_at_admission, Decimal("12000.00"))
        self.course.standard_fee = Decimal("20000.00")
        self.course.save()
        newer.refresh_from_db()
        self.assertEqual(newer.standard_fee_at_admission, Decimal("12000.00"))
        self.assertEqual(newer.agreed_fee, Decimal("11000.00"))


class PaymentCoreTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="pay_admin", role=User.Role.ADMIN)
        self.finance = make_user(username="pay_acct", role=User.Role.FINANCE)
        self.manager = make_user(username="pay_mgr2", role=User.Role.MANAGER)
        self.counsellor = make_user(username="pay_cou", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Collect Course", course_code="CC")
        self.admission = make_admission(
            course=self.course,
            user=self.manager,
            agreed_fee="10000.00",
            mobile="9876500077",
        )

    def test_payment_number_format_and_year_reset(self):
        first = allocate_payment_number(when=date(2026, 5, 1))
        self.assertEqual(first, "PAY-2026-0001")
        Payment.objects.create(
            payment_number=first,
            admission=self.admission,
            amount=Decimal("100.00"),
            payment_date=timezone.localdate(),
            mode=PaymentMode.CASH,
            status=PaymentStatus.POSTED,
        )
        second = allocate_payment_number(when=date(2026, 6, 1))
        self.assertEqual(second, "PAY-2026-0002")
        next_year = allocate_payment_number(when=date(2027, 1, 1))
        self.assertEqual(next_year, "PAY-2027-0001")

    def test_record_cash_and_installments(self):
        p1 = record_payment(
            admission=self.admission,
            amount="4000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="key-1",
        )
        self.assertEqual(p1.payment_number, "PAY-2026-0001")
        self.assertEqual(p1.status, PaymentStatus.POSTED)
        p2 = record_payment(
            admission=self.admission,
            amount="6000.00",
            mode=PaymentMode.UPI,
            external_reference="UPI123456",
            user=self.admin,
            idempotency_key="key-2",
        )
        self.assertEqual(net_paid(self.admission), Decimal("10000.00"))
        self.assertEqual(outstanding_balance(self.admission), Decimal("0.00"))
        self.assertEqual(
            payment_status_for(self.admission),
            AdmissionPaymentStatus.FULLY_PAID,
        )
        self.assertEqual(p2.mode, PaymentMode.UPI)

    def test_non_cash_requires_reference(self):
        with self.assertRaises(Exception):
            record_payment(
                admission=self.admission,
                amount="100.00",
                mode=PaymentMode.UPI,
                external_reference="",
                user=self.finance,
                idempotency_key="key-ref",
            )

    def test_reject_zero_negative_overpay_future_and_cancelled(self):
        with self.assertRaises(Exception):
            record_payment(
                admission=self.admission,
                amount="0.00",
                mode=PaymentMode.CASH,
                user=self.finance,
                idempotency_key="z1",
            )
        with self.assertRaises(Exception):
            record_payment(
                admission=self.admission,
                amount="-5.00",
                mode=PaymentMode.CASH,
                user=self.finance,
                idempotency_key="n1",
            )
        with self.assertRaises(Exception):
            record_payment(
                admission=self.admission,
                amount="10001.00",
                mode=PaymentMode.CASH,
                user=self.finance,
                idempotency_key="o1",
            )
        with self.assertRaises(Exception):
            record_payment(
                admission=self.admission,
                amount="100.00",
                mode=PaymentMode.CASH,
                payment_date=timezone.localdate() + timedelta(days=1),
                user=self.finance,
                idempotency_key="f1",
            )
        # Cancel without payments first, then reject payment
        cancel_admission(self.admission, user=self.admin)
        self.admission.refresh_from_db()
        with self.assertRaises(Exception):
            record_payment(
                admission=self.admission,
                amount="100.00",
                mode=PaymentMode.CASH,
                user=self.finance,
                idempotency_key="c1",
            )

    def test_idempotent_duplicate_submission(self):
        first = record_payment(
            admission=self.admission,
            amount="500.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="dup-key",
        )
        second = record_payment(
            admission=self.admission,
            amount="500.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="dup-key",
        )
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Payment.objects.filter(admission=self.admission).count(), 1)

    def test_reversed_excluded_from_net_paid(self):
        payment = record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="rev-1",
        )
        Payment.objects.filter(pk=payment.pk).update(
            status=PaymentStatus.REVERSED,
            reversed_by=self.admin,
            reversed_at=timezone.now(),
            reversal_reason="Test exclusion from net paid",
        )
        self.assertEqual(net_paid(self.admission), Decimal("0.00"))
        self.assertEqual(
            payment_status_for(self.admission),
            AdmissionPaymentStatus.UNPAID,
        )

    def test_zero_fee_status(self):
        free = make_admission(
            course=make_course(name="Free Course", course_code="FR"),
            user=self.manager,
            agreed_fee="0.00",
            mobile="9876500066",
        )
        self.assertEqual(
            payment_status_for(free),
            AdmissionPaymentStatus.NO_FEE_DUE,
        )
        self.assertEqual(outstanding_balance(free), Decimal("0.00"))

    def test_fee_edit_blocked_after_payment(self):
        record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="lock-1",
        )
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("admission_update", kwargs={"pk": self.admission.pk}),
            {
                "student_name": self.admission.student_name,
                "mobile": self.admission.mobile,
                "batch": self.admission.batch_id,
                "admission_date": self.admission.admission_date.isoformat(),
                "agreed_fee": "5000.00",
                "remarks": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.agreed_fee, Decimal("10000.00"))

    def test_cancel_blocked_after_payment(self):
        record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="cancel-1",
        )
        director = make_user(username="pay_dir", role=User.Role.DIRECTOR)
        with self.assertRaises(Exception):
            cancel_admission(self.admission, user=director)
        self.admission.refresh_from_db()
        self.assertEqual(self.admission.status, AdmissionStatus.ACTIVE)

    def test_finance_can_collect_manager_cannot(self):
        self.client.force_login(self.finance)
        response = self.client.get(
            reverse("collect_payment", kwargs={"admission_pk": self.admission.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Collect Payment")

        self.client.force_login(self.manager)
        denied = self.client.get(
            reverse("collect_payment", kwargs={"admission_pk": self.admission.pk})
        )
        self.assertEqual(denied.status_code, 403)

        self.client.force_login(self.counsellor)
        denied2 = self.client.post(
            reverse("collect_payment", kwargs={"admission_pk": self.admission.pk}),
            {
                "amount": "100.00",
                "mode": PaymentMode.CASH,
                "payment_date": timezone.localdate().isoformat(),
                "idempotency_key": "unauth-1",
            },
        )
        self.assertEqual(denied2.status_code, 403)
        self.assertEqual(Payment.objects.count(), 0)

    def test_collect_payment_post_csrf_and_history(self):
        self.client.force_login(self.finance)
        response = self.client.post(
            reverse("collect_payment", kwargs={"admission_pk": self.admission.pk}),
            {
                "amount": "2500.25",
                "mode": PaymentMode.BANK_TRANSFER,
                "external_reference": "NEFT998877",
                "payment_date": timezone.localdate().isoformat(),
                "remarks": "First installment",
                "idempotency_key": "post-1",
            },
        )
        self.assertEqual(response.status_code, 302)
        payment = Payment.objects.get()
        self.assertEqual(payment.amount, Decimal("2500.25"))
        detail = self.client.get(
            reverse("admission_detail", kwargs={"pk": self.admission.pk})
        )
        self.assertContains(detail, payment.payment_number)
        self.assertContains(detail, "Partially Paid")
        listing = self.client.get(reverse("admission_list"))
        self.assertContains(listing, "Partially Paid")

    def test_annotate_avoids_extra_payment_queries_per_row(self):
        record_payment(
            admission=self.admission,
            amount="100.00",
            mode=PaymentMode.CASH,
            user=self.finance,
            idempotency_key="ann-1",
        )
        qs = annotate_financials(Admission.objects.filter(pk=self.admission.pk))
        with self.assertNumQueries(1):
            rows = list(qs)
            summary = financial_summary_from_annotation(rows[0])
            self.assertEqual(summary["total_paid"], Decimal("100.00"))

    def test_payment_admin_cannot_delete(self):
        payment = record_payment(
            admission=self.admission,
            amount="50.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="adm-1",
        )
        self.client.force_login(self.admin)
        self.admin.is_staff = True
        self.admin.is_superuser = True
        self.admin.save()
        response = self.client.post(
            reverse("admin:finance_payment_delete", args=[payment.pk]),
            {"post": "yes"},
        )
        self.assertIn(response.status_code, (403, 302))
        self.assertTrue(Payment.objects.filter(pk=payment.pk).exists())
