from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.dashboard import DASHBOARD_LIST_LIMIT, build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from common.choices import EnquiryStatus


class DashboardAccessTests(TestCase):
    def test_anonymous_users_are_redirected_to_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_authenticated_dashboard_renders_operations_header(self):
        self.client.force_login(make_user(username="dash_user"))
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Operations Dashboard", html)
        self.assertIn("Overview of institute admissions, enquiries and daily operations.", html)
        self.assertIn("Total Admissions", html)
        self.assertIn("Total Enquiries", html)
        self.assertIn("Ongoing Batches", html)
        self.assertIn("New Enquiries", html)
        self.assertIn("Enquiry Follow-ups", html)
        self.assertIn("Dues Follow-ups", html)


class DashboardMetricTests(TestCase):
    def setUp(self):
        self.user = make_user(username="dash_metrics", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Dashboard Course")
        self.client.force_login(self.user)

    def test_empty_database_shows_zero_for_supported_enquiry_kpis(self):
        context = build_dashboard_context(user=self.user)
        by_key = {kpi["key"]: kpi for kpi in context["kpis"]}
        self.assertTrue(by_key["total_enquiries"]["available"])
        self.assertEqual(by_key["total_enquiries"]["value"], 0)
        self.assertEqual(by_key["new_enquiries"]["value"], 0)
        self.assertEqual(by_key["enquiry_follow_ups"]["value"], 0)
        self.assertTrue(by_key["total_admissions"]["available"])
        self.assertEqual(by_key["total_admissions"]["value"], 0)
        self.assertTrue(by_key["ongoing_batches"]["available"])
        self.assertEqual(by_key["ongoing_batches"]["value"], 0)
        # Counsellor is authorized for fee follow-ups — empty population is zero.
        self.assertTrue(by_key["dues_follow_ups"]["available"])
        self.assertEqual(by_key["dues_follow_ups"]["value"], 0)

        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("No enquiries yet", html)
        self.assertIn("No admissions yet", html)
        self.assertIn("Fee Dues &amp; Follow-up Overview", html)
        self.assertIn("No outstanding fees to distribute", html)
        self.assertIn("No posted payments recorded", html)
        self.assertIn("Batch grouping unavailable", html)
        self.assertIn("₹0.00", html)
        self.assertNotIn("Module pending", html)
        self.assertNotIn("Dues follow-up workspace is not implemented yet", html)

    def test_enquiry_counts_and_new_status_are_accurate(self):
        make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="New One",
            mobile="9000000001",
            status=EnquiryStatus.NEW,
        )
        make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Contacted One",
            mobile="9000000002",
            status=EnquiryStatus.CONTACTED,
        )
        context = build_dashboard_context()
        by_key = {kpi["key"]: kpi for kpi in context["kpis"]}
        self.assertEqual(by_key["total_enquiries"]["value"], 2)
        self.assertEqual(by_key["new_enquiries"]["value"], 1)

        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("New One", html)
        self.assertIn("Contacted One", html)
        self.assertIn(f'href="{reverse("enquiry_list")}?status=NEW"', html)

    def test_follow_up_count_excludes_terminal_and_avoids_history_double_count(self):
        overdue = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Due Follow",
            mobile="9000000003",
            status=EnquiryStatus.FOLLOW_UP,
            next_follow_up_at=timezone.now() - timedelta(hours=2),
        )
        make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Closed Due",
            mobile="9000000004",
            status=EnquiryStatus.CLOSED,
            next_follow_up_at=timezone.now() - timedelta(hours=2),
        )
        make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Future Due",
            mobile="9000000005",
            status=EnquiryStatus.INTERESTED,
            next_follow_up_at=timezone.now() + timedelta(days=2),
        )
        context = build_dashboard_context()
        by_key = {kpi["key"]: kpi for kpi in context["kpis"]}
        self.assertEqual(by_key["enquiry_follow_ups"]["value"], 1)
        self.assertEqual(len(context["enquiry_follow_ups"]), 1)
        self.assertEqual(context["enquiry_follow_ups"][0].pk, overdue.pk)

    def test_recent_enquiries_are_ordered_newest_first_and_bounded(self):
        for index in range(DASHBOARD_LIST_LIMIT + 2):
            make_enquiry(
                user=self.user,
                course=self.course,
                candidate_name=f"Candidate {index:02d}",
                mobile=f"91100000{index:02d}",
                status=EnquiryStatus.NEW,
            )
        context = build_dashboard_context()
        self.assertEqual(len(context["recent_enquiries"]), DASHBOARD_LIST_LIMIT)
        names = [item.candidate_name for item in context["recent_enquiries"]]
        self.assertEqual(names[0], f"Candidate {DASHBOARD_LIST_LIMIT + 1:02d}")
        self.assertNotIn("Candidate 00", names)

    def test_preferred_timings_show_unavailable_state_not_invented_values(self):
        make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Timing Check",
            mobile="9000000006",
        )
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("Not captured", html)
        self.assertNotIn("Morning", html)
        self.assertNotIn("Evening", html)

    def test_kpi_navigation_uses_named_destinations(self):
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn(f'href="{reverse("enquiry_list")}"', html)
        self.assertIn(f'href="{reverse("admission_list")}"', html)
        self.assertIn(
            f'href="{reverse("enquiry_followup_list")}?category=due"',
            html,
        )
        self.assertIn("Ongoing Batches", html)
        self.assertIn("Dues Follow-ups", html)
        self.assertIn(f'href="{reverse("batch_list")}?status=ongoing"', html)
        # Single Fee Dues sidebar link retained; Dues Follow-ups KPI deep-links Action Due.
        self.assertIn(f'href="{reverse("fee_dues_list")}"', html)
        self.assertIn('data-nav="fee_dues"', html)
        self.assertEqual(html.count('data-nav="fee_dues"'), 1)
        self.assertIn("tab=followups", html)
        self.assertIn("fu_class=action_due", html)

    def test_dashboard_query_budget_stays_bounded(self):
        make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Query Budget",
            mobile="9000000007",
            status=EnquiryStatus.FOLLOW_UP,
            next_follow_up_at=timezone.now() - timedelta(days=1),
        )
        with CaptureQueriesContext(connection) as captured:
            context = build_dashboard_context(user=self.user)
        # P020-B5 unified overview increases absolute queries; budget delta tracks it.
        self.assertLessEqual(len(captured), context["dashboard_query_budget"] + 15)


class DashboardAuthorizationParityTests(TestCase):
    def test_finance_role_still_sees_enquiry_metrics_like_today(self):
        course = make_course(name="Finance Dash Course")
        finance = make_user(username="dash_finance", role=User.Role.FINANCE)
        make_enquiry(
            user=finance,
            course=course,
            candidate_name="Finance Visible",
            mobile="9000000008",
            status=EnquiryStatus.NEW,
        )
        self.client.force_login(finance)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Finance Visible")
        self.assertContains(response, "Total Enquiries")
        self.assertContains(response, "Today’s Collections")
        self.assertContains(response, "₹0.00")
        self.assertContains(response, "No posted payments recorded")
