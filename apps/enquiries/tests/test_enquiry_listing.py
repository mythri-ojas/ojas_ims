from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import Course
from apps.enquiries.listing import DEFAULT_PAGE_SIZE, apply_enquiry_filters, base_enquiry_queryset
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from common.choices import EnquiryStatus


class EnquiryListingAccessTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Listing Course")
        self.counsellor = make_user(username="list_counsellor", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="list_finance", role=User.Role.FINANCE)

    def test_list_requires_login(self):
        response = self.client.get(reverse("enquiry_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_finance_can_view_but_not_manage(self):
        make_enquiry(user=self.counsellor, course=self.course)
        self.client.force_login(self.finance)
        response = self.client.get(reverse("enquiry_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enquiry Records")
        self.assertContains(response, "Total Enquiries")
        self.assertNotContains(response, 'id="openNewEnquiryBtn"')


class EnquiryListingFilterTests(TestCase):
    def setUp(self):
        self.user = make_user(username="filter_user", role=User.Role.COUNSELLOR)
        self.python = make_course(name="Python Listing")
        self.java = make_course(name="Java Listing")
        self.inactive = Course.objects.create(
            name="Legacy Course",
            course_code="LG",
            is_active=False,
        )
        self.client.force_login(self.user)

        self.alpha = make_enquiry(
            user=self.user,
            course=self.python,
            candidate_name="Alpha Preview",
            mobile="9000001001",
            status=EnquiryStatus.NEW,
        )
        self.beta = make_enquiry(
            user=self.user,
            course=self.java,
            candidate_name="Beta Preview",
            mobile="9000001002",
            status=EnquiryStatus.INTERESTED,
        )
        self.gamma = make_enquiry(
            user=self.user,
            course=self.inactive,
            candidate_name="Gamma Preview",
            mobile="9000001003",
            status=EnquiryStatus.FOLLOW_UP,
        )

    def test_search_by_name_mobile_and_code(self):
        by_name = self.client.get(reverse("enquiry_list"), {"q": "Alpha"})
        self.assertContains(by_name, "Alpha Preview")
        self.assertNotContains(by_name, "Beta Preview")

        by_mobile = self.client.get(reverse("enquiry_list"), {"q": "9000001002"})
        self.assertContains(by_mobile, "Beta Preview")
        self.assertNotContains(by_mobile, "Alpha Preview")

        by_code = self.client.get(
            reverse("enquiry_list"),
            {"q": self.gamma.enquiry_code},
        )
        self.assertContains(by_code, "Gamma Preview")
        self.assertNotContains(by_code, "Alpha Preview")

    def test_status_and_course_filters(self):
        status_response = self.client.get(
            reverse("enquiry_list"),
            {"status": EnquiryStatus.INTERESTED},
        )
        self.assertContains(status_response, "Beta Preview")
        self.assertNotContains(status_response, "Alpha Preview")

        course_response = self.client.get(
            reverse("enquiry_list"),
            {"course": self.python.pk},
        )
        self.assertContains(course_response, "Alpha Preview")
        self.assertNotContains(course_response, "Beta Preview")

        inactive_response = self.client.get(
            reverse("enquiry_list"),
            {"course": self.inactive.pk},
        )
        self.assertContains(inactive_response, "Gamma Preview")
        self.assertContains(inactive_response, "Legacy Course (inactive)")

    def test_invalid_status_and_course_are_ignored(self):
        response = self.client.get(
            reverse("enquiry_list"),
            {"status": "NOT_A_STATUS", "course": "999999"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Alpha Preview")
        self.assertContains(response, "Beta Preview")
        self.assertContains(response, "Gamma Preview")

    def test_combined_filters_and_reset(self):
        response = self.client.get(
            reverse("enquiry_list"),
            {
                "q": "Preview",
                "status": EnquiryStatus.NEW,
                "course": self.python.pk,
            },
        )
        self.assertContains(response, "Alpha Preview")
        self.assertNotContains(response, "Beta Preview")
        self.assertContains(response, "Reset Filters")

        reset = self.client.get(reverse("enquiry_list"))
        self.assertContains(reset, "Alpha Preview")
        self.assertContains(reset, "Beta Preview")

    def test_date_range_filter_and_invalid_range(self):
        today = timezone.localdate()
        older = make_enquiry(
            user=self.user,
            course=self.python,
            candidate_name="Older Preview",
            mobile="9000001004",
        )
        Enquiry = older.__class__
        Enquiry.objects.filter(pk=older.pk).update(
            created_at=timezone.now() - timedelta(days=10)
        )

        ranged = self.client.get(
            reverse("enquiry_list"),
            {
                "date_from": today.isoformat(),
                "date_to": today.isoformat(),
            },
        )
        self.assertContains(ranged, "Alpha Preview")
        self.assertNotContains(ranged, "Older Preview")

        invalid = self.client.get(
            reverse("enquiry_list"),
            {
                "date_from": today.isoformat(),
                "date_to": (today - timedelta(days=1)).isoformat(),
            },
        )
        self.assertEqual(invalid.status_code, 200)
        self.assertContains(invalid, "To date must be on or after the from date.")
        self.assertContains(invalid, "Older Preview")

    def test_summary_cards_use_overall_counts(self):
        response = self.client.get(
            reverse("enquiry_list"),
            {"status": EnquiryStatus.NEW},
        )
        self.assertEqual(response.context["stats"]["total"], 3)
        self.assertEqual(response.context["stats"]["new_count"], 1)
        self.assertEqual(response.context["stats"]["interested_count"], 1)
        self.assertEqual(response.context["stats"]["follow_up_count"], 1)
        self.assertEqual(response.context["result_count"], 1)
        self.assertContains(response, "Status: Follow-up")


class EnquiryListingSortPaginationTests(TestCase):
    def setUp(self):
        self.user = make_user(username="sort_user", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Sort Course")
        self.client.force_login(self.user)
        for index in range(25):
            make_enquiry(
                user=self.user,
                course=self.course,
                candidate_name=f"Person {index:02d}",
                mobile=f"9111100{index:03d}",
            )

    def test_default_page_size_and_pagination_persistence(self):
        response = self.client.get(reverse("enquiry_list"), {"q": "Person"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["filters"]["page_size"], DEFAULT_PAGE_SIZE)
        self.assertEqual(len(response.context["enquiries"]), DEFAULT_PAGE_SIZE)
        self.assertEqual(response.context["result_count"], 25)
        self.assertContains(response, "Showing 1-20 of 25 enquiries")
        self.assertContains(response, "page=2")
        page_two = self.client.get(
            reverse("enquiry_list"),
            {"q": "Person", "page": 2},
        )
        self.assertEqual(len(page_two.context["enquiries"]), 5)
        self.assertContains(page_two, 'value="Person"')

    def test_page_size_allowlist_and_invalid_page(self):
        first_page = self.client.get(
            reverse("enquiry_list"),
            {"page_size": 10},
        )
        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(len(first_page.context["enquiries"]), 10)

        last_page = self.client.get(
            reverse("enquiry_list"),
            {"page_size": 10, "page": 99},
        )
        self.assertEqual(last_page.context["page_obj"].number, 3)
        self.assertEqual(len(last_page.context["enquiries"]), 5)

        invalid_size = self.client.get(
            reverse("enquiry_list"),
            {"page_size": 999},
        )
        self.assertEqual(len(invalid_size.context["enquiries"]), DEFAULT_PAGE_SIZE)

    def test_sorting_allowlist(self):
        asc = self.client.get(reverse("enquiry_list"), {"sort": "name_asc", "page_size": 50})
        names = [row.candidate_name for row in asc.context["enquiries"]]
        self.assertEqual(names, sorted(names))

        invalid = self.client.get(reverse("enquiry_list"), {"sort": "password"})
        self.assertEqual(invalid.context["filters"]["sort"], "latest")

    def test_empty_states(self):
        Enquiry = self.course.enquiries.model
        Enquiry.objects.all().delete()
        empty = self.client.get(reverse("enquiry_list"))
        self.assertContains(empty, "No enquiries yet")
        self.assertContains(empty, "New Enquiry")

        make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Only One",
            mobile="9222222222",
        )
        no_match = self.client.get(reverse("enquiry_list"), {"q": "zzzz-no-match"})
        self.assertContains(no_match, "No matching enquiries")
        self.assertContains(no_match, "Reset Filters")


class EnquiryListingQueryTests(TestCase):
    def setUp(self):
        self.user = make_user(username="query_user", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Query Course")
        for index in range(5):
            make_enquiry(
                user=self.user,
                course=self.course,
                candidate_name=f"Query Person {index}",
                mobile=f"9333300{index:03d}",
            )
        self.client.force_login(self.user)

    def test_list_avoids_n_plus_one_on_course(self):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse("enquiry_list"))
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 12)

    def test_apply_filters_helper_orders_deterministically(self):
        qs = apply_enquiry_filters(
            base_enquiry_queryset(),
            {"sort": "latest", "q": "", "status": "", "course": "", "_apply_dates": True},
        )
        self.assertIn("-created_at", qs.query.order_by)
