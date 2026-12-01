from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.dashboard import build_dashboard_context
from apps.courses.models import Course
from apps.enquiries.forms import EnquiryForm
from apps.enquiries.models import Enquiry
from apps.enquiries.tests.factories import make_course, make_user
from common.choices import EnquirySource, EnquiryStatus


class EnquiryCreateFormPresentationTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Spoken English")
        self.counsellor = make_user(
            username="create_ui_counsellor",
            role=User.Role.COUNSELLOR,
        )
        self.finance = make_user(
            username="create_ui_finance",
            role=User.Role.FINANCE,
        )

    def test_list_shows_new_enquiry_entry_point_for_managers(self):
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("enquiry_list"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn('id="openNewEnquiryBtn"', html)
        self.assertIn("New Enquiry", html)
        self.assertIn("bi-plus-lg", html)
        self.assertIn('id="newEnquiryModal"', html)
        self.assertIn("Student Information", html)
        self.assertIn("Course Preferences", html)
        self.assertIn("Enquiry Information", html)
        self.assertIn("Follow-up Information", html)
        self.assertIn("Save Enquiry", html)
        self.assertIn(self.course.name, html)
        self.assertIn("js/enquiry-form.js", html)

    def test_finance_cannot_see_create_modal(self):
        self.client.force_login(self.finance)
        response = self.client.get(reverse("enquiry_list"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="newEnquiryModal"')


class EnquiryCreatePersistenceTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Python")
        self.inactive = Course.objects.create(
            name="Inactive Course",
            course_code="IC",
            is_active=False,
        )
        self.counsellor = make_user(
            username="create_persist_counsellor",
            role=User.Role.COUNSELLOR,
        )

    def _payload(self, **overrides):
        data = {
            "candidate_name": "Kavya Nair",
            "mobile": "9876501234",
            "course": self.course.pk,
            "source": EnquirySource.WHATSAPP,
            "status": EnquiryStatus.NEW,
            "remarks": "Interested in weekday batch",
            "next_follow_up_at": "",
            "next_follow_up_action": "",
            "assigned_to": "",
        }
        data.update(overrides)
        return data

    def test_successful_create_sets_created_by_and_default_assignee(self):
        self.client.force_login(self.counsellor)
        response = self.client.post(reverse("enquiry_create"), self._payload())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("enquiry_list"))

        enquiry = Enquiry.objects.get(mobile="9876501234")
        self.assertEqual(enquiry.candidate_name, "Kavya Nair")
        self.assertEqual(enquiry.created_by_id, self.counsellor.pk)
        self.assertEqual(enquiry.assigned_to_id, self.counsellor.pk)
        self.assertEqual(enquiry.status, EnquiryStatus.NEW)
        self.assertEqual(enquiry.source, EnquirySource.WHATSAPP)
        self.assertEqual(enquiry.course_id, self.course.pk)

        follow = self.client.get(response.url)
        self.assertContains(follow, f"Enquiry {enquiry.enquiry_code} created")
        self.assertContains(follow, "Kavya Nair")

    def test_invalid_submission_reopens_modal_and_preserves_values(self):
        self.client.force_login(self.counsellor)
        response = self.client.post(
            reverse("enquiry_create"),
            self._payload(candidate_name="", mobile="123"),
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.context["show_create_modal"])
        html = response.content.decode()
        self.assertIn('id="newEnquiryModal"', html)
        self.assertIn("is-invalid", html)
        self.assertIn("ojas-field-error", html)
        self.assertFalse(Enquiry.objects.filter(mobile="123").exists())

    def test_inactive_course_is_rejected(self):
        self.client.force_login(self.counsellor)
        response = self.client.post(
            reverse("enquiry_create"),
            self._payload(course=self.inactive.pk),
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Enquiry.objects.filter(candidate_name="Kavya Nair").exists())
        form = response.context["form"]
        self.assertIn("course", form.errors)

    def test_duplicate_mobile_is_allowed_without_unique_constraint(self):
        self.client.force_login(self.counsellor)
        first = self.client.post(reverse("enquiry_create"), self._payload())
        self.assertEqual(first.status_code, 302)
        second = self.client.post(
            reverse("enquiry_create"),
            self._payload(
                candidate_name="Kavya Repeat",
                mobile="9876501234",
                remarks="Second enquiry same mobile",
            ),
        )
        self.assertEqual(second.status_code, 302)
        self.assertEqual(Enquiry.objects.filter(mobile="9876501234").count(), 2)

    def test_dashboard_new_enquiry_count_increments_after_create(self):
        self.client.force_login(self.counsellor)
        before = {
            kpi["key"]: kpi["value"]
            for kpi in build_dashboard_context()["kpis"]
            if kpi["available"]
        }
        self.client.post(reverse("enquiry_create"), self._payload())
        after = {
            kpi["key"]: kpi["value"]
            for kpi in build_dashboard_context()["kpis"]
            if kpi["available"]
        }
        self.assertEqual(after["total_enquiries"], before["total_enquiries"] + 1)
        self.assertEqual(after["new_enquiries"], before["new_enquiries"] + 1)


class EnquiryCreateFormFieldTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Tally")
        self.counsellor = make_user(
            username="create_field_counsellor",
            role=User.Role.COUNSELLOR,
        )

    def test_form_exposes_only_approved_create_fields(self):
        form = EnquiryForm(user=self.counsellor)
        self.assertEqual(
            list(form.fields.keys()),
            [
                "candidate_name",
                "mobile",
                "course",
                "source",
                "status",
                "remarks",
                "next_follow_up_at",
                "next_follow_up_action",
                "assigned_to",
            ],
        )
        self.assertNotIn("email", form.fields)
        self.assertNotIn("qualification", form.fields)
        self.assertNotIn("preferred_timings", form.fields)

    def test_active_courses_only_in_queryset(self):
        Course.objects.create(name="Retired Course", course_code="RC", is_active=False)
        form = EnquiryForm(user=self.counsellor)
        names = list(form.fields["course"].queryset.values_list("name", flat=True))
        self.assertIn("Tally", names)
        self.assertNotIn("Retired Course", names)

    def test_default_status_is_new(self):
        form = EnquiryForm(user=self.counsellor)
        self.assertEqual(form.fields["status"].initial, EnquiryStatus.NEW)
