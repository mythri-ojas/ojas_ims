"""P017-B3.4 fee follow-up closure and reopen review UI tests."""

from datetime import date
from decimal import Decimal

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followup_interactions import get_current_payment_promise, latest_interaction_id
from apps.finance.fee_followups import (
    create_fee_followup,
    latest_assignment_history_id,
    latest_change_event_id,
)
from apps.finance.models import FeeFollowUpClosureRequest
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpPriority,
    FeeFollowUpStatus,
    PaymentMode,
)


def _m(v) -> Decimal:
    return Decimal(v)


def _closure_freshness_payload(follow_up):
    current_promise = get_current_payment_promise(follow_up)
    return {
        "expected_assignment_history_id": latest_assignment_history_id(follow_up) or "",
        "expected_change_event_id": latest_change_event_id(follow_up) or "",
        "expected_interaction_id": latest_interaction_id(follow_up) or "",
        "expected_current_promise_id": current_promise.pk if current_promise else "",
    }


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeFollowUpLifecycleViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.manager = make_user(username="b34v_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b34v_cou", role=User.Role.COUNSELLOR)
        self.other_counsellor = make_user(username="b34v_cou2", role=User.Role.COUNSELLOR)
        self.course = make_course(name="B34V Course", course_code="BV")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Lifecycle View Student",
            mobile="9876623499",
        )
        record_payment(
            admission=self.admission,
            amount=_m("10000.00"),
            mode=PaymentMode.CASH,
            user=self.manager,
            idempotency_key="b34v-pay-1",
        )
        self.follow_up = create_fee_followup(
            admission=self.admission,
            actor=self.manager,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 12),
        )

    def test_unauthorized_closure_request(self):
        url = reverse("fee_followup_closure_request", kwargs={"pk": self.follow_up.pk})
        self.client.force_login(self.other_counsellor)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_self_approval_blocked(self):
        request_url = reverse("fee_followup_closure_request", kwargs={"pk": self.follow_up.pk})
        self.client.force_login(self.manager)
        payload = {
            "reason": "Workload rebalance; closure requested by management.",
            "idempotency_key": "b34v-self-approval-req",
            **_closure_freshness_payload(self.follow_up),
        }
        response = self.client.post(request_url, payload)
        self.assertEqual(response.status_code, 302)
        pending = FeeFollowUpClosureRequest.objects.get(
            follow_up=self.follow_up,
            status=FeeFollowUpClosureRequestStatus.PENDING,
        )

        approve_url = reverse("fee_followup_closure_approve", kwargs={"pk": self.follow_up.pk})
        approve_payload = {
            "decision_reason": "",
            "expected_request_id": pending.pk,
            "shown_outstanding": "5000.00",
            **_closure_freshness_payload(self.follow_up),
        }
        response = self.client.post(approve_url, approve_payload, follow=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse("fee_followup_detail", kwargs={"pk": self.follow_up.pk}),
        )
        self.follow_up.refresh_from_db()
        self.assertEqual(self.follow_up.status, FeeFollowUpStatus.OPEN)

    def test_request_and_approve_flow(self):
        request_url = reverse("fee_followup_closure_request", kwargs={"pk": self.follow_up.pk})
        self.client.force_login(self.counsellor)
        self.client.post(
            request_url,
            {
                "reason": "Family confirmed offline payment plan outside IMS tracking.",
                "idempotency_key": "b34v-flow-req",
                **_closure_freshness_payload(self.follow_up),
            },
        )
        pending = FeeFollowUpClosureRequest.objects.get(
            follow_up=self.follow_up,
            status=FeeFollowUpClosureRequestStatus.PENDING,
        )

        approve_url = reverse("fee_followup_closure_approve", kwargs={"pk": self.follow_up.pk})
        self.client.force_login(self.manager)
        response = self.client.post(
            approve_url,
            {
                "decision_reason": "Approved with outstanding noted.",
                "expected_request_id": pending.pk,
                "shown_outstanding": "5000.00",
                **_closure_freshness_payload(self.follow_up),
            },
        )
        self.assertEqual(response.status_code, 302)
        self.follow_up.refresh_from_db()
        self.assertEqual(self.follow_up.status, FeeFollowUpStatus.CLOSED)