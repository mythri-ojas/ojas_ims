from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.followups import follow_up_summary_stats, local_day_bounds
from apps.enquiries.models import EnquiryFollowUp
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from common.choices import EnquiryStatus, FollowUpAction


class FollowUpListAccessTests(TestCase):
    def setUp(self):
        self.course = make_course(name="Follow Course")
        self.counsellor = make_user(username="fu_counsellor", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="fu_finance", role=User.Role.FINANCE)

    def test_list_requires_login(self):
        response = self.client.get(reverse("enquiry_followup_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_finance_can_view_but_not_record(self):
        make_enquiry(
            user=self.counsellor,
            course=self.course,
            status=EnquiryStatus.FOLLOW_UP,
            next_follow_up_at=timezone.now() - timedelta(hours=1),
        )
        self.client.force_login(self.finance)
        response = self.client.get(reverse("enquiry_followup_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enquiry Follow-ups")
        self.assertContains(response, "Scheduled for today")
        self.assertNotContains(response, ">Record<")


class FollowUpClassificationTests(TestCase):
    def setUp(self):
        self.user = make_user(username="fu_class", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Class Course")
        self.client.force_login(self.user)
        start, end = local_day_bounds()
        mid_today = start + timedelta(hours=12)

        self.overdue = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Overdue Person",
            mobile="9000010001",
            status=EnquiryStatus.FOLLOW_UP,
            next_follow_up_at=start - timedelta(days=1),
        )
        self.today = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Today Person",
            mobile="9000010002",
            status=EnquiryStatus.INTERESTED,
            next_follow_up_at=mid_today,
        )
        self.upcoming = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Upcoming Person",
            mobile="9000010003",
            status=EnquiryStatus.CONTACTED,
            next_follow_up_at=end + timedelta(days=2),
        )
        self.closed = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Closed Person",
            mobile="9000010004",
            status=EnquiryStatus.CLOSED,
            next_follow_up_at=start - timedelta(days=1),
        )
        self.unscheduled = make_enquiry(
            user=self.user,
            course=self.course,
            candidate_name="Unscheduled Person",
            mobile="9000010005",
            status=EnquiryStatus.NEW,
            next_follow_up_at=None,
        )

    def test_summary_cards_use_local_date_buckets(self):
        stats = follow_up_summary_stats()
        self.assertEqual(stats["overdue_count"], 1)
        self.assertEqual(stats["today_count"], 1)
        self.assertEqual(stats["upcoming_count"], 1)
        # Closed never counted; unscheduled not in scheduled buckets.
        response = self.client.get(reverse("enquiry_followup_list"))
        self.assertEqual(response.context["stats"]["overdue_count"], 1)
        self.assertEqual(response.context["stats"]["today_count"], 1)
        self.assertEqual(response.context["stats"]["upcoming_count"], 1)

    def test_category_filters_and_excludes_terminal(self):
        overdue = self.client.get(
            reverse("enquiry_followup_list"),
            {"category": "overdue"},
        )
        self.assertContains(overdue, "Overdue Person")
        self.assertNotContains(overdue, "Today Person")
        self.assertNotContains(overdue, "Closed Person")

        today = self.client.get(
            reverse("enquiry_followup_list"),
            {"category": "today"},
        )
        self.assertContains(today, "Today Person")
        self.assertNotContains(today, "Overdue Person")

        upcoming = self.client.get(
            reverse("enquiry_followup_list"),
            {"category": "upcoming"},
        )
        self.assertContains(upcoming, "Upcoming Person")
        self.assertNotContains(upcoming, "Today Person")

        unscheduled = self.client.get(
            reverse("enquiry_followup_list"),
            {"category": "unscheduled"},
        )
        self.assertContains(unscheduled, "Unscheduled Person")
        self.assertNotContains(unscheduled, "Overdue Person")

    def test_due_category_matches_dashboard_kpi(self):
        # Force today row into the future half of the day when needed.
        start, _end = local_day_bounds()
        future_today = timezone.now() + timedelta(hours=2)
        if future_today.date() != timezone.localdate():
            future_today = start + timedelta(hours=23)
        type(self.today).objects.filter(pk=self.today.pk).update(
            next_follow_up_at=future_today
        )
        self.today.refresh_from_db()

        due_response = self.client.get(
            reverse("enquiry_followup_list"),
            {"category": "due"},
        )
        dashboard = build_dashboard_context()
        due_count = dashboard["enquiry_follow_ups_count"]
        self.assertEqual(due_response.context["result_count"], due_count)
        self.assertEqual(
            due_response.context["due_count"],
            due_count,
        )
        self.assertContains(due_response, "Overdue Person")
        # Future-today is in Today card / date bucket but not due-now.
        if self.today.next_follow_up_at > timezone.now():
            self.assertNotContains(due_response, "Today Person")

    def test_history_rows_do_not_inflate_counts(self):
        EnquiryFollowUp.objects.create(
            enquiry=self.overdue,
            action=FollowUpAction.CALLED,
            remarks="First call",
            status_after=EnquiryStatus.FOLLOW_UP,
            created_by=self.user,
        )
        EnquiryFollowUp.objects.create(
            enquiry=self.overdue,
            action=FollowUpAction.WHATSAPP,
            remarks="Second note",
            status_after=EnquiryStatus.FOLLOW_UP,
            created_by=self.user,
        )
        stats = follow_up_summary_stats()
        self.assertEqual(stats["overdue_count"], 1)


