from datetime import date, time, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import allocate_admission_number
from apps.batches.models import Batch
from apps.batches.services import save_new_batch
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from apps.faculty.models import Faculty
from common.choices import AdmissionStatus, BatchStatus, EnquiryStatus


def make_batch_for_course(course, *, user=None, name="Admission Faculty", mobile="9000700001"):
    user = user or make_user(username=f"af_{mobile[-4:]}", role=User.Role.MANAGER)
    faculty = Faculty.objects.create(
        name=name,
        mobile=mobile,
        is_active=True,
        created_by=user,
        updated_by=user,
    )
    faculty.courses.add(course)
    batch = Batch(
        course=course,
        faculty=faculty,
        start_date=timezone.localdate(),
        end_date=timezone.localdate() + timedelta(days=30),
        start_time=time(10, 0),
        end_time=time(12, 0),
        status=BatchStatus.ONGOING,
        max_capacity=2,
        created_by=user,
        updated_by=user,
    )
    return save_new_batch(batch)


class AdmissionNumberTests(TestCase):
    def test_number_format_uses_year_and_sequence(self):
        number = allocate_admission_number(admission_date=date(2026, 12, 1))
        self.assertEqual(number, "ADM-2026-0001")


class AdmissionAccessTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Admission Access Course", course_code="AA")
        self.manager = make_user(username="adm_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="adm_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="adm_cou", role=User.Role.COUNSELLOR)
        self.batch = make_batch_for_course(
            self.course,
            user=self.manager,
            mobile="9000700101",
        )

    def test_list_requires_login(self):
        response = self.client.get(reverse("admission_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_finance_can_view_not_create(self):
        self.client.force_login(self.finance)
        response = self.client.get(reverse("admission_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admission Management")
        self.assertNotContains(response, "New Admission")
        create = self.client.post(
            reverse("admission_create"),
            {
                "student_name": "Blocked",
                "mobile": "9876500001",
                "batch": self.batch.pk,
                "admission_date": "2026-12-01",
                "agreed_fee": "10000.00",
            },
        )
        self.assertEqual(create.status_code, 403)

    def test_counsellor_cannot_create(self):
        self.client.force_login(self.counsellor)
        response = self.client.post(
            reverse("admission_create"),
            {
                "student_name": "Blocked",
                "mobile": "9876500002",
                "batch": self.batch.pk,
                "admission_date": "2026-12-01",
                "agreed_fee": "10000.00",
            },
        )
        self.assertEqual(response.status_code, 403)


class AdmissionCrudTests(TestCase):
    def setUp(self):
        self.user = make_user(username="adm_crud", role=User.Role.MANAGER)
        self.client.force_login(self.user)
        Admission.objects.all().delete()
        Batch.objects.all().delete()
        Faculty.objects.all().delete()
        self.course = make_course(name="Python", course_code="PY")
        self.batch = make_batch_for_course(
            self.course,
            user=self.user,
            name="Ramesh",
            mobile="9000700201",
        )

    def _payload(self, **overrides):
        data = {
            "student_name": "Rahul Kumar",
            "mobile": "9876512345",
            "email": "",
            "qualification": "",
            "batch": self.batch.pk,
            "admission_date": "2026-12-01",
            "agreed_fee": "15000.00",
            "remarks": "",
            "enquiry": "",
        }
        data.update(overrides)
        return data

    def test_direct_create_generates_number_and_dashboard_kpi(self):
        response = self.client.post(reverse("admission_create"), self._payload())
        self.assertEqual(response.status_code, 302)
        admission = Admission.objects.get()
        self.assertEqual(admission.admission_number, "ADM-2026-0001")
        self.assertEqual(admission.course_id, self.course.pk)
        self.assertEqual(admission.status, AdmissionStatus.ACTIVE)
        self.assertEqual(admission.agreed_fee, Decimal("15000.00"))
        self.assertEqual(admission.created_by_id, self.user.pk)

        context = build_dashboard_context()
        by_key = {kpi["key"]: kpi for kpi in context["kpis"]}
        self.assertTrue(by_key["total_admissions"]["available"])
        self.assertEqual(by_key["total_admissions"]["value"], 1)
        self.assertTrue(context["latest_admissions_available"])
        self.assertEqual(len(context["latest_admissions"]), 1)

    def test_capacity_hard_block(self):
        self.client.post(reverse("admission_create"), self._payload(mobile="9876512301"))
        self.client.post(
            reverse("admission_create"),
            self._payload(student_name="Second", mobile="9876512302"),
        )
        blocked = self.client.post(
            reverse("admission_create"),
            self._payload(student_name="Third", mobile="9876512303"),
        )
        self.assertEqual(blocked.status_code, 400)
        self.assertIn("batch", blocked.context["form"].errors)
        self.assertEqual(Admission.objects.count(), 2)

    def test_edit_preserves_number(self):
        self.client.post(reverse("admission_create"), self._payload())
        admission = Admission.objects.get()
        original = admission.admission_number
        response = self.client.post(
            reverse("admission_update", kwargs={"pk": admission.pk}),
            self._payload(student_name="Rahul Updated", remarks="note"),
        )
        self.assertEqual(response.status_code, 302)
        admission.refresh_from_db()
        self.assertEqual(admission.admission_number, original)
        self.assertEqual(admission.student_name, "Rahul Updated")

    def test_convert_enquiry_and_cancel_permission(self):
        enquiry = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Convert Me",
            mobile="9876512401",
            status=EnquiryStatus.INTERESTED,
        )
        response = self.client.post(
            reverse("admission_create"),
            self._payload(
                student_name="Convert Me",
                mobile="9876512401",
                enquiry=enquiry.pk,
            ),
        )
        self.assertEqual(response.status_code, 302)
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.CONVERTED)
        admission = Admission.objects.get()
        self.assertEqual(admission.enquiry_id, enquiry.pk)

        coordinator = make_user(username="adm_coord", role=User.Role.COORDINATOR)
        self.client.force_login(coordinator)
        denied = self.client.post(reverse("admission_cancel", kwargs={"pk": admission.pk}))
        self.assertEqual(denied.status_code, 403)

        director = make_user(username="adm_dir", role=User.Role.DIRECTOR)
        self.client.force_login(director)
        allowed = self.client.post(reverse("admission_cancel", kwargs={"pk": admission.pk}))
        self.assertEqual(allowed.status_code, 302)
        admission.refresh_from_db()
        self.assertEqual(admission.status, AdmissionStatus.CANCELLED)

        context = build_dashboard_context()
        by_key = {kpi["key"]: kpi for kpi in context["kpis"]}
        self.assertEqual(by_key["total_admissions"]["value"], 0)

    def test_rejects_completed_batch(self):
        self.batch.status = BatchStatus.COMPLETED
        self.batch.save(update_fields=["status"])
        response = self.client.post(reverse("admission_create"), self._payload())
        self.assertEqual(response.status_code, 400)
        self.assertIn("batch", response.context["form"].errors)

    def test_edit_keeps_historical_batch_without_extra_seat(self):
        self.client.post(reverse("admission_create"), self._payload())
        admission = Admission.objects.get()
        self.batch.status = BatchStatus.COMPLETED
        self.batch.save(update_fields=["status"])
        response = self.client.post(
            reverse("admission_update", kwargs={"pk": admission.pk}),
            self._payload(student_name="Still Enrolled", remarks="history ok"),
        )
        self.assertEqual(response.status_code, 302)
        admission.refresh_from_db()
        self.assertEqual(admission.student_name, "Still Enrolled")
        self.assertEqual(admission.batch_id, self.batch.pk)
        self.assertEqual(admission.status, AdmissionStatus.ACTIVE)
