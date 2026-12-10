from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from common.choices import EnquiryStatus


class CourseMasterAccessTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Access Course")
        self.counsellor = make_user(username="course_counsellor", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="course_finance", role=User.Role.FINANCE)

    def test_list_requires_login(self):
        response = self.client.get(reverse("course_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_finance_can_view_but_not_manage(self):
        self.client.force_login(self.finance)
        response = self.client.get(reverse("course_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Course Master")
        self.assertContains(response, "Access Course")
        self.assertNotContains(response, 'id="openNewCourseBtn"')
        self.assertNotContains(response, "Deactivate")

    def test_finance_cannot_create_or_toggle(self):
        self.client.force_login(self.finance)
        create = self.client.post(
            reverse("course_create"),
            {"name": "Blocked Course", "course_code": "BC", "is_active": "on"},
        )
        self.assertEqual(create.status_code, 403)
        toggle = self.client.post(
            reverse("course_toggle_active", kwargs={"pk": self.course.pk}),
        )
        self.assertEqual(toggle.status_code, 403)


class CourseMasterCrudTests(TestCase):
    def setUp(self):
        self.user = make_user(username="course_manager", role=User.Role.MANAGER)
        self.client.force_login(self.user)
        Course.objects.all().delete()
        self.active = Course.objects.create(
            name="Python Master",
            course_code="PM",
            is_active=True,
        )
        self.inactive = Course.objects.create(
            name="Legacy Master",
            course_code="LM",
            is_active=False,
        )

    def test_summary_cards_and_filters(self):
        response = self.client.get(reverse("course_list"))
        self.assertEqual(response.context["stats"]["total"], 2)
        self.assertEqual(response.context["stats"]["active_count"], 1)
        self.assertEqual(response.context["stats"]["inactive_count"], 1)

        active_only = self.client.get(reverse("course_list"), {"status": "active"})
        self.assertContains(active_only, "Python Master")
        self.assertNotContains(active_only, "Legacy Master")

        by_name = self.client.get(reverse("course_list"), {"q": "Legacy"})
        self.assertContains(by_name, "Legacy Master")
        self.assertNotContains(by_name, "Python Master")

    def test_create_course_and_duplicate_name_rejected(self):
        created = self.client.post(
            reverse("course_create"),
            {"name": "  Fullstack Master  ", "course_code": "fm", "is_active": "on"},
        )
        self.assertEqual(created.status_code, 302)
        course = Course.objects.get(name="Fullstack Master")
        self.assertTrue(course.is_active)
        self.assertEqual(course.course_code, "FM")

        duplicate = self.client.post(
            reverse("course_create"),
            {"name": "fullstack master", "course_code": "FX", "is_active": "on"},
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertTrue(duplicate.context["show_create_modal"])
        self.assertEqual(
            Course.objects.filter(name__iexact="fullstack master").count(),
            1,
        )

    def test_edit_course_preserves_enquiry_relationship(self):
        enquiry = make_enquiry(
            user=self.user,
            course=self.active,
            candidate_name="Course Link",
            mobile="9000200001",
            status=EnquiryStatus.NEW,
        )
        response = self.client.post(
            reverse("course_update", kwargs={"pk": self.active.pk}),
            {"name": "Python Master Updated", "course_code": "PM", "is_active": "on"},
        )
        self.assertEqual(response.status_code, 302)
        enquiry.refresh_from_db()
        self.active.refresh_from_db()
        self.assertEqual(enquiry.course_id, self.active.pk)
        self.assertEqual(enquiry.course.name, "Python Master Updated")

    def test_deactivate_hides_from_new_enquiry_form_but_keeps_history(self):
        enquiry = make_enquiry(
            user=self.user,
            course=self.active,
            candidate_name="Historical Student",
            mobile="9000200002",
        )
        response = self.client.post(
            reverse("course_toggle_active", kwargs={"pk": self.active.pk}),
            {"next": reverse("course_list")},
        )
        self.assertEqual(response.status_code, 302)
        self.active.refresh_from_db()
        self.assertFalse(self.active.is_active)
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.course_id, self.active.pk)

        list_page = self.client.get(reverse("enquiry_list"))
        self.assertEqual(list_page.status_code, 200)
        create_form = list_page.context["form"]
        active_ids = set(create_form.fields["course"].queryset.values_list("pk", flat=True))
        self.assertNotIn(self.active.pk, active_ids)
        # Historical filter still includes inactive courses.
        self.assertContains(list_page, "Legacy Master (inactive)")

    def test_invalid_page_and_query_budget(self):
        for index in range(12):
            letter = chr(ord("A") + index)
            make_course(
                name=f"Bulk Course {index:02d}",
                course_code=f"{letter}{letter}",
            )
        page = self.client.get(
            reverse("course_list"),
            {"page_size": 10, "page": 99},
        )
        self.assertEqual(page.context["page_obj"].number, page.context["page_obj"].paginator.num_pages)

        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse("course_list"))
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 10)
