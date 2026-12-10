from datetime import date, time, timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.batches.models import Batch
from apps.batches.services import build_base_batch_number, format_time_token
from apps.core.dashboard import build_dashboard_context
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from common.choices import BatchStatus


def make_faculty_for_course(course, *, user=None, name="Ramesh Trainer", mobile="9000800001"):
    user = user or make_user(username=f"fac_{mobile[-4:]}", role=User.Role.MANAGER)
    faculty = Faculty.objects.create(
        name=name,
        mobile=mobile,
        is_active=True,
        created_by=user,
        updated_by=user,
    )
    faculty.courses.add(course)
    return faculty


class BatchNumberHelperTests(TestCase):
    def test_time_token_formatting(self):
        self.assertEqual(format_time_token(time(10, 0)), "10AM")
        self.assertEqual(format_time_token(time(10, 30)), "1030AM")
        self.assertEqual(format_time_token(time(13, 0)), "01PM")
        self.assertEqual(format_time_token(time(18, 15)), "0615PM")
        self.assertEqual(format_time_token(time(12, 0)), "12PM")
        self.assertEqual(format_time_token(time(0, 0)), "12AM")

    def test_base_number_matches_approved_example(self):
        Course.objects.all().delete()
        course = make_course(name="Python", course_code="PY")
        user = make_user(username="num_mgr", role=User.Role.MANAGER)
        faculty = make_faculty_for_course(course, user=user, name="Ramesh", mobile="9000800101")
        self.assertEqual(course.course_code, "PY")
        number = build_base_batch_number(
            faculty=faculty,
            course=course,
            start_date=date(2026, 12, 7),
            start_time=time(10, 0),
        )
        self.assertEqual(number, "RPY07122610AM")


class BatchAccessTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Access Batch Course", course_code="AB")
        self.manager = make_user(username="batch_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="batch_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="batch_cou", role=User.Role.COUNSELLOR)
        self.faculty = make_faculty_for_course(
            self.course,
            user=self.manager,
            name="Access Faculty",
            mobile="9000800201",
        )

    def test_list_requires_login(self):
        response = self.client.get(reverse("batch_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_finance_can_view_not_create(self):
        self.client.force_login(self.finance)
        response = self.client.get(reverse("batch_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Batch Management")
        self.assertNotContains(response, "Start New Batch")
        create = self.client.post(
            reverse("batch_create"),
            {
                "course": self.course.pk,
                "faculty": self.faculty.pk,
                "start_date": "2026-12-07",
                "end_date": "2027-01-07",
                "start_time": "10:00",
                "end_time": "12:00",
                "status": BatchStatus.SCHEDULED,
            },
        )
        self.assertEqual(create.status_code, 403)

    def test_counsellor_cannot_create(self):
        self.client.force_login(self.counsellor)
        response = self.client.post(
            reverse("batch_create"),
            {
                "course": self.course.pk,
                "faculty": self.faculty.pk,
                "start_date": "2026-12-07",
                "end_date": "2027-01-07",
                "start_time": "10:00",
                "end_time": "12:00",
                "status": BatchStatus.SCHEDULED,
            },
        )
        self.assertEqual(response.status_code, 403)


class BatchCrudTests(TestCase):
    def setUp(self):
        self.user = make_user(username="batch_crud", role=User.Role.MANAGER)
        self.client.force_login(self.user)
        Batch.objects.all().delete()
        Faculty.objects.all().delete()
        Course.objects.all().delete()
        self.course = make_course(name="Python", course_code="PY")
        self.other = make_course(name="Java", course_code="JA")
        self.faculty = make_faculty_for_course(
            self.course,
            user=self.user,
            name="Ramesh",
            mobile="9000800301",
        )
        self.unmapped = make_faculty_for_course(
            self.other,
            user=self.user,
            name="Unmapped",
            mobile="9000800302",
        )

    def _payload(self, **overrides):
        data = {
            "course": self.course.pk,
            "faculty": self.faculty.pk,
            "start_date": "2026-12-07",
            "end_date": "2027-01-07",
            "start_time": "10:00",
            "end_time": "12:00",
            "max_capacity": "20",
            "status": BatchStatus.SCHEDULED,
            "remarks": "",
        }
        data.update(overrides)
        return data

    def test_create_batch_generates_number_and_collision_suffix(self):
        first = self.client.post(reverse("batch_create"), self._payload())
        self.assertEqual(first.status_code, 302)
        batch = Batch.objects.get()
        self.assertEqual(batch.batch_number, "RPY07122610AM")
        self.assertEqual(batch.created_by_id, self.user.pk)
        self.assertEqual(batch.status, BatchStatus.SCHEDULED)

        second = self.client.post(reverse("batch_create"), self._payload())
        self.assertEqual(second.status_code, 302)
        numbers = set(Batch.objects.values_list("batch_number", flat=True))
        self.assertEqual(numbers, {"RPY07122610AM", "RPY07122610AM-02"})

    def test_rejects_ineligible_faculty_and_bad_dates(self):
        bad_faculty = self.client.post(
            reverse("batch_create"),
            self._payload(faculty=self.unmapped.pk),
        )
        self.assertEqual(bad_faculty.status_code, 400)
        self.assertIn("faculty", bad_faculty.context["form"].errors)

        bad_dates = self.client.post(
            reverse("batch_create"),
            self._payload(end_date="2026-12-01"),
        )
        self.assertEqual(bad_dates.status_code, 400)
        self.assertIn("end_date", bad_dates.context["form"].errors)

        bad_times = self.client.post(
            reverse("batch_create"),
            self._payload(end_time="09:00"),
        )
        self.assertEqual(bad_times.status_code, 400)
        self.assertIn("end_time", bad_times.context["form"].errors)

    def test_edit_preserves_batch_number(self):
        self.client.post(reverse("batch_create"), self._payload())
        batch = Batch.objects.get()
        original = batch.batch_number
        response = self.client.post(
            reverse("batch_update", kwargs={"pk": batch.pk}),
            self._payload(
                start_date="2026-12-08",
                end_date="2027-01-08",
                remarks="rescheduled",
            ),
        )
        self.assertEqual(response.status_code, 302)
        batch.refresh_from_db()
        self.assertEqual(batch.batch_number, original)
        self.assertEqual(batch.start_date, date(2026, 12, 8))
        self.assertEqual(batch.remarks, "rescheduled")

    def test_status_transitions_and_dashboard_kpi(self):
        self.client.post(reverse("batch_create"), self._payload())
        batch = Batch.objects.get()
        start = self.client.post(reverse("batch_mark_ongoing", kwargs={"pk": batch.pk}))
        self.assertEqual(start.status_code, 302)
        batch.refresh_from_db()
        self.assertEqual(batch.status, BatchStatus.ONGOING)

        context = build_dashboard_context()
        by_key = {kpi["key"]: kpi for kpi in context["kpis"]}
        self.assertTrue(by_key["ongoing_batches"]["available"])
        self.assertEqual(by_key["ongoing_batches"]["value"], 1)

        complete = self.client.post(
            reverse("batch_mark_completed", kwargs={"pk": batch.pk})
        )
        self.assertEqual(complete.status_code, 302)
        batch.refresh_from_db()
        self.assertEqual(batch.status, BatchStatus.COMPLETED)

        reopen = self.client.post(reverse("batch_mark_ongoing", kwargs={"pk": batch.pk}))
        self.assertEqual(reopen.status_code, 302)
        batch.refresh_from_db()
        self.assertEqual(batch.status, BatchStatus.COMPLETED)

    def test_cancel_permission_and_filters(self):
        self.client.post(reverse("batch_create"), self._payload())
        batch = Batch.objects.get()
        coordinator = make_user(username="batch_coord", role=User.Role.COORDINATOR)
        self.client.force_login(coordinator)
        denied = self.client.post(reverse("batch_cancel", kwargs={"pk": batch.pk}))
        self.assertEqual(denied.status_code, 403)

        self.client.force_login(self.user)
        allowed = self.client.post(reverse("batch_cancel", kwargs={"pk": batch.pk}))
        self.assertEqual(allowed.status_code, 302)
        batch.refresh_from_db()
        self.assertEqual(batch.status, BatchStatus.CANCELLED)

        listing = self.client.get(reverse("batch_list"), {"status": "cancelled", "q": "RPY"})
        self.assertContains(listing, batch.batch_number)

    def test_eligible_faculty_endpoint_and_query_budget(self):
        response = self.client.get(
            reverse("batch_eligible_faculty"),
            {"course": self.course.pk},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        ids = {row["id"] for row in payload["faculty"]}
        self.assertIn(self.faculty.pk, ids)
        self.assertNotIn(self.unmapped.pk, ids)
        self.assertTrue(all("mobile" not in row for row in payload["faculty"]))

        self.client.post(reverse("batch_create"), self._payload())
        with CaptureQueriesContext(connection) as ctx:
            page = self.client.get(reverse("batch_list"))
        self.assertEqual(page.status_code, 200)
        self.assertLessEqual(len(ctx), 12)
