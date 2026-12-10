"""P017-B3.5 Fee Dues unified workspace tests (tabs, metrics, filters, E2E A–H)."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_dues_workspace import (
    TAB_CLOSURE_REQUESTS,
    TAB_FOLLOWUPS,
    TAB_INSTALLMENTS,
    TAB_OUTSTANDING,
    TAB_REOPENED_REVIEWS,
    classify_followup_date,
    count_active_followups,
    count_missed_promise_followups,
    count_pending_closure_requests,
    count_pending_reopened_reviews,
    workspace_url,
)
from apps.finance.fee_followup_interactions import record_fee_followup_interaction
from apps.finance.fee_followup_lifecycle import (
    approve_fee_followup_closure,
    request_fee_followup_closure,
)
from apps.finance.fee_followups import create_fee_followup, business_today
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPriority,
    FeeFollowUpStatus,
    PaymentMode,
)


class FeeDuesWorkspaceB35Tests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b35_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b35_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b35_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b35_cou", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="b35_fin", role=User.Role.FINANCE)
        self.receptionist = make_user(username="b35_rec", role=User.Role.RECEPTIONIST)
        self.course = make_course(name="B35 Course", course_code="B5")

    def _pay(self, admission, amount, *, key, user=None):
        return record_payment(
            admission=admission,
            amount=amount,
            mode=PaymentMode.CASH,
            user=user or self.admin,
            idempotency_key=key,
            external_reference="",
        )

    def _open_followup(self, admission, *, assignee=None, next_date=None, priority=None):
        kwargs = {
            "admission": admission,
            "actor": self.manager,
            "assigned_to": assignee or self.counsellor,
            "priority": priority or FeeFollowUpPriority.MEDIUM,
            "next_follow_up_date": next_date or business_today(),
        }
        today = business_today()
        if next_date is not None and next_date < today:
            kwargs["past_date_reason"] = "B35 overdue classification seed"
        return create_fee_followup(**kwargs)

    def test_nav01_default_outstanding_tab(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["workspace_tab"], TAB_OUTSTANDING)
        self.assertContains(response, "Outstanding Fees")
        self.assertContains(response, "Manage outstanding fees, installments")

    def test_nav_direct_tab_urls_and_invalid_tab(self):
        self.client.force_login(self.admin)
        for tab in (
            TAB_OUTSTANDING,
            TAB_INSTALLMENTS,
            TAB_FOLLOWUPS,
            TAB_CLOSURE_REQUESTS,
            TAB_REOPENED_REVIEWS,
        ):
            response = self.client.get(reverse("fee_dues_list"), {"tab": tab})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context["workspace_tab"], tab)
        response = self.client.get(reverse("fee_dues_list"), {"tab": "bogus"})
        self.assertEqual(response.context["workspace_tab"], TAB_OUTSTANDING)

    def test_nav_unauthorized_followup_tab_redirects(self):
        self.client.force_login(self.receptionist)
        response = self.client.get(
            reverse("fee_dues_list"), {"tab": TAB_FOLLOWUPS}, follow=False
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("tab=outstanding", response["Location"])

    def test_met_primary_cards_and_clickable_urls(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Metric Student",
            mobile="9876503501",
        )
        self._pay(adm, "2000.00", key="b35-met-1")
        fu = self._open_followup(adm, next_date=business_today() - timedelta(days=2))
        record_fee_followup_interaction(
            follow_up=fu,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.PHONE,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Will pay yesterday promise",
            next_follow_up_date=business_today() + timedelta(days=3),
            promised_payment_date=business_today() - timedelta(days=1),
            past_promised_date_reason="Backdated for missed classification",
            promised_payment_amount=Decimal("1000.00"),
        )
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        cards = {c["key"]: c for c in response.context["primary_summary_cards"]}
        self.assertIn("outstanding", cards)
        self.assertIn("active_followups", cards)
        self.assertIn("missed_promises", cards)
        self.assertGreaterEqual(cards["active_followups"]["value"], 1)
        self.assertGreaterEqual(cards["missed_promises"]["value"], 1)
        self.assertIn("tab=followups", cards["active_followups"]["url"])
        self.assertIn("fu_class=missed_promises", cards["missed_promises"]["url"])
        self.assertIn("tab=installments", cards["overdue_fees"]["url"])

    def test_followup_date_classification(self):
        today = business_today()
        adm = make_admission(
            course=self.course,
            agreed_fee="8000.00",
            user=self.manager,
            student_name="Class Student",
            mobile="9876503502",
        )
        overdue = self._open_followup(adm, next_date=today - timedelta(days=1))
        self.assertEqual(classify_followup_date(overdue, today=today), "overdue")
        adm2 = make_admission(
            course=self.course,
            agreed_fee="8000.00",
            user=self.manager,
            student_name="Class Student 2",
            mobile="9876503503",
        )
        due_today = self._open_followup(adm2, next_date=today)
        self.assertEqual(classify_followup_date(due_today, today=today), "due_today")
        adm3 = make_admission(
            course=self.course,
            agreed_fee="8000.00",
            user=self.manager,
            student_name="Class Student 3",
            mobile="9876503504",
        )
        upcoming = self._open_followup(adm3, next_date=today + timedelta(days=2))
        self.assertEqual(classify_followup_date(upcoming, today=today), "upcoming")

    def test_scenario_b_followup_filters_and_my_followups(self):
        today = business_today()
        adm = make_admission(
            course=self.course,
            agreed_fee="9000.00",
            user=self.manager,
            student_name="MyFu Student",
            mobile="9876503505",
        )
        fu = self._open_followup(
            adm, assignee=self.counsellor, next_date=today - timedelta(days=1)
        )
        self.client.force_login(self.counsellor)
        response = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_FOLLOWUPS, "my_followups": "1", "fu_class": "overdue"},
        )
        self.assertEqual(response.status_code, 200)
        numbers = [row.follow_up_number for row in response.context["follow_ups"]]
        self.assertIn(fu.follow_up_number, numbers)
        # Arbitrary assigned_to must not substitute for My Follow-ups identity.
        response2 = self.client.get(
            reverse("fee_dues_list"),
            {
                "tab": TAB_FOLLOWUPS,
                "my_followups": "1",
                "assigned_to": str(self.manager.pk),
            },
        )
        # my_followups still scopes to counsellor; assigned_to further narrows.
        for row in response2.context["follow_ups"]:
            self.assertEqual(row.assigned_to_id, self.counsellor.pk)

    def test_scenario_c_missed_promises_filter_before_pagination(self):
        today = business_today()
        for i in range(3):
            adm = make_admission(
                course=self.course,
                agreed_fee="5000.00",
                user=self.manager,
                student_name=f"Missed {i}",
                mobile=f"98765036{i:02d}",
            )
            fu = self._open_followup(adm, next_date=today + timedelta(days=1))
            record_fee_followup_interaction(
                follow_up=fu,
                actor=self.counsellor,
                contact_method=FeeFollowUpContactMethod.PHONE,
                outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
                remarks=f"Missed seed {i}",
                next_follow_up_date=today + timedelta(days=2),
                promised_payment_date=today - timedelta(days=2),
                past_promised_date_reason="Missed promise seed",
                promised_payment_amount=Decimal("500.00"),
            )
        # Non-missed CURRENT promise should be excluded.
        adm_ok = make_admission(
            course=self.course,
            agreed_fee="5000.00",
            user=self.manager,
            student_name="Not Missed",
            mobile="9876503699",
        )
        fu_ok = self._open_followup(adm_ok, next_date=today + timedelta(days=1))
        record_fee_followup_interaction(
            follow_up=fu_ok,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.PHONE,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Future promise",
            next_follow_up_date=today + timedelta(days=2),
            promised_payment_date=today + timedelta(days=3),
            promised_payment_amount=Decimal("500.00"),
        )
        self.assertEqual(count_missed_promise_followups(), 3)
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_FOLLOWUPS, "fu_class": "missed_promises", "page_size": "20"},
        )
        self.assertEqual(response.context["result_count"], 3)
        self.assertEqual(len(response.context["follow_ups"]), 3)

    def test_scenario_d_closure_requests_tab(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="12000.00",
            user=self.manager,
            student_name="Closure Student",
            mobile="9876503510",
        )
        fu = self._open_followup(adm)
        req = request_fee_followup_closure(
            follow_up=fu, actor=self.counsellor, reason="Student requested pause"
        )
        self.assertEqual(count_pending_closure_requests(), 1)
        self.client.force_login(self.manager)
        response = self.client.get(
            reverse("fee_dues_list"), {"tab": TAB_CLOSURE_REQUESTS}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result_count"], 1)
        html = response.content.decode()
        self.assertIn(fu.follow_up_number, html)
        self.assertIn("Approve", html)
        self.assertIn("Reject", html)
        # Self-approval button not shown to the requester.
        self.client.force_login(self.counsellor)
        response2 = self.client.get(
            reverse("fee_dues_list"), {"tab": TAB_CLOSURE_REQUESTS}
        )
        html2 = response2.content.decode()
        self.assertIn("Withdraw", html2)
        self.assertNotIn(">Approve<", html2.replace(" ", ""))
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

    def test_scenario_e_reopened_reviews_tab(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.manager,
            student_name="Reopen Student",
            mobile="9876503511",
        )
        fu = self._open_followup(adm)
        pay = self._pay(adm, "10000.00", key="b35-reopen-full")
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        reverse_payment(
            payment=pay,
            user=self.director,
            reason="B35 reopen test reversal",
        )
        self.assertGreaterEqual(count_pending_reopened_reviews(), 1)
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("fee_dues_list"), {"tab": TAB_REOPENED_REVIEWS}
        )
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.context["result_count"], 1)
        self.assertContains(response, "Resolve")
        self.assertContains(response, adm.admission_number)

    def test_scenario_g_permission_isolation_summary(self):
        self.client.force_login(self.receptionist)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(response.status_code, 200)
        keys = {c["key"] for c in response.context["primary_summary_cards"]}
        self.assertIn("outstanding", keys)
        self.assertNotIn("active_followups", keys)
        tab_ids = {t["id"] for t in response.context["workspace_tabs"] if t["allowed"]}
        self.assertIn(TAB_OUTSTANDING, tab_ids)
        self.assertNotIn(TAB_FOLLOWUPS, tab_ids)

    def test_scenario_h_closed_filter_history(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="7000.00",
            user=self.manager,
            student_name="Closed Hist",
            mobile="9876503512",
        )
        fu = self._open_followup(adm)
        req = request_fee_followup_closure(
            follow_up=fu, actor=self.counsellor, reason="Manual close history"
        )
        closed = approve_fee_followup_closure(closure_request=req, actor=self.manager)
        self.assertEqual(closed.status, FeeFollowUpStatus.CLOSED)
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_FOLLOWUPS, "fu_class": "closed"},
        )
        self.assertEqual(response.status_code, 200)
        numbers = [row.follow_up_number for row in response.context["follow_ups"]]
        self.assertIn(closed.follow_up_number, numbers)
        html = response.content.decode()
        self.assertIn("View", html)
        self.assertNotIn("Record interaction", html)
        self.assertNotIn("Request closure", html)

    def test_get_immutability_no_lifecycle_change(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="6000.00",
            user=self.manager,
            student_name="Immutable",
            mobile="9876503513",
        )
        fu = self._open_followup(adm)
        before = count_active_followups()
        self.client.force_login(self.admin)
        for tab in (
            TAB_OUTSTANDING,
            TAB_INSTALLMENTS,
            TAB_FOLLOWUPS,
            TAB_CLOSURE_REQUESTS,
            TAB_REOPENED_REVIEWS,
        ):
            response = self.client.get(reverse("fee_dues_list"), {"tab": tab})
            self.assertEqual(response.status_code, 200)
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(count_active_followups(), before)

    def test_search_fup_and_admission(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="4000.00",
            user=self.manager,
            student_name="Searchable Name",
            mobile="9876503514",
        )
        fu = self._open_followup(adm)
        self.client.force_login(self.admin)
        for query in (fu.follow_up_number, adm.admission_number, "Searchable", "9876503514"):
            response = self.client.get(
                reverse("fee_dues_list"),
                {"tab": TAB_FOLLOWUPS, "q": query},
            )
            self.assertEqual(response.status_code, 200)
            self.assertGreaterEqual(response.context["result_count"], 1)

    def test_pagination_default_twenty(self):
        today = business_today()
        for i in range(22):
            adm = make_admission(
                course=self.course,
                agreed_fee="3000.00",
                user=self.manager,
                student_name=f"Page Student {i}",
                mobile=f"98765037{i:02d}",
            )
            self._open_followup(adm, next_date=today + timedelta(days=1))
        self.client.force_login(self.admin)
        page1 = self.client.get(
            reverse("fee_dues_list"), {"tab": TAB_FOLLOWUPS, "page_size": "20"}
        )
        self.assertEqual(len(page1.context["follow_ups"]), 20)
        self.assertEqual(page1.context["page_obj"].paginator.count, 22)
        page2 = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_FOLLOWUPS, "page_size": "20", "page": "2"},
        )
        self.assertEqual(len(page2.context["follow_ups"]), 2)

    def test_workspace_url_helper(self):
        url = workspace_url(TAB_FOLLOWUPS, fu_class="overdue", my_followups=True)
        self.assertIn("tab=followups", url)
        self.assertIn("fu_class=overdue", url)
        self.assertIn("my_followups=1", url)

    def test_installments_tab_preserves_due_category(self):
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_INSTALLMENTS, "due_category": "overdue"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["workspace_tab"], TAB_INSTALLMENTS)
        self.assertEqual(response.context["due_category"], "overdue")
        self.assertTrue(response.context["show_due_category_nav"])