class FollowUpFilterAndCreateTests(TestCase):
    def setUp(self):
        self.user = make_user(username="fu_filter", role=User.Role.COUNSELLOR)
        self.other = make_user(username="fu_other", role=User.Role.COUNSELLOR)
        self.python = make_course(name="Python FU")
        self.java = make_course(name="Java FU")
        self.client.force_login(self.user)
        self.alpha = make_enquiry(
            user=self.user,
            course=self.python,
            candidate_name="Alpha Follow",
            mobile="9000020001",
            status=EnquiryStatus.FOLLOW_UP,
            assigned_to=self.user,
            next_follow_up_at=timezone.now() - timedelta(days=1),
        )
        self.beta = make_enquiry(
            user=self.user,
            course=self.java,
            candidate_name="Beta Follow",
            mobile="9000020002",
            status=EnquiryStatus.INTERESTED,
            assigned_to=self.other,
            next_follow_up_at=timezone.now() - timedelta(hours=3),
        )

    def test_search_status_course_and_assignee_filters(self):
        by_name = self.client.get(
            reverse("enquiry_followup_list"),
            {"q": "Alpha"},
        )
        self.assertContains(by_name, "Alpha Follow")
        self.assertNotContains(by_name, "Beta Follow")

        by_course = self.client.get(
            reverse("enquiry_followup_list"),
            {"course": self.java.pk},
        )
        self.assertContains(by_course, "Beta Follow")
        self.assertNotContains(by_course, "Alpha Follow")

        by_assignee = self.client.get(
            reverse("enquiry_followup_list"),
            {"assigned_to": self.other.pk},
        )
        self.assertContains(by_assignee, "Beta Follow")
        self.assertNotContains(by_assignee, "Alpha Follow")

    def test_invalid_category_and_page_are_handled(self):
        response = self.client.get(
            reverse("enquiry_followup_list"),
            {"category": "not-real", "page": 99, "page_size": 10},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["filters"]["category"], "")

    def test_finance_cannot_post_followup(self):
        finance = make_user(username="fu_block", role=User.Role.FINANCE)
        self.client.force_login(finance)
        response = self.client.post(
            reverse("enquiry_followup_create", kwargs={"pk": self.alpha.pk}),
            {
                "action": FollowUpAction.CALLED,
                "remarks": "Should fail",
                "status_after": EnquiryStatus.CONTACTED,
                "next_follow_up_at": (timezone.now() + timedelta(days=1)).strftime(
                    "%Y-%m-%dT%H:%M"
                ),
                "next_follow_up_action": FollowUpAction.VISIT,
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_followup_create_updates_status_schedule_and_history(self):
        next_at = timezone.now() + timedelta(days=1)
        response = self.client.post(
            reverse("enquiry_followup_create", kwargs={"pk": self.alpha.pk}),
            {
                "action": FollowUpAction.CALLED,
                "remarks": "Discussed fees",
                "status_after": EnquiryStatus.INTERESTED,
                "next_follow_up_at": next_at.strftime("%Y-%m-%dT%H:%M"),
                "next_follow_up_action": FollowUpAction.VISIT,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.alpha.refresh_from_db()
        self.assertEqual(self.alpha.status, EnquiryStatus.INTERESTED)
        self.assertEqual(self.alpha.next_follow_up_action, FollowUpAction.VISIT)
        history = EnquiryFollowUp.objects.filter(enquiry=self.alpha)
        self.assertEqual(history.count(), 1)
        self.assertEqual(history.get().created_by_id, self.user.pk)
        self.assertEqual(history.get().remarks, "Discussed fees")

    def test_invalid_followup_reopens_modal_with_errors(self):
        response = self.client.post(
            reverse("enquiry_followup_create", kwargs={"pk": self.alpha.pk}),
            {
                "action": FollowUpAction.CALLED,
                "remarks": "",
                "status_after": EnquiryStatus.INTERESTED,
                "next_follow_up_at": "",
                "next_follow_up_action": "",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.context["show_followup_modal"])
        self.assertContains(response, "Record Follow-up", status_code=400)

    def test_detail_record_followup_query_opens_modal(self):
        response = self.client.get(
            reverse("enquiry_detail", kwargs={"pk": self.alpha.pk}),
            {"record_followup": "1"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["show_followup_modal"])

    def test_list_query_budget_stays_bounded(self):
        for index in range(8):
            make_enquiry(
                user=self.user,
                course=self.python,
                candidate_name=f"Bulk {index}",
                mobile=f"90000300{index:02d}",
                status=EnquiryStatus.FOLLOW_UP,
                next_follow_up_at=timezone.now() - timedelta(hours=index + 1),
            )
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse("enquiry_followup_list"))
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 14)
