from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.models import Enquiry, EnquiryFollowUp
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from common.choices import EnquiryStatus, FollowUpAction


class EnquiryViewTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Fullstack")
        self.counsellor = make_user(
            username="view_counsellor",
            role=User.Role.COUNSELLOR,
        )
        self.finance = make_user(
            username="view_finance",
            role=User.Role.FINANCE,
        )
        self.manager = make_user(
            username="view_manager",
            role=User.Role.MANAGER,
        )

    def test_list_requires_login(self):
        response = self.client.get(reverse("enquiry_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_counsellor_can_create_enquiry(self):
        self.client.force_login(self.counsellor)
        response = self.client.post(
            reverse("enquiry_create"),
            {
                "candidate_name": "Sneha Reddy",
                "mobile": "9123456780",
                "course": self.course.pk,
                "source": "PHONE",
                "status": EnquiryStatus.NEW,
                "remarks": "Called after ads",
                "next_follow_up_at": "",
                "next_follow_up_action": "",
                "assigned_to": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Enquiry.objects.filter(candidate_name="Sneha Reddy", mobile="9123456780").exists()
        )

    def test_finance_cannot_create_enquiry(self):
        self.client.force_login(self.finance)
        response = self.client.post(
            reverse("enquiry_create"),
            {
                "candidate_name": "Blocked User",
                "mobile": "9123456781",
                "course": self.course.pk,
                "source": "WALK_IN",
                "status": EnquiryStatus.NEW,
                "remarks": "",
                "next_follow_up_at": "",
                "next_follow_up_action": "",
                "assigned_to": "",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Enquiry.objects.filter(candidate_name="Blocked User").exists())

    def test_finance_can_view_list(self):
        make_enquiry(user=self.counsellor, course=self.course)
        self.client.force_login(self.finance)
        response = self.client.get(reverse("enquiry_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enquiry Records")
        self.assertNotContains(response, 'id="openNewEnquiryBtn"')
        self.assertNotContains(response, 'id="newEnquiryModal"')

    def test_search_filters_enquiries(self):
        make_enquiry(
            user=self.counsellor,
            course=self.course,
            candidate_name="Alpha Person",
            mobile="9000000001",
        )
        make_enquiry(
            user=self.counsellor,
            course=self.course,
            candidate_name="Beta Person",
            mobile="9000000002",
        )
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("enquiry_list"), {"q": "Alpha"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Alpha Person")
        self.assertNotContains(response, "Beta Person")

    def test_follow_up_updates_enquiry_and_history(self):
        enquiry = make_enquiry(user=self.counsellor, course=self.course)
        self.client.force_login(self.counsellor)
        next_at = (timezone.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post(
            reverse("enquiry_followup_create", kwargs={"pk": enquiry.pk}),
            {
                "action": FollowUpAction.CALLED,
                "remarks": "Will visit tomorrow",
                "status_after": EnquiryStatus.INTERESTED,
                "next_follow_up_at": next_at,
                "next_follow_up_action": FollowUpAction.VISIT,
            },
        )
        self.assertEqual(response.status_code, 302)
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.INTERESTED)
        self.assertEqual(enquiry.next_follow_up_action, FollowUpAction.VISIT)
        self.assertEqual(EnquiryFollowUp.objects.filter(enquiry=enquiry).count(), 1)

    def test_manager_can_convert_via_follow_up(self):
        enquiry = make_enquiry(user=self.counsellor, course=self.course)
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("enquiry_followup_create", kwargs={"pk": enquiry.pk}),
            {
                "action": FollowUpAction.VISIT,
                "remarks": "Joined today",
                "status_after": EnquiryStatus.CONVERTED,
                "next_follow_up_at": "",
                "next_follow_up_action": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        enquiry.refresh_from_db()
        self.assertEqual(enquiry.status, EnquiryStatus.CONVERTED)

    def test_dashboard_shows_overdue_follow_ups(self):
        overdue = make_enquiry(
            user=self.counsellor,
            course=self.course,
            candidate_name="Overdue Dashboard",
            mobile="9111111111",
            status=EnquiryStatus.FOLLOW_UP,
            next_follow_up_at=timezone.now() - timedelta(days=1),
        )
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enquiry Follow-ups Due")
        self.assertContains(response, overdue.enquiry_code)
