"""P017-B4 Fee Dues dashboard integration tests (DB01–DB12, E2E A–J focused)."""

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock
from zoneinfo import ZoneInfo

from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.dashboard import build_dashboard_context
from apps.core.dashboard_fee_dues import build_fee_dues_dashboard_context
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user
from apps.finance.fee_dues import review_required_schedule_queryset
from apps.finance.fee_dues_workspace import (
    FU_CLASS_ACTION_DUE,
    count_action_due_followups,
    followup_queryset_for_classification,
    workspace_url,
)
from apps.finance.fee_followup_interactions import record_fee_followup_interaction
from apps.finance.fee_followup_lifecycle import (
    request_fee_followup_closure,
    resolve_reopened_outstanding_review_new_followup,
)
from apps.finance.fee_followups import business_today, create_fee_followup
from apps.finance.models import (
    FeeFollowUpReopenReview,
    FeeInstallment,
    FeeSchedule,
    PaymentAllocation,
)
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    EnquiryStatus,
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPriority,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpStatus,
    FeeScheduleStatus,
    PaymentAllocationStatus,
    PaymentMode,
)

BUSINESS_TZ = ZoneInfo("Asia/Kolkata")
ZERO = Decimal("0.00")


def _m(value) -> Decimal:
    return Decimal(value)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=True,
    TIME_ZONE="Asia/Kolkata",
)
class FeeDuesDashboardB4Tests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b4_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b4_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b4_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b4_cou", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="b4_fin", role=User.Role.FINANCE)
        self.receptionist = make_user(username="b4_rec", role=User.Role.RECEPTIONIST)
        self.course = make_course(name="B4 Course", course_code="B4")

    def _pay(self, admission, amount, *, key, user=None):
        return record_payment(
            admission=admission,
            amount=_m(amount),
            mode=PaymentMode.CASH,
            user=user or self.admin,
            idempotency_key=key,
            external_reference="",
        )

    def _open_followup(self, admission, *, assignee=None, next_date=None, priority=None):
        today = business_today()
        next_date = next_date or today
        kwargs = {
            "admission": admission,
            "actor": self.manager,
            "assigned_to": assignee or self.counsellor,
            "priority": priority or FeeFollowUpPriority.MEDIUM,
            "next_follow_up_date": next_date,
        }
        if next_date < today:
            kwargs["past_date_reason"] = "B4 overdue seed"
        return create_fee_followup(**kwargs)

    def _make_schedule(
        self,
        admission,
        *,
        paid="5000.00",
        outstanding="10000.00",
        total_scheduled="9000.00",
        review_required=False,
    ):
        return FeeSchedule.objects.create(
            admission=admission,
            version=1,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("15000.00"),
            valid_paid_baseline_snapshot=_m(paid),
            outstanding_baseline_snapshot=_m(outstanding),
            total_scheduled_amount=_m(total_scheduled),
            review_required=review_required,
            created_by=self.admin,
            updated_by=self.admin,
            activated_at=timezone.now(),
            activated_by=self.admin,
        )

    def _add_installment(self, schedule, *, amount, due_date, sequence=1):
        return FeeInstallment.objects.create(
            schedule=schedule,
            sequence=sequence,
            amount=_m(amount),
            due_date=due_date,
            created_by=self.admin,
        )

    def test_scenario_a_outstanding_without_schedule(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="B4 Unscheduled",
            mobile="9876504001",
        )
        self._pay(adm, "5000.00", key="b4-a-1")
        ctx = build_fee_dues_dashboard_context(self.admin)
        cards = {c["key"]: c for c in ctx["fee_dues_financial_cards"]}
        self.assertEqual(cards["total_outstanding"]["amount"], _m("10000.00"))
        self.assertEqual(cards["pending_admissions"]["count"], 1)
        self.assertEqual(cards["confirmed_overdue"]["amount"], ZERO)
        self.assertEqual(cards["due_today_fees"]["amount"], ZERO)
        self.assertEqual(cards["upcoming_scheduled"]["amount"], ZERO)
        self.assertEqual(cards["unscheduled"]["amount"], _m("10000.00"))
        dist = ctx["fee_dues_distribution"]
        self.assertTrue(dist["reconciles"])
        self.assertEqual(dist["total"], _m("10000.00"))
        by_key = {s["key"]: s for s in dist["segments"]}
        self.assertEqual(by_key["unscheduled"]["amount"], _m("10000.00"))
        self.assertEqual(by_key["review_required"]["amount"], ZERO)

        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard"))
        html = response.content.decode()
        self.assertIn("Fee Dues &amp; Follow-up Overview", html)
        self.assertIn("₹10,000.00", html)
        dest = self.client.get(cards["unscheduled"]["url"])
        self.assertEqual(dest.status_code, 200)
        self.assertEqual(dest.context["workspace_tab"], "installments")

    def test_scenario_b_scheduled_distribution_reconciles(self):
        today = business_today()
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="B4 Scheduled",
            mobile="9876504002",
        )
        pay = self._pay(adm, "5000.00", key="b4-b-1")
        schedule = self._make_schedule(adm, total_scheduled="9000.00")
        overdue_inst = self._add_installment(
            schedule, amount="3000.00", due_date=today - timedelta(days=5), sequence=1
        )
        self._add_installment(
            schedule, amount="2000.00", due_date=today, sequence=2
        )
        self._add_installment(
            schedule, amount="4000.00", due_date=today + timedelta(days=10), sequence=3
        )
        PaymentAllocation.objects.create(
            payment=pay,
            installment=overdue_inst,
            amount=_m("1000.00"),
            status=PaymentAllocationStatus.ACTIVE,
            created_by=self.admin,
        )
        # Remaining: overdue 2000, today 2000, upcoming 4000, unscheduled 1000
        ctx = build_fee_dues_dashboard_context(self.admin)
        cards = {c["key"]: c for c in ctx["fee_dues_financial_cards"]}
        self.assertEqual(cards["total_outstanding"]["amount"], _m("10000.00"))
        self.assertEqual(cards["confirmed_overdue"]["amount"], _m("2000.00"))
        self.assertEqual(cards["due_today_fees"]["amount"], _m("2000.00"))
        self.assertEqual(cards["upcoming_scheduled"]["amount"], _m("4000.00"))
        # outstanding 10000 - scheduled remaining 8000 = unscheduled 2000
        self.assertEqual(cards["unscheduled"]["amount"], _m("2000.00"))
        dist = ctx["fee_dues_distribution"]
        self.assertTrue(dist["reconciles"])
        parts = sum((s["amount"] for s in dist["segments"]), ZERO)
        self.assertEqual(parts, dist["total"])

        review_adm = make_admission(
            course=self.course,
            agreed_fee="8000.00",
            user=self.manager,
            student_name="B4 Review",
            mobile="9876504003",
        )
        self._pay(review_adm, "1000.00", key="b4-b-2")
        self._make_schedule(
            review_adm,
            paid="1000.00",
            outstanding="7000.00",
            total_scheduled="7000.00",
            review_required=True,
        )
        self._add_installment(
            FeeSchedule.objects.get(admission=review_adm),
            amount="7000.00",
            due_date=today - timedelta(days=2),
        )
        ctx2 = build_fee_dues_dashboard_context(self.admin)
        dist2 = ctx2["fee_dues_distribution"]
        self.assertTrue(dist2["reconciles"])
        by_key = {s["key"]: s for s in dist2["segments"]}
        self.assertEqual(by_key["review_required"]["amount"], _m("7000.00"))
        # Review amounts excluded from confirmed overdue for that admission.
        self.assertGreaterEqual(
            by_key["overdue"]["amount"] + by_key["due_today"]["amount"]
            + by_key["upcoming"]["amount"]
            + by_key["unscheduled"]["amount"]
            + by_key["review_required"]["amount"],
            _m("17000.00"),
        )
        self.assertEqual(dist2["total"], _m("17000.00"))
        self.assertIn(
            review_adm.pk,
            {a.pk for a in review_required_schedule_queryset()},
        )

    def test_scenario_c_followup_classification_and_action_due(self):
        today = business_today()
        names = [
            ("Overdue A", today - timedelta(days=3), "9876504011"),
            ("Overdue B", today - timedelta(days=1), "9876504012"),
            ("Due Today", today, "9876504013"),
            ("Upcoming A", today + timedelta(days=2), "9876504014"),
            ("Upcoming B", today + timedelta(days=5), "9876504015"),
            ("Closed Hist", today - timedelta(days=10), "9876504016"),
        ]
        for name, next_date, mobile in names:
            adm = make_admission(
                course=self.course,
                agreed_fee="5000.00",
                user=self.manager,
                student_name=name,
                mobile=mobile,
            )
            self._pay(adm, "1000.00", key=f"b4-c-{mobile}")
            fu = self._open_followup(adm, next_date=next_date)
            if name.startswith("Closed"):
                # Auto-settlement closes the follow-up while preserving history.
                self._pay(adm, "4000.00", key=f"b4-c-close-{mobile}")
                fu.refresh_from_db()
                self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)

        ctx = build_fee_dues_dashboard_context(self.admin)
        action = {c["key"]: c for c in ctx["fee_dues_action_centre"]}
        self.assertEqual(action["active_followups"]["count"], 5)
        self.assertEqual(action["overdue_followups"]["count"], 2)
        self.assertEqual(action["due_today_followups"]["count"], 1)
        self.assertEqual(action["upcoming_followups"]["count"], 2)
        self.assertEqual(ctx["dues_follow_ups_kpi"]["value"], 3)
        self.assertEqual(count_action_due_followups(), 3)
        self.assertEqual(
            followup_queryset_for_classification(FU_CLASS_ACTION_DUE).count(), 3
        )
        self.assertTrue(
            ctx["fee_dues_followup_date_reconcile"]["action_due_matches"]
        )

        dash = build_dashboard_context(user=self.admin)
        by_key = {kpi["key"]: kpi for kpi in dash["kpis"]}
        self.assertTrue(by_key["dues_follow_ups"]["available"])
        self.assertEqual(by_key["dues_follow_ups"]["value"], 3)
        self.assertIn("fu_class=action_due", by_key["dues_follow_ups"]["url"])

        self.client.force_login(self.admin)
        dest = self.client.get(by_key["dues_follow_ups"]["url"])
        self.assertEqual(dest.status_code, 200)
        self.assertEqual(dest.context["workspace_tab"], "followups")
        self.assertEqual(dest.context["fu_class"], FU_CLASS_ACTION_DUE)
        self.assertEqual(dest.context["page_obj"].paginator.count, 3)

    def test_scenario_d_missed_promise_lifecycle(self):
        today = business_today()
        adm = make_admission(
            course=self.course,
            agreed_fee="12000.00",
            user=self.manager,
            student_name="B4 Promise",
            mobile="9876504021",
        )
        self._pay(adm, "2000.00", key="b4-d-base")
        fu = self._open_followup(adm, next_date=today)
        record_fee_followup_interaction(
            follow_up=fu,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.PHONE,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Promise six thousand",
            next_follow_up_date=today + timedelta(days=3),
            promised_payment_amount=_m("6000.00"),
            promised_payment_date=today - timedelta(days=1),
            past_promised_date_reason="B4 missed seed",
        )
        ctx = build_fee_dues_dashboard_context(self.admin)
        action = {c["key"]: c for c in ctx["fee_dues_action_centre"]}
        self.assertEqual(action["missed_promises"]["count"], 1)

        self._pay(adm, "6000.00", key="b4-d-fulfill")
        ctx2 = build_fee_dues_dashboard_context(self.admin)
        action2 = {c["key"]: c for c in ctx2["fee_dues_action_centre"]}
        self.assertEqual(action2["missed_promises"]["count"], 0)

        # Reverse fulfillment — miss again if CURRENT promise remains past due.
        pay = adm.payments.order_by("-id").first()
        reverse_payment(payment=pay, user=self.director, reason="B4 promise reverse")
        ctx3 = build_fee_dues_dashboard_context(self.admin)
        action3 = {c["key"]: c for c in ctx3["fee_dues_action_centre"]}
        self.assertEqual(action3["missed_promises"]["count"], 1)

    def test_scenario_e_closure_and_reopened(self):
        today = business_today()
        adm = make_admission(
            course=self.course,
            agreed_fee="9000.00",
            user=self.manager,
            student_name="B4 Closure",
            mobile="9876504031",
        )
        self._pay(adm, "2000.00", key="b4-e-1")
        fu = self._open_followup(adm, next_date=today)
        request_fee_followup_closure(
            follow_up=fu,
            actor=self.counsellor,
            reason="Student requesting pause",
        )
        ctx = build_fee_dues_dashboard_context(self.admin)
        action = {c["key"]: c for c in ctx["fee_dues_action_centre"]}
        self.assertEqual(action["pending_closure"]["count"], 1)
        self.assertEqual(action["active_followups"]["count"], 1)

        settle = self._pay(adm, "7000.00", key="b4-e-settle")
        ctx2 = build_fee_dues_dashboard_context(self.admin)
        action2 = {c["key"]: c for c in ctx2["fee_dues_action_centre"]}
        self.assertEqual(action2["active_followups"]["count"], 0)
        self.assertEqual(action2["pending_closure"]["count"], 0)
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)

        reverse_payment(
            payment=settle, user=self.director, reason="B4 reopen seed"
        )
        ctx3 = build_fee_dues_dashboard_context(self.admin)
        action3 = {c["key"]: c for c in ctx3["fee_dues_action_centre"]}
        self.assertEqual(action3["pending_reopened"]["count"], 1)
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)

        review = FeeFollowUpReopenReview.objects.get(
            status=FeeFollowUpReopenReviewStatus.PENDING, admission=adm
        )
        resolve_reopened_outstanding_review_new_followup(
            review=review,
            actor=self.manager,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=today,
            resolution_reason="B4 reopen create follow-up",
        )
        ctx4 = build_fee_dues_dashboard_context(self.admin)
        action4 = {c["key"]: c for c in ctx4["fee_dues_action_centre"]}
        self.assertEqual(action4["pending_reopened"]["count"], 0)
        self.assertEqual(action4["active_followups"]["count"], 1)

    def test_scenario_f_schedule_review_metric(self):
        today = business_today()
        adm = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="B4 Zero Review",
            mobile="9876504041",
        )
        self._pay(adm, "10000.00", key="b4-f-full")
        self._make_schedule(
            adm,
            paid="10000.00",
            outstanding="0.00",
            total_scheduled="0.00",
            review_required=True,
        )
        ctx = build_fee_dues_dashboard_context(self.admin)
        action = {c["key"]: c for c in ctx["fee_dues_action_centre"]}
        self.assertEqual(action["schedule_review"]["count"], 1)
        cards = {c["key"]: c for c in ctx["fee_dues_financial_cards"]}
        self.assertEqual(cards["total_outstanding"]["amount"], ZERO)
        dist = ctx["fee_dues_distribution"]
        self.assertTrue(dist["empty"] or dist["total"] == ZERO)
        # Zero-outstanding review still discoverable via destination.
        self.client.force_login(self.admin)
        dest = self.client.get(action["schedule_review"]["url"])
        self.assertEqual(dest.status_code, 200)
        self.assertEqual(dest.context["workspace_tab"], "installments")

    def test_scenario_g_permission_isolation(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="5000.00",
            user=self.manager,
            student_name="B4 Perm",
            mobile="9876504051",
        )
        self._pay(adm, "1000.00", key="b4-g-1")
        self._open_followup(adm, next_date=business_today() - timedelta(days=1))

        # Receptionist: financial overview yes, follow-ups no.
        rec_ctx = build_fee_dues_dashboard_context(self.receptionist)
        self.assertTrue(rec_ctx["fee_dues_overview_available"])
        self.assertFalse(rec_ctx["fee_dues_followup_centre_available"])
        self.assertFalse(rec_ctx["dues_follow_ups_kpi"]["available"])
        self.assertEqual(len(rec_ctx["fee_dues_financial_cards"]), 6)
        self.assertEqual(rec_ctx["fee_dues_action_centre"], [])

        self.client.force_login(self.receptionist)
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("Fee Dues &amp; Follow-up Overview", html)
        self.assertIn("Total Outstanding Fees", html)
        self.assertNotIn("Follow-up Action Centre", html)
        self.assertNotIn("Missed Payment Promises", html)
        self.assertIn("Not authorized to view fee follow-ups", html)

        # Counsellor: both sections.
        cou_ctx = build_fee_dues_dashboard_context(self.counsellor)
        self.assertTrue(cou_ctx["fee_dues_overview_available"])
        self.assertTrue(cou_ctx["fee_dues_followup_centre_available"])
        self.assertEqual(cou_ctx["dues_follow_ups_kpi"]["value"], 1)

    def test_scenario_h_existing_dashboard_regression(self):
        make_enquiry(
            user=self.counsellor,
            course=self.course,
            candidate_name="B4 Enquiry",
            mobile="9000400001",
            status=EnquiryStatus.NEW,
        )
        context = build_dashboard_context(user=self.counsellor)
        by_key = {kpi["key"]: kpi for kpi in context["kpis"]}
        self.assertEqual(by_key["total_enquiries"]["value"], 1)
        self.assertEqual(by_key["new_enquiries"]["value"], 1)
        self.assertTrue(by_key["total_admissions"]["available"])
        self.assertTrue(by_key["ongoing_batches"]["available"])
        self.assertTrue(by_key["enquiry_follow_ups"]["available"])
        self.assertTrue(context["latest_admissions_available"])
        self.assertFalse(context["action_centre_available"])
        self.assertTrue(context["finance_section_available"])

        self.client.force_login(self.counsellor)
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("Latest Admissions", html)
        self.assertIn("Course-wise Enquiries", html)
        self.assertIn("Enquiry Follow-ups Due", html)
        self.assertIn("Action Centre", html)
        self.assertIn("Batch grouping unavailable", html)
        self.assertIn("Today’s Collections", html)
        self.assertIn("B4 Enquiry", html)

    def test_scenario_i_business_date_boundary(self):
        day_one = date(2026, 12, 3)
        day_two = date(2026, 12, 4)
        adm = make_admission(
            course=self.course,
            agreed_fee="6000.00",
            user=self.manager,
            student_name="B4 Boundary",
            mobile="9876504061",
        )
        self._pay(adm, "1000.00", key="b4-i-1")
        with mock.patch(
            "apps.finance.fee_followups.business_today", return_value=day_one
        ), mock.patch(
            "apps.finance.fee_dues_workspace.business_today", return_value=day_one
        ), mock.patch(
            "apps.core.dashboard_fee_dues.business_today", return_value=day_one
        ):
            fu = create_fee_followup(
                admission=adm,
                actor=self.manager,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.MEDIUM,
                next_follow_up_date=day_two,
            )
            ctx1 = build_fee_dues_dashboard_context(self.admin, business_date=day_one)
            action1 = {c["key"]: c for c in ctx1["fee_dues_action_centre"]}
            self.assertEqual(action1["upcoming_followups"]["count"], 1)
            self.assertEqual(action1["due_today_followups"]["count"], 0)
            self.assertEqual(ctx1["dues_follow_ups_kpi"]["value"], 0)
            self.assertIn("03 December 2026", ctx1["fee_dues_as_of_label"])

        with mock.patch(
            "apps.finance.fee_followups.business_today", return_value=day_two
        ), mock.patch(
            "apps.finance.fee_dues_workspace.business_today", return_value=day_two
        ), mock.patch(
            "apps.core.dashboard_fee_dues.business_today", return_value=day_two
        ):
            ctx2 = build_fee_dues_dashboard_context(self.admin, business_date=day_two)
            action2 = {c["key"]: c for c in ctx2["fee_dues_action_centre"]}
            self.assertEqual(action2["due_today_followups"]["count"], 1)
            self.assertEqual(action2["upcoming_followups"]["count"], 0)
            self.assertEqual(ctx2["dues_follow_ups_kpi"]["value"], 1)
            self.assertIn("04 December 2026", ctx2["fee_dues_as_of_label"])
            fu.refresh_from_db()
            self.assertEqual(fu.next_follow_up_date, day_two)

    def test_get_dashboard_is_immutable(self):
        from apps.finance.models import (
            FeeFollowUp,
            FeeFollowUpClosureRequest,
            FeeFollowUpInteraction,
            Payment,
        )

        adm = make_admission(
            course=self.course,
            agreed_fee="4000.00",
            user=self.manager,
            student_name="B4 Immutable",
            mobile="9876504071",
        )
        self._pay(adm, "500.00", key="b4-imm-1")
        self._open_followup(adm)
        before = (
            Payment.objects.count(),
            FeeFollowUp.objects.count(),
            FeeFollowUpInteraction.objects.count(),
            FeeFollowUpClosureRequest.objects.count(),
        )
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        after = (
            Payment.objects.count(),
            FeeFollowUp.objects.count(),
            FeeFollowUpInteraction.objects.count(),
            FeeFollowUpClosureRequest.objects.count(),
        )
        self.assertEqual(before, after)

    def test_navigation_matrix_urls(self):
        ctx = build_fee_dues_dashboard_context(self.admin)
        expected_fragments = [
            ("tab=outstanding", ctx["fee_dues_financial_cards"][0]["url"]),
            ("due_category=overdue", ctx["fee_dues_financial_cards"][2]["url"]),
            ("due_category=due_today", ctx["fee_dues_financial_cards"][3]["url"]),
            ("due_category=upcoming", ctx["fee_dues_financial_cards"][4]["url"]),
            ("due_category=unscheduled", ctx["fee_dues_financial_cards"][5]["url"]),
            ("fu_class=action_due", ctx["dues_follow_ups_kpi"]["url"]),
        ]
        for fragment, url in expected_fragments:
            self.assertIn(fragment, url)
        for segment in ctx["fee_dues_distribution"]["segments"]:
            self.assertIn("tab=installments", segment["url"])
        for card in ctx["fee_dues_action_centre"]:
            self.assertTrue(card["url"].startswith("/finance/fee-dues/"))

    def test_query_budget_remains_bounded(self):
        for index in range(8):
            adm = make_admission(
                course=self.course,
                agreed_fee="5000.00",
                user=self.manager,
                student_name=f"B4 Q{index}",
                mobile=f"987650408{index}",
            )
            self._pay(adm, "500.00", key=f"b4-q-{index}")
            self._open_followup(
                adm, next_date=business_today() - timedelta(days=index % 3)
            )
        with CaptureQueriesContext(connection) as captured:
            context = build_dashboard_context(user=self.admin)
        # B4A + P018-B7: bounded dashboard queries (no per-admission / per-expense N+1).
        # Expense overview adds legitimate fixed overhead on top of Fee Dues.
        self.assertLessEqual(len(captured), context["dashboard_query_budget"] + 5)
        # P020-B5 unified overview adds fixed presentation queries on the dashboard.
        self.assertLessEqual(len(captured), 220)

    def test_b4a_portfolio_query_count_does_not_scale_with_n(self):
        """OPT25 — portfolio aggregation must stay batch-bounded as N grows."""
        from apps.finance.fee_dues import pending_fee_base_queryset
        from apps.finance.fee_installments import aggregate_portfolio_due_summary

        for index in range(5):
            adm = make_admission(
                course=self.course,
                agreed_fee="5000.00",
                user=self.manager,
                student_name=f"B4A Scale A{index}",
                mobile=f"987650490{index}",
            )
            self._pay(adm, "500.00", key=f"b4a-scale-a-{index}")
        with CaptureQueriesContext(connection) as first:
            s1 = aggregate_portfolio_due_summary(pending_fee_base_queryset())
        for index in range(10):
            adm = make_admission(
                course=self.course,
                agreed_fee="5000.00",
                user=self.manager,
                student_name=f"B4A Scale B{index}",
                mobile=f"987650491{index}",
            )
            self._pay(adm, "500.00", key=f"b4a-scale-b-{index}")
        with CaptureQueriesContext(connection) as second:
            s2 = aggregate_portfolio_due_summary(pending_fee_base_queryset())
        self.assertEqual(s1.total_actual_outstanding, _m("22500.00"))
        self.assertEqual(s2.total_actual_outstanding, _m("67500.00"))
        # Query count must not grow linearly with admissions.
        self.assertLessEqual(len(first), 12)
        self.assertLessEqual(len(second), 12)
        self.assertLessEqual(abs(len(second) - len(first)), 3)
