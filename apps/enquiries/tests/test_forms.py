from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.forms import EnquiryFollowUpForm, EnquiryForm
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from common.choices import EnquiryStatus, FollowUpAction


class EnquiryFormTests(TestCase):
    def setUp(self):
        self.counsellor = make_user(username="form_counsellor", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="form_manager", role=User.Role.MANAGER)
        self.course = make_course(name="Java")

    def _valid_data(self, **overrides):
        data = {
            "candidate_name": "Anita Sharma",
            "mobile": "9988776655",
            "course": self.course.pk,
            "source": "WALK_IN",
            "status": EnquiryStatus.NEW,
            "remarks": "Walk-in morning",
            "next_follow_up_at": "",
            "next_follow_up_action": "",
            "assigned_to": "",
        }
        data.update(overrides)
        return data

    def test_valid_create_form(self):
        form = EnquiryForm(self._valid_data(), user=self.counsellor)
        self.assertTrue(form.is_valid(), form.errors)

    def test_rejects_short_name(self):
        form = EnquiryForm(self._valid_data(candidate_name="A"), user=self.counsellor)
        self.assertFalse(form.is_valid())
        self.assertIn("candidate_name", form.errors)

    def test_rejects_invalid_mobile(self):
        form = EnquiryForm(self._valid_data(mobile="12345"), user=self.counsellor)
        self.assertFalse(form.is_valid())
        self.assertIn("mobile", form.errors)

    def test_counsellor_cannot_set_converted(self):
        form = EnquiryForm(
            self._valid_data(status=EnquiryStatus.CONVERTED),
            user=self.counsellor,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("status", form.errors)

    def test_manager_can_set_converted(self):
        form = EnquiryForm(
            self._valid_data(status=EnquiryStatus.CONVERTED),
            user=self.manager,
        )
        self.assertTrue(form.is_valid(), form.errors)


class EnquiryFollowUpFormTests(TestCase):
    def setUp(self):
        self.counsellor = make_user(username="fu_counsellor", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="fu_manager", role=User.Role.MANAGER)
        self.enquiry = make_enquiry(user=self.counsellor)

    def test_open_status_requires_next_follow_up(self):
        form = EnquiryFollowUpForm(
            {
                "action": FollowUpAction.CALLED,
                "remarks": "Spoke to candidate",
                "status_after": EnquiryStatus.FOLLOW_UP,
                "next_follow_up_at": "",
                "next_follow_up_action": "",
            },
            enquiry=self.enquiry,
            user=self.counsellor,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("next_follow_up_at", form.errors)

    def test_valid_follow_up_for_open_status(self):
        next_at = (timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        form = EnquiryFollowUpForm(
            {
                "action": FollowUpAction.CALLED,
                "remarks": "Interested in evening batch",
                "status_after": EnquiryStatus.INTERESTED,
                "next_follow_up_at": next_at,
                "next_follow_up_action": FollowUpAction.WHATSAPP,
            },
            enquiry=self.enquiry,
            user=self.counsellor,
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_counsellor_cannot_follow_up_to_converted(self):
        form = EnquiryFollowUpForm(
            {
                "action": FollowUpAction.VISIT,
                "remarks": "Paid fees",
                "status_after": EnquiryStatus.CONVERTED,
                "next_follow_up_at": "",
                "next_follow_up_action": "",
            },
            enquiry=self.enquiry,
            user=self.counsellor,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("status_after", form.errors)

    def test_manager_can_follow_up_to_converted(self):
        form = EnquiryFollowUpForm(
            {
                "action": FollowUpAction.VISIT,
                "remarks": "Paid fees",
                "status_after": EnquiryStatus.CONVERTED,
                "next_follow_up_at": "",
                "next_follow_up_action": "",
            },
            enquiry=self.enquiry,
            user=self.manager,
        )
        self.assertTrue(form.is_valid(), form.errors)
