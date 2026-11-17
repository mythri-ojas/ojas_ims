from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.enquiries.models import Enquiry
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from common.choices import EnquiryStatus


class EnquiryModelTests(TestCase):
    def setUp(self):
        self.user = make_user(username="model_user")
        self.course = make_course(name="Python")

    def test_generates_enquiry_code_on_save(self):
        enquiry = make_enquiry(user=self.user, course=self.course)
        year = timezone.localdate().year
        self.assertTrue(enquiry.enquiry_code.startswith(f"ENQ-{year}-"))
        self.assertRegex(enquiry.enquiry_code, rf"^ENQ-{year}-\d{{4}}$")

    def test_enquiry_codes_increment(self):
        first = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="First Candidate",
            mobile="9876543211",
        )
        second = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Second Candidate",
            mobile="9876543212",
        )
        self.assertNotEqual(first.enquiry_code, second.enquiry_code)
        self.assertEqual(
            int(second.enquiry_code.rsplit("-", 1)[-1]),
            int(first.enquiry_code.rsplit("-", 1)[-1]) + 1,
        )

    def test_invalid_mobile_raises_validation_error(self):
        enquiry = Enquiry(
            candidate_name="Bad Mobile",
            mobile="123",
            course=self.course,
            created_by=self.user,
        )
        with self.assertRaises(ValidationError):
            enquiry.full_clean()

    def test_is_follow_up_overdue_true_for_past_open_enquiry(self):
        enquiry = make_enquiry(
            user=self.user,
            course=self.course,
            status=EnquiryStatus.INTERESTED,
            next_follow_up_at=timezone.now() - timedelta(hours=1),
        )
        self.assertTrue(enquiry.is_follow_up_overdue)

    def test_is_follow_up_overdue_false_for_converted(self):
        enquiry = make_enquiry(
            user=self.user,
            course=self.course,
            status=EnquiryStatus.CONVERTED,
            next_follow_up_at=timezone.now() - timedelta(hours=1),
        )
        self.assertFalse(enquiry.is_follow_up_overdue)

    def test_overdue_follow_ups_queryset(self):
        overdue = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Overdue Person",
            mobile="9876543213",
            status=EnquiryStatus.FOLLOW_UP,
            next_follow_up_at=timezone.now() - timedelta(days=1),
        )
        make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Future Person",
            mobile="9876543214",
            status=EnquiryStatus.FOLLOW_UP,
            next_follow_up_at=timezone.now() + timedelta(days=1),
        )
        codes = list(
            Enquiry.objects.overdue_follow_ups().values_list("enquiry_code", flat=True)
        )
        self.assertEqual(codes, [overdue.enquiry_code])
