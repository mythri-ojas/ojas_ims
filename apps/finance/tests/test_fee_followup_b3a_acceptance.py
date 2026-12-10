"""P017-B3A consolidated acceptance: integrated E2E A–F and workspace integrity."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_dues_workspace import (
    TAB_CLOSURE_REQUESTS,
    TAB_FOLLOWUPS,
    TAB_OUTSTANDING,
    TAB_REOPENED_REVIEWS,
    count_active_followups,
    count_missed_promise_followups,
    count_pending_closure_requests,
    count_pending_reopened_reviews,
)
from apps.finance.fee_followup_interactions import (
    STATUS_MISSED,
    calculate_promise_fulfillment,
    get_current_payment_promise,
    record_fee_followup_interaction,
)
from apps.finance.fee_followup_lifecycle import (
    approve_fee_followup_closure,
    request_fee_followup_closure,
    resolve_reopened_outstanding_review_new_followup,
)
from apps.finance.fee_followups import business_today, create_fee_followup
from apps.finance.models import (
    FeeFollowUp,
    FeeFollowUpClosureRequest,
    FeeFollowUpPaymentPromise,
    FeeFollowUpReopenReview,
    FeeFollowUpSequence,
    Payment,
)
from apps.finance.services import outstanding_balance, record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPaymentPromiseLifecycle,
    FeeFollowUpPriority,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpStatus,
    PaymentMode,
    PaymentStatus,
)


class FeeFollowUpB3AAcceptanceTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b3a_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b3a_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b3a_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b3a_cou", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="b3a_fin", role=User.Role.FINANCE)
        self.receptionist = make_user(username="b3a_rec", role=User.Role.RECEPTIONIST)
        self.course = make_course(name="B3A Course", course_code="BA")

    def _pay(self, admission, amount, *, key, user=None):
        return record_payment(
            admission=admission,
            amount=amount,
            mode=PaymentMode.CASH,
            user=user or self.admin,
            idempotency_key=key,
            external_reference="",
        )

    def _fu(self, admission, *, assignee=None, next_date=None):
        return create_fee_followup(
            admission=admission,
            actor=self.manager,
            assigned_to=assignee or self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=next_date or business_today(),
            past_date_reason=(
                "B3A past date"
                if next_date is not None and next_date < business_today()
                else ""
            ),
        )

    def test_scenario_a_full_financial_lifecycle(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="B3A Full Lifecycle",
            mobile="9876509001",
        )
        self._pay(adm, "5000.00", key="b3a-a-init")
        self.assertEqual(outstanding_balance(adm), Decimal("10000.00"))

        fu = self._fu(adm)
        record_fee_followup_interaction(
            follow_up=fu,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.PHONE,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Promised six thousand",
            next_follow_up_date=business_today() + timedelta(days=3),
            promised_payment_date=business_today() + timedelta(days=2),
            promised_payment_amount=Decimal("6000.00"),
        )
        promise = get_current_payment_promise(fu)
        self.assertIsNotNone(promise)
        req = request_fee_followup_closure(
            follow_up=fu, actor=self.counsellor, reason="Pause while collecting"
        )
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

        pay_partial = self._pay(adm, "3000.00", key="b3a-a-partial")
        self.assertEqual(outstanding_balance(adm), Decimal("7000.00"))
        calc = calculate_promise_fulfillment(promise)
        self.assertEqual(calc["eligible_valid_paid"], Decimal("3000.00"))
        fu.refresh_from_db()
        req.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.PENDING)

        self._pay(adm, "7000.00", key="b3a-a-final")
        self.assertEqual(outstanding_balance(adm), Decimal("0.00"))
        fu.refresh_from_db()
        req.refresh_from_db()
        promise.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(req.status, FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT)
        self.assertEqual(
            promise.lifecycle_status,
            FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE,
        )
        self.assertEqual(fu.agreed_fee_at_closure, Decimal("15000.00"))
        self.assertEqual(fu.valid_paid_at_closure, Decimal("15000.00"))
        self.assertEqual(fu.outstanding_at_closure, Decimal("0.00"))
        self.assertTrue(fu.closure_source_event_identity.startswith("PAY:"))
        self.assertIsNotNone(fu.closure_financial_actor_id)

        reverse_payment(
            payment=pay_partial,
            user=self.director,
            reason="B3A scenario A reverse partial",
        )
        self.assertEqual(outstanding_balance(adm), Decimal("3000.00"))
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(fu.outstanding_at_closure, Decimal("0.00"))
        review = FeeFollowUpReopenReview.objects.get(
            admission=adm, status=FeeFollowUpReopenReviewStatus.PENDING
        )
        self.assertEqual(review.outstanding_after_snapshot, Decimal("3000.00"))

        resolved, new_fu = resolve_reopened_outstanding_review_new_followup(
            review=review,
            actor=self.manager,
            resolution_reason="Create replacement follow-up after reversal",
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=business_today() + timedelta(days=1),
        )
        self.assertEqual(resolved.status, FeeFollowUpReopenReviewStatus.RESOLVED)
        self.assertNotEqual(new_fu.follow_up_number, fu.follow_up_number)

        self._pay(adm, "3000.00", key="b3a-a-settle2")
        self.assertEqual(outstanding_balance(adm), Decimal("0.00"))
        new_fu.refresh_from_db()
        self.assertEqual(new_fu.status, FeeFollowUpStatus.CLOSED)
        fu.refresh_from_db()
        self.assertEqual(fu.outstanding_at_closure, Decimal("0.00"))
        self.assertEqual(
            FeeFollowUp.objects.filter(admission=adm).count(),
            2,
        )

        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(response.status_code, 200)
        cards = {c["key"]: c for c in response.context["primary_summary_cards"]}
        self.assertIn("outstanding", cards)
        self.assertIn("pending_reopened", cards)

    def test_scenario_b_manual_closure_with_outstanding(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="12000.00",
            user=self.manager,
            student_name="B3A Manual Close",
            mobile="9876509002",
        )
        self._pay(adm, "2000.00", key="b3a-b-pay")
        fu = self._fu(adm)
        record_fee_followup_interaction(
            follow_up=fu,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.WHATSAPP,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Promise before manual close",
            next_follow_up_date=business_today() + timedelta(days=2),
            promised_payment_date=business_today() + timedelta(days=1),
            promised_payment_amount=Decimal("2000.00"),
        )
        req = request_fee_followup_closure(
            follow_up=fu, actor=self.counsellor, reason="Student hardship pause"
        )
        closed = approve_fee_followup_closure(closure_request=req, actor=self.manager)
        self.assertEqual(closed.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(outstanding_balance(adm), Decimal("10000.00"))
        self.assertEqual(closed.outstanding_at_closure, Decimal("10000.00"))
        promise = FeeFollowUpPaymentPromise.objects.get(follow_up=closed)
        self.assertEqual(
            promise.lifecycle_status,
            FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE,
        )
        self.client.force_login(self.admin)
        closed_list = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_FOLLOWUPS, "fu_class": "closed"},
        )
        numbers = [r.follow_up_number for r in closed_list.context["follow_ups"]]
        self.assertIn(closed.follow_up_number, numbers)
        outstanding = self.client.get(reverse("fee_dues_list"))
        adm_numbers = [a.admission_number for a in outstanding.context["admissions"]]
        self.assertIn(adm.admission_number, adm_numbers)
        replacement = self._fu(adm, next_date=business_today() + timedelta(days=1))
        self.assertNotEqual(replacement.follow_up_number, closed.follow_up_number)

    def test_scenario_d_missed_promise_exact_filter_and_get_immutability(self):
        today = business_today()
        adm = make_admission(
            course=self.course,
            agreed_fee="9000.00",
            user=self.manager,
            student_name="B3A Missed",
            mobile="9876509003",
        )
        fu = self._fu(adm, next_date=today + timedelta(days=1))
        record_fee_followup_interaction(
            follow_up=fu,
            actor=self.counsellor,
            contact_method=FeeFollowUpContactMethod.PHONE,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            remarks="Will miss",
            next_follow_up_date=today + timedelta(days=2),
            promised_payment_date=today - timedelta(days=1),
            past_promised_date_reason="Backdated for missed",
            promised_payment_amount=Decimal("1000.00"),
        )
        promise = get_current_payment_promise(fu)
        self.assertEqual(
            calculate_promise_fulfillment(promise)["status_label"], STATUS_MISSED
        )
        self.assertEqual(count_missed_promise_followups(), 1)

        before = {
            "fu": FeeFollowUp.objects.count(),
            "promise": FeeFollowUpPaymentPromise.objects.count(),
            "payment": Payment.objects.count(),
            "seq": FeeFollowUpSequence.objects.count(),
            "closure": FeeFollowUpClosureRequest.objects.count(),
            "reopen": FeeFollowUpReopenReview.objects.count(),
        }
        self.client.force_login(self.admin)
        for tab in (
            TAB_OUTSTANDING,
            TAB_FOLLOWUPS,
            TAB_CLOSURE_REQUESTS,
            TAB_REOPENED_REVIEWS,
        ):
            response = self.client.get(
                reverse("fee_dues_list"),
                {"tab": tab, "fu_class": "missed_promises"}
                if tab == TAB_FOLLOWUPS
                else {"tab": tab},
            )
            self.assertEqual(response.status_code, 200)
        after = {
            "fu": FeeFollowUp.objects.count(),
            "promise": FeeFollowUpPaymentPromise.objects.count(),
            "payment": Payment.objects.count(),
            "seq": FeeFollowUpSequence.objects.count(),
            "closure": FeeFollowUpClosureRequest.objects.count(),
            "reopen": FeeFollowUpReopenReview.objects.count(),
        }
        self.assertEqual(before, after)
        missed_page = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_FOLLOWUPS, "fu_class": "missed_promises"},
        )
        self.assertEqual(missed_page.context["result_count"], 1)

    def test_scenario_e_multi_role_and_unauthorized_tabs(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="5000.00",
            user=self.manager,
            student_name="B3A Roles",
            mobile="9876509004",
        )
        fu = self._fu(adm, assignee=self.counsellor)
        self.client.force_login(self.receptionist)
        denied = self.client.get(
            reverse("fee_dues_list"), {"tab": TAB_FOLLOWUPS}, follow=False
        )
        self.assertEqual(denied.status_code, 302)
        self.assertIn("tab=outstanding", denied["Location"])

        self.client.force_login(self.counsellor)
        mine = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_FOLLOWUPS, "my_followups": "1"},
        )
        numbers = [r.follow_up_number for r in mine.context["follow_ups"]]
        self.assertIn(fu.follow_up_number, numbers)

        self.client.logout()
        unauth = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(unauth.status_code, 302)

    def test_scenario_f_workspace_tabs_responsive_markup(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="3500.00",
            user=self.manager,
            student_name="B3A Responsive",
            mobile="9876509006",
        )
        self._fu(adm)
        self.client.force_login(self.admin)
        for tab in (
            TAB_OUTSTANDING,
            "installments",
            TAB_FOLLOWUPS,
            TAB_CLOSURE_REQUESTS,
            TAB_REOPENED_REVIEWS,
        ):
            response = self.client.get(reverse("fee_dues_list"), {"tab": tab})
            self.assertEqual(response.status_code, 200)
            html = response.content.decode()
            self.assertIn("ojas-workspace-tablist", html)
            self.assertIn('aria-label="Fee Dues workspace tabs"', html)
        outstanding_html = self.client.get(
            reverse("fee_dues_list"), {"tab": TAB_OUTSTANDING}
        ).content.decode()
        followups_html = self.client.get(
            reverse("fee_dues_list"), {"tab": TAB_FOLLOWUPS}
        ).content.decode()
        self.assertIn("ojas-student-card", outstanding_html)
        self.assertIn("ojas-student-card", followups_html)

    def test_summary_metric_consistency_active_and_reopen(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="4000.00",
            user=self.manager,
            student_name="B3A Metrics",
            mobile="9876509005",
        )
        self._fu(adm)
        self.assertEqual(count_active_followups(), 1)
        self.assertEqual(count_pending_closure_requests(), 0)
        self.assertEqual(count_pending_reopened_reviews(), 0)
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        cards = {c["key"]: c for c in response.context["primary_summary_cards"]}
        self.assertEqual(cards["active_followups"]["value"], 1)
        active = self.client.get(
            reverse("fee_dues_list"),
            {"tab": TAB_FOLLOWUPS, "fu_class": "active"},
        )
        self.assertEqual(active.context["result_count"], 1)
