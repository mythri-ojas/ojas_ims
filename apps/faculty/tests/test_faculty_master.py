from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from common.choices import FacultyType


def make_faculty(*, user=None, name="Trainer One", mobile="9000111001", **kwargs):
    user = user or make_user(username=f"creator_{mobile[-4:]}", role=User.Role.MANAGER)
    courses = kwargs.pop("courses", None)
    faculty = Faculty.objects.create(
        name=name,
        mobile=mobile,
        created_by=user,
        updated_by=user,
        **kwargs,
    )
    if courses:
        faculty.courses.set(courses)
    return faculty


class FacultyMasterAccessTests(TestCase):
    def setUp(self):
        self.faculty = make_faculty()
        self.manager = make_user(username="fac_manager", role=User.Role.MANAGER)
        self.finance = make_user(username="fac_finance", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fac_counsellor", role=User.Role.COUNSELLOR)

    def test_list_requires_login(self):
        response = self.client.get(reverse("faculty_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_finance_can_view_but_not_manage(self):
        self.client.force_login(self.finance)
        response = self.client.get(reverse("faculty_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Faculty Master")
        self.assertContains(response, self.faculty.name)
        self.assertNotContains(response, "Add Faculty")
        self.assertNotContains(response, "Deactivate")

    def test_counsellor_cannot_create(self):
        self.client.force_login(self.counsellor)
        response = self.client.post(
            reverse("faculty_create"),
            {
                "name": "Blocked Trainer",
                "mobile": "9000111222",
                "is_active": "on",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Faculty.objects.filter(name="Blocked Trainer").exists())

    def test_finance_cannot_toggle(self):
        self.client.force_login(self.finance)
        response = self.client.post(
            reverse("faculty_toggle_active", kwargs={"pk": self.faculty.pk}),
        )
        self.assertEqual(response.status_code, 403)


class FacultyMasterCrudTests(TestCase):
    def setUp(self):
        self.user = make_user(username="fac_crud_manager", role=User.Role.MANAGER)
        self.client.force_login(self.user)
        Faculty.objects.all().delete()
        self.python = make_course(name="Python Fac")
        self.java = make_course(name="Java Fac")
        self.inactive_course = Course.objects.create(
            name="Legacy Fac Course",
            course_code="LF",
            is_active=False,
        )
        self.active = make_faculty(
            user=self.user,
            name="Active Trainer",
            mobile="9000222001",
            faculty_type=FacultyType.FULL_TIME,
            courses=[self.python],
        )
        self.inactive = make_faculty(
            user=self.user,
            name="Inactive Trainer",
            mobile="9000222002",
            is_active=False,
            faculty_type=FacultyType.VISITING,
            courses=[self.java],
        )

    def test_summary_cards_search_and_filters(self):
        response = self.client.get(reverse("faculty_list"))
        self.assertEqual(response.context["stats"]["total"], 2)
        self.assertEqual(response.context["stats"]["active_count"], 1)
        self.assertEqual(response.context["stats"]["inactive_count"], 1)

        by_name = self.client.get(reverse("faculty_list"), {"q": "Inactive"})
        self.assertContains(by_name, "Inactive Trainer")
        self.assertNotContains(by_name, "Active Trainer")

        by_mobile = self.client.get(reverse("faculty_list"), {"q": "9000222001"})
        self.assertContains(by_mobile, "Active Trainer")

        active_only = self.client.get(reverse("faculty_list"), {"status": "active"})
        self.assertContains(active_only, "Active Trainer")
        self.assertNotContains(active_only, "Inactive Trainer")

        by_course = self.client.get(
            reverse("faculty_list"),
            {"course": self.java.pk},
        )
        self.assertContains(by_course, "Inactive Trainer")
        self.assertNotContains(by_course, "Active Trainer")
        self.assertEqual(by_course.context["result_count"], 1)

        by_type = self.client.get(
            reverse("faculty_list"),
            {"faculty_type": FacultyType.FULL_TIME},
        )
        self.assertContains(by_type, "Active Trainer")
        self.assertNotContains(by_type, "Inactive Trainer")

    def test_create_faculty_with_multiple_courses_and_validation(self):
        created = self.client.post(
            reverse("faculty_create"),
            {
                "name": "  Multi Course Trainer  ",
                "mobile": "9000333001",
                "alternate_mobile": "9000333002",
                "email": "trainer@example.com",
                "qualification": "M.Tech",
                "experience_years": "5",
                "faculty_type": FacultyType.PART_TIME,
                "joining_date": "2024-01-15",
                "address": "Anantapuramu",
                "remarks": "Synthetic test faculty",
                "is_active": "on",
                "courses": [self.python.pk, self.java.pk],
            },
        )
        self.assertEqual(created.status_code, 302)
        faculty = Faculty.objects.get(name="Multi Course Trainer")
        self.assertEqual(faculty.created_by_id, self.user.pk)
        self.assertEqual(faculty.updated_by_id, self.user.pk)
        self.assertEqual(set(faculty.courses.values_list("pk", flat=True)), {
            self.python.pk,
            self.java.pk,
        })

        invalid = self.client.post(
            reverse("faculty_create"),
            {
                "name": "X",
                "mobile": "123",
                "email": "not-an-email",
                "experience_years": "99",
            },
        )
        self.assertEqual(invalid.status_code, 400)
        form = invalid.context["form"]
        self.assertIn("name", form.errors)
        self.assertIn("mobile", form.errors)
        self.assertIn("email", form.errors)
        self.assertIn("experience_years", form.errors)

    def test_create_allows_zero_courses(self):
        response = self.client.post(
            reverse("faculty_create"),
            {
                "name": "No Course Trainer",
                "mobile": "9000333010",
                "is_active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        faculty = Faculty.objects.get(name="No Course Trainer")
        self.assertEqual(faculty.courses.count(), 0)

    def test_edit_preserves_inactive_course_relationship(self):
        faculty = make_faculty(
            user=self.user,
            name="Legacy Linked",
            mobile="9000444001",
            courses=[self.python, self.inactive_course],
        )
        response = self.client.post(
            reverse("faculty_update", kwargs={"pk": faculty.pk}),
            {
                "name": "Legacy Linked Updated",
                "mobile": "9000444001",
                "is_active": "on",
                "courses": [self.python.pk, self.inactive_course.pk],
            },
        )
        self.assertEqual(response.status_code, 302)
        faculty.refresh_from_db()
        self.assertEqual(faculty.name, "Legacy Linked Updated")
        self.assertEqual(
            set(faculty.courses.values_list("pk", flat=True)),
            {self.python.pk, self.inactive_course.pk},
        )

        edit_get = self.client.get(reverse("faculty_update", kwargs={"pk": faculty.pk}))
        self.assertEqual(edit_get.status_code, 200)
        labels = [
            edit_get.context["form"].fields["courses"].label_from_instance(c)
            for c in edit_get.context["form"].fields["courses"].queryset
        ]
        self.assertTrue(any("inactive" in label for label in labels))

    def test_edit_does_not_offer_unlinked_inactive_courses(self):
        faculty = make_faculty(
            user=self.user,
            name="Active Only Link",
            mobile="9000444002",
            courses=[self.python],
        )
        form = self.client.get(
            reverse("faculty_update", kwargs={"pk": faculty.pk})
        ).context["form"]
        qs_ids = set(form.fields["courses"].queryset.values_list("pk", flat=True))
        self.assertIn(self.python.pk, qs_ids)
        self.assertIn(self.java.pk, qs_ids)
        self.assertNotIn(self.inactive_course.pk, qs_ids)

    def test_deactivate_and_reactivate(self):
        response = self.client.post(
            reverse("faculty_toggle_active", kwargs={"pk": self.active.pk}),
            {"next": reverse("faculty_list")},
        )
        self.assertEqual(response.status_code, 302)
        self.active.refresh_from_db()
        self.assertFalse(self.active.is_active)
        self.assertEqual(self.active.updated_by_id, self.user.pk)

        again = self.client.post(
            reverse("faculty_toggle_active", kwargs={"pk": self.active.pk}),
            {"next": reverse("faculty_list")},
        )
        self.assertEqual(again.status_code, 302)
        self.active.refresh_from_db()
        self.assertTrue(self.active.is_active)

    def test_pagination_and_query_budget(self):
        for index in range(12):
            make_faculty(
                user=self.user,
                name=f"Bulk Trainer {index:02d}",
                mobile=f"9000555{index:03d}",
                courses=[self.python, self.java],
            )
        page = self.client.get(
            reverse("faculty_list"),
            {"page_size": 10, "page": 99},
        )
        self.assertEqual(
            page.context["page_obj"].number,
            page.context["page_obj"].paginator.num_pages,
        )
        # Course filter must not duplicate faculty rows across M2M joins.
        filtered = self.client.get(
            reverse("faculty_list"),
            {"course": self.python.pk, "page_size": 50},
        )
        names = [row.name for row in filtered.context["faculties"]]
        self.assertEqual(len(names), len(set(names)))

        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse("faculty_list"))
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 12)
