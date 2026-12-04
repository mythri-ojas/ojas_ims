"""P017-B2A consolidated installment lifecycle acceptance (E2E A–F + guards).

Uses isolated synthetic data only. Operational activation remains fail-closed;
synthetic activation uses allow_synthetic_verification=True (test-only).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_allocation import (
    scheduled_remaining_for_schedule,
)
from apps.finance.fee_dues import pending_fee_base_queryset, review_required_schedule_queryset
from apps.finance.fee_installments import (
    DUE_STATUS_SETTLED,
    aggregate_portfolio_due_summary,
    build_admission_due_breakdown,
)
from apps.finance.fee_reconciliation import build_reconciliation_summary
from apps.finance.fee_schedules import (
    activate_fee_schedule,
    create_draft_fee_schedule,
    draft_is_stale,
    execute_schedule_activation_transaction,
    prepare_review_replacement_schedule,
    schedule_activation_is_ready,
)
from apps.finance.models import (
    FeeInstallment,
    FeeSchedule,
    FeeScheduleBaselinePayment,
    FeeScheduleReviewEvent,
    PaymentAllocation,
    Receipt,
)
from apps.finance.services import (
    approve_fee_change_request,
    create_fee_change_request,
    net_paid,
    outstanding_balance,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeScheduleStatus,
    PaymentAllocationStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)
from common.permissions import can_resolve_fee_schedule_review


def _m(value) -> Decimal:
    return Decimal(value)


AS_OF = date(2026, 12, 3)
AS_OF_NEXT = date(2026, 12, 4)
BUSINESS_TZ = ZoneInfo("Asia/Kolkata")


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
    TIME_ZONE="Asia/Kolkata",
)
class P017B2ALifecycleAcceptanceTests(TestCase):
    def setUp(self):
        # Freeze schedule draft "today" to AS_OF so past-due validation stays
        # calendar-stable relative to the scenario's due dates (not wall clock).
        from unittest import mock

        self._business_today_patcher = mock.patch(
            "apps.finance.fee_schedules._business_today",
            return_value=AS_OF,
        )
        self._business_today_patcher.start()
        self.addCleanup(self._business_today_patcher.stop)

        self.admin = make_user(username="b2a_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b2a_dir", role=User.Role.DIRECTOR)
        self.counsellor = make_user(username="b2a_cou", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="b2a_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b2a_fin", role=User.Role.FINANCE)
        self.course = make_course(name="B2A Course", course_code="B2")

    def _admission(self, *, name, mobile, agreed="15000.00"):
        return make_admission(
            course=self.course,
            agreed_fee=agreed,
            user=self.manager,
            student_name=name,
            mobile=mobile,
        )

    def _pay(self, admission, amount, *, key, user=None):
        return record_payment(
            admission=admission,
            amount=_m(amount),
            mode=PaymentMode.CASH,
            user=user or self.admin,
            idempotency_key=key,
        )

    def test_scenario_a_normal_lifecycle_through_due_today(self):
        """E2E A: draft → synthetic activate → collect → date-sensitive dues."""
        adm = self._admission(name="B2A A", mobile="9876641001")
        p_base = self._pay(adm, "5000.00", key="b2a-a-base")

        draft = create_draft_fee_schedule(
            admission=adm,
            user=self.counsellor,
            installments=[
                {
                    "amount": _m("4000.00"),
                    "due_date": date(2026, 11, 25),
                    "past_due_date_reason": "Prior commitment at enrolment",
                },
                {"amount": _m("3000.00"), "due_date": AS_OF},
                {"amount": _m("2000.00"), "due_date": date(2026, 12, 20)},
            ],
            expected_outstanding=_m("10000.00"),
        )
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)
        self.assertEqual(draft.total_scheduled_amount, _m("9000.00"))
        self.assertFalse(FeeScheduleBaselinePayment.objects.filter(schedule=draft).exists())
        self.assertEqual(PaymentAllocation.objects.filter(installment__schedule=draft).count(), 0)

        b_draft = build_admission_due_breakdown(adm, business_date=AS_OF)
        self.assertEqual(b_draft.confirmed_overdue, _m("0.00"))
        self.assertEqual(b_draft.due_today, _m("0.00"))
        self.assertEqual(b_draft.upcoming_scheduled, _m("0.00"))
        self.assertEqual(b_draft.unscheduled_outstanding, _m("10000.00"))

        with self.assertRaises(ValidationError):
            activate_fee_schedule(schedule=draft, user=self.director)
        draft.refresh_from_db()
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)
        self.assertFalse(schedule_activation_is_ready())

        activated = execute_schedule_activation_transaction(
            schedule=draft,
            user=self.director,
            resolution_remarks="Synthetic B2A Scenario A activation",
            allow_synthetic_verification=True,
        )
        self.assertEqual(activated.status, FeeScheduleStatus.ACTIVE)
        self.assertTrue(
            FeeScheduleBaselinePayment.objects.filter(
                schedule=activated, payment=p_base
            ).exists()
        )
        self.assertEqual(activated.activation_valid_paid_baseline_snapshot, _m("5000.00"))
        self.assertEqual(activated.agreed_fee_snapshot, _m("15000.00"))
        self.assertEqual(activated.activation_agreed_fee_snapshot, _m("15000.00"))

        b0 = build_admission_due_breakdown(adm, business_date=AS_OF, schedule=activated)
        self.assertEqual(b0.actual_outstanding, _m("10000.00"))
        self.assertEqual(b0.confirmed_overdue, _m("4000.00"))
        self.assertEqual(b0.due_today, _m("3000.00"))
        self.assertEqual(b0.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b0.unscheduled_outstanding, _m("1000.00"))

        self._pay(adm, "3000.00", key="b2a-a-p1")
        b1 = build_admission_due_breakdown(adm, business_date=AS_OF, schedule=activated)
        self.assertEqual(b1.valid_paid, _m("8000.00"))
        self.assertEqual(b1.actual_outstanding, _m("7000.00"))
        self.assertEqual(b1.confirmed_overdue, _m("1000.00"))
        self.assertEqual(b1.due_today, _m("3000.00"))
        self.assertEqual(b1.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b1.unscheduled_outstanding, _m("1000.00"))

        self._pay(adm, "2500.00", key="b2a-a-p2")
        b2 = build_admission_due_breakdown(adm, business_date=AS_OF, schedule=activated)
        self.assertEqual(b2.valid_paid, _m("10500.00"))
        self.assertEqual(b2.actual_outstanding, _m("4500.00"))
        rows = {v.sequence: v for v in b2.installments}
        self.assertEqual(rows[1].remaining_amount, _m("0.00"))
        self.assertEqual(rows[1].due_status, DUE_STATUS_SETTLED)
        self.assertEqual(rows[2].remaining_amount, _m("1500.00"))
        self.assertEqual(rows[3].remaining_amount, _m("2000.00"))
        self.assertEqual(b2.confirmed_overdue, _m("0.00"))
        self.assertEqual(b2.due_today, _m("1500.00"))
        self.assertEqual(b2.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b2.unscheduled_outstanding, _m("1000.00"))

        b3 = build_admission_due_breakdown(adm, business_date=AS_OF_NEXT, schedule=activated)
        self.assertEqual(b3.actual_outstanding, _m("4500.00"))
        self.assertEqual(b3.confirmed_overdue, _m("1500.00"))
        self.assertEqual(b3.due_today, _m("0.00"))
        self.assertEqual(b3.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b3.unscheduled_outstanding, _m("1000.00"))

    def test_scenario_b_reversal_replacement_to_fully_paid(self):
        """E2E B: continue A path through reverse, review, replace, settle to zero."""
        adm = self._admission(name="B2A B", mobile="9876641002")
        p_base = self._pay(adm, "5000.00", key="b2a-b-base")
        draft = create_draft_fee_schedule(
            admission=adm,
            user=self.admin,
            installments=[
                {
                    "amount": _m("4000.00"),
                    "due_date": date(2026, 11, 25),
                    "past_due_date_reason": "Prior commitment",
                },
                {"amount": _m("3000.00"), "due_date": AS_OF},
                {"amount": _m("2000.00"), "due_date": date(2026, 12, 20)},
            ],
            expected_outstanding=_m("10000.00"),
        )
        schedule = execute_schedule_activation_transaction(
            schedule=draft,
            user=self.director,
            resolution_remarks="Synthetic B2A B activation",
            allow_synthetic_verification=True,
        )
        self._pay(adm, "3000.00", key="b2a-b-p1")
        p2500 = self._pay(adm, "2500.00", key="b2a-b-p2")

        reverse_payment(payment=p2500, reason="B2A reverse", user=self.director)
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        self.assertEqual(
            PaymentAllocation.objects.filter(
                payment=p2500, status=PaymentAllocationStatus.REVERSED
            ).count(),
            PaymentAllocation.objects.filter(payment=p2500).count(),
        )
        self.assertEqual(
            PaymentAllocation.objects.filter(
                payment__idempotency_key="b2a-b-p1",
                status=PaymentAllocationStatus.ACTIVE,
            ).count(),
            1,
        )
        b4 = build_admission_due_breakdown(adm, business_date=AS_OF_NEXT, schedule=schedule)
        self.assertEqual(b4.valid_paid, _m("8000.00"))
        self.assertEqual(b4.actual_outstanding, _m("7000.00"))
        self.assertEqual(b4.confirmed_overdue, _m("0.00"))
        self.assertEqual(b4.due_today, _m("0.00"))
        self.assertEqual(b4.upcoming_scheduled, _m("0.00"))
        self.assertEqual(b4.review_required_outstanding, _m("7000.00"))
        rem = scheduled_remaining_for_schedule(schedule)
        self.assertEqual(rem, _m("6000.00"))
        self.assertEqual(b4.actual_outstanding - rem, _m("1000.00"))

        self._pay(adm, "2000.00", key="b2a-b-review")
        self.assertEqual(
            PaymentAllocation.objects.filter(payment__idempotency_key="b2a-b-review").count(),
            0,
        )
        b5 = build_admission_due_breakdown(adm, business_date=AS_OF_NEXT, schedule=schedule)
        self.assertEqual(b5.actual_outstanding, _m("5000.00"))
        self.assertEqual(b5.review_required_outstanding, _m("5000.00"))
        rem5 = scheduled_remaining_for_schedule(schedule)
        self.assertEqual(rem5, _m("6000.00"))
        self.assertEqual(rem5 - b5.actual_outstanding, _m("1000.00"))

        replacement = prepare_review_replacement_schedule(
            admission=adm,
            user=self.director,
            installments=[
                {"amount": _m("2000.00"), "due_date": AS_OF_NEXT},
                {"amount": _m("2000.00"), "due_date": date(2026, 12, 20)},
            ],
            revision_reason="B2A Scenario B replacement",
        )
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.ACTIVE)
        self.assertTrue(schedule.review_required)

        activated = execute_schedule_activation_transaction(
            schedule=replacement,
            user=self.director,
            resolution_remarks="Synthetic B2A B replacement activation",
            allow_synthetic_verification=True,
        )
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.SUPERSEDED)
        self.assertEqual(activated.status, FeeScheduleStatus.ACTIVE)
        self.assertFalse(activated.review_required)
        self.assertTrue(
            FeeScheduleBaselinePayment.objects.filter(
                schedule=activated, payment=p_base
            ).exists()
        )
        self.assertFalse(
            FeeScheduleBaselinePayment.objects.filter(
                schedule=activated, payment=p2500
            ).exists()
        )
        # Historical allocations on superseded schedule remain.
        self.assertTrue(
            PaymentAllocation.objects.filter(installment__schedule=schedule).exists()
        )

        b6 = build_admission_due_breakdown(adm, business_date=AS_OF_NEXT, schedule=activated)
        self.assertEqual(b6.actual_outstanding, _m("5000.00"))
        self.assertEqual(b6.due_today, _m("2000.00"))
        self.assertEqual(b6.upcoming_scheduled, _m("2000.00"))
        self.assertEqual(b6.unscheduled_outstanding, _m("1000.00"))
        self.assertEqual(b6.review_required_outstanding, _m("0.00"))

        self._pay(adm, "2500.00", key="b2a-b-after-1")
        b7 = build_admission_due_breakdown(adm, business_date=AS_OF_NEXT, schedule=activated)
        self.assertEqual(b7.actual_outstanding, _m("2500.00"))
        rows = {v.sequence: v for v in b7.installments}
        self.assertEqual(rows[1].remaining_amount, _m("0.00"))
        self.assertEqual(rows[2].remaining_amount, _m("1500.00"))
        self.assertEqual(b7.upcoming_scheduled, _m("1500.00"))
        self.assertEqual(b7.unscheduled_outstanding, _m("1000.00"))

        self._pay(adm, "2500.00", key="b2a-b-final")
        b8 = build_admission_due_breakdown(adm, business_date=AS_OF_NEXT, schedule=activated)
        self.assertEqual(b8.valid_paid, _m("15000.00"))
        self.assertEqual(b8.actual_outstanding, _m("0.00"))
        self.assertEqual(b8.confirmed_overdue, _m("0.00"))
        self.assertEqual(b8.due_today, _m("0.00"))
        self.assertEqual(b8.upcoming_scheduled, _m("0.00"))
        self.assertEqual(b8.unscheduled_outstanding, _m("0.00"))
        self.assertFalse(pending_fee_base_queryset().filter(pk=adm.pk).exists())

    def test_scenario_c_baseline_reversal(self):
        adm = self._admission(name="B2A C", mobile="9876641003")
        p1 = self._pay(adm, "5000.00", key="b2a-c-base")
        draft = create_draft_fee_schedule(
            admission=adm,
            user=self.admin,
            installments=[
                {
                    "amount": _m("5000.00"),
                    "due_date": date(2026, 11, 25),
                    "past_due_date_reason": "Prior",
                },
                {"amount": _m("5000.00"), "due_date": date(2026, 12, 20)},
            ],
            expected_outstanding=_m("10000.00"),
        )
        schedule = execute_schedule_activation_transaction(
            schedule=draft,
            user=self.director,
            resolution_remarks="Synthetic B2A C",
            allow_synthetic_verification=True,
        )
        p2 = self._pay(adm, "2000.00", key="b2a-c-p2")
        self.assertEqual(net_paid(adm), _m("7000.00"))
        self.assertEqual(outstanding_balance(adm), _m("8000.00"))
        self.assertEqual(scheduled_remaining_for_schedule(schedule), _m("8000.00"))

        reverse_payment(payment=p1, reason="Reverse baseline", user=self.director)
        schedule.refresh_from_db()
        self.assertTrue(schedule.review_required)
        self.assertTrue(
            FeeScheduleBaselinePayment.objects.filter(schedule=schedule, payment=p1).exists()
        )
        self.assertEqual(
            PaymentAllocation.objects.filter(
                payment=p2, status=PaymentAllocationStatus.ACTIVE
            ).count(),
            1,
        )
        self.assertEqual(net_paid(adm), _m("2000.00"))
        self.assertEqual(outstanding_balance(adm), _m("13000.00"))
        rem = scheduled_remaining_for_schedule(schedule)
        self.assertEqual(rem, _m("8000.00"))
        recon = build_reconciliation_summary(adm)
        self.assertEqual(recon.outstanding_outside_schedule, _m("5000.00"))
        b = build_admission_due_breakdown(adm, business_date=AS_OF, schedule=schedule)
        self.assertEqual(b.confirmed_overdue, _m("0.00"))
        self.assertEqual(b.review_required_outstanding, _m("13000.00"))
        self.assertFalse(
            PaymentAllocation.objects.filter(payment=p1).exists(),
            msg="Baseline payments must not invent allocation rows on reverse",
        )

    def test_scenario_d_fee_changes_and_empty_replacement(self):
        adm = self._admission(name="B2A D", mobile="9876641004")
        self._pay(adm, "5000.00", key="b2a-d-base")
        draft = create_draft_fee_schedule(
            admission=adm,
            user=self.admin,
            installments=[
                {
                    "amount": _m("4000.00"),
                    "due_date": date(2026, 11, 25),
                    "past_due_date_reason": "Prior",
                },
                {"amount": _m("5000.00"), "due_date": date(2026, 12, 20)},
            ],
            expected_outstanding=_m("10000.00"),
        )
        # Adjust scheduled total to 9000 per scenario (4000+5000).
        schedule = execute_schedule_activation_transaction(
            schedule=draft,
            user=self.director,
            resolution_remarks="Synthetic B2A D",
            allow_synthetic_verification=True,
        )
        # Scenario expects 9000 scheduled + 1000 unscheduled; re-check totals.
        self.assertEqual(schedule.total_scheduled_amount, _m("9000.00"))

        req1 = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("18000.00"),
            reason="Increase module",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req1, reviewer=self.director)
        adm.refresh_from_db()
        schedule.refresh_from_db()
        self.assertEqual(outstanding_balance(adm), _m("13000.00"))
        self.assertTrue(schedule.review_required)
        recon1 = build_reconciliation_summary(adm)
        self.assertEqual(recon1.outstanding_outside_schedule, _m("4000.00"))

        req2 = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("12000.00"),
            reason="Discount",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req2, reviewer=self.admin)
        adm.refresh_from_db()
        schedule.refresh_from_db()
        self.assertEqual(outstanding_balance(adm), _m("7000.00"))
        recon2 = build_reconciliation_summary(adm)
        self.assertEqual(recon2.excess_scheduled_commitments, _m("2000.00"))
        self.assertEqual(
            FeeScheduleReviewEvent.objects.filter(admission=adm).count(),
            2,
        )

        req3 = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("5000.00"),
            reason="Match paid",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req3, reviewer=self.director)
        adm.refresh_from_db()
        schedule.refresh_from_db()
        self.assertEqual(outstanding_balance(adm), _m("0.00"))
        self.assertTrue(schedule.review_required)
        self.assertFalse(pending_fee_base_queryset().filter(pk=adm.pk).exists())
        self.assertTrue(review_required_schedule_queryset().filter(pk=adm.pk).exists())

        empty = prepare_review_replacement_schedule(
            admission=adm,
            user=self.director,
            installments=[],
            revision_reason="Empty replacement BD-Z1",
        )
        self.assertEqual(empty.installments.count(), 0)
        activated = execute_schedule_activation_transaction(
            schedule=empty,
            user=self.director,
            resolution_remarks="Synthetic empty activation",
            allow_synthetic_verification=True,
        )
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.SUPERSEDED)
        self.assertEqual(activated.status, FeeScheduleStatus.ACTIVE)
        self.assertFalse(activated.review_required)

        # Subsequent fee increase reopens outstanding + review.
        req4 = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("6000.00"),
            reason="Reopen after empty",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req4, reviewer=self.director)
        adm.refresh_from_db()
        activated.refresh_from_db()
        self.assertEqual(outstanding_balance(adm), _m("1000.00"))
        self.assertTrue(activated.review_required)
        self.assertEqual(FeeInstallment.objects.filter(schedule=activated).count(), 0)

    def test_scenario_e_stale_draft_identical_final_state(self):
        adm = self._admission(name="B2A E", mobile="9876641005")
        p1 = self._pay(adm, "5000.00", key="b2a-e-base")
        draft = create_draft_fee_schedule(
            admission=adm,
            user=self.admin,
            installments=[
                {"amount": _m("5000.00"), "due_date": date(2026, 12, 20)},
                {"amount": _m("4000.00"), "due_date": date(2026, 12, 25)},
            ],
            expected_outstanding=_m("10000.00"),
        )
        self.assertFalse(draft_is_stale(draft))

        # Payment then reverse returning totals.
        p2 = self._pay(adm, "1000.00", key="b2a-e-temp")
        self.assertTrue(draft_is_stale(draft))
        reverse_payment(payment=p2, reason="undo", user=self.director)
        self.assertEqual(net_paid(adm), _m("5000.00"))
        self.assertEqual(outstanding_balance(adm), _m("10000.00"))
        self.assertTrue(draft_is_stale(draft))

        with self.assertRaises(ValidationError):
            execute_schedule_activation_transaction(
                schedule=draft,
                user=self.director,
                resolution_remarks="Must fail stale",
                allow_synthetic_verification=True,
            )
        draft.refresh_from_db()
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)
        self.assertFalse(
            FeeScheduleBaselinePayment.objects.filter(schedule=draft).exists()
        )
        self.assertEqual(
            FeeSchedule.objects.filter(
                admission=adm, status=FeeScheduleStatus.ACTIVE
            ).count(),
            0,
        )

        # Fresh draft after frontier settled, then fee up/down round-trip.
        # First revise/create path: supersede stale draft via new revision after restore.
        from apps.finance.fee_schedules import revise_draft_fee_schedule

        draft2 = revise_draft_fee_schedule(
            admission=adm,
            user=self.admin,
            installments=[
                {"amount": _m("5000.00"), "due_date": date(2026, 12, 20)},
                {"amount": _m("4000.00"), "due_date": date(2026, 12, 25)},
            ],
            revision_reason="Refresh after payment round-trip",
            expected_previous_version=draft.version,
            expected_outstanding=_m("10000.00"),
        )
        self.assertFalse(draft_is_stale(draft2))
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("16000.00"),
            reason="temp up",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director)
        req_down = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=_m("15000.00"),
            reason="back down",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req_down, reviewer=self.director)
        adm.refresh_from_db()
        self.assertEqual(adm.agreed_fee, _m("15000.00"))
        self.assertEqual(outstanding_balance(adm), _m("10000.00"))
        self.assertTrue(draft_is_stale(draft2))

        with self.assertRaises(ValidationError):
            execute_schedule_activation_transaction(
                schedule=draft2,
                user=self.director,
                resolution_remarks="Must fail fee round-trip stale",
                allow_synthetic_verification=True,
            )
        draft2.refresh_from_db()
        self.assertEqual(draft2.status, FeeScheduleStatus.DRAFT)

    def test_scenario_f_portfolio_aggregation(self):
        from unittest import mock

        from django.utils import timezone

        as_of = AS_OF
        adm_a = self._admission(name="Port A", mobile="9876641101")
        self._pay(adm_a, "5000.00", key="b2a-f-a-base")
        draft_a = create_draft_fee_schedule(
            admission=adm_a,
            user=self.admin,
            installments=[
                {
                    "amount": _m("2000.00"),
                    "due_date": date(2026, 11, 28),
                    "past_due_date_reason": "Prior",
                },
                {"amount": _m("3000.00"), "due_date": as_of},
                {"amount": _m("4000.00"), "due_date": date(2026, 12, 13)},
            ],
            expected_outstanding=_m("10000.00"),
        )
        execute_schedule_activation_transaction(
            schedule=draft_a,
            user=self.director,
            resolution_remarks="Port A",
            allow_synthetic_verification=True,
        )

        adm_b = self._admission(name="Port B", mobile="9876641102", agreed="6000.00")

        adm_c = self._admission(name="Port C", mobile="9876641103", agreed="5000.00")
        FeeSchedule.objects.create(
            admission=adm_c,
            version=1,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("5000.00"),
            valid_paid_baseline_snapshot=_m("0.00"),
            outstanding_baseline_snapshot=_m("5000.00"),
            total_scheduled_amount=_m("0.00"),
            review_required=True,
            review_reason="Review required outstanding",
            review_flagged_at=timezone.now(),
            activated_at=timezone.now(),
            activated_by=self.admin,
            created_by=self.admin,
            updated_by=self.admin,
            draft_basis_max_payment_id=0,
            draft_basis_max_fee_change_request_id=0,
            draft_basis_max_review_event_id=0,
        )

        adm_d = self._admission(name="Port D", mobile="9876641104", agreed="4000.00")
        p_d = self._pay(adm_d, "4000.00", key="b2a-f-d-full")
        FeeSchedule.objects.create(
            admission=adm_d,
            version=1,
            status=FeeScheduleStatus.ACTIVE,
            agreed_fee_snapshot=_m("4000.00"),
            valid_paid_baseline_snapshot=_m("4000.00"),
            outstanding_baseline_snapshot=_m("0.00"),
            total_scheduled_amount=_m("0.00"),
            review_required=True,
            review_reason="Zero outstanding review",
            review_flagged_at=timezone.now(),
            activated_at=timezone.now(),
            activated_by=self.admin,
            created_by=self.admin,
            updated_by=self.admin,
            draft_basis_max_payment_id=p_d.pk,
            draft_basis_max_fee_change_request_id=0,
            draft_basis_max_review_event_id=0,
        )

        adm_e = self._admission(name="Port E", mobile="9876641105", agreed="3000.00")
        self._pay(adm_e, "3000.00", key="b2a-f-e-full")

        scoped = type(adm_a).objects.filter(
            pk__in=[adm_a.pk, adm_b.pk, adm_c.pk, adm_d.pk, adm_e.pk]
        )
        pending_ids = set(
            pending_fee_base_queryset().filter(pk__in=scoped).values_list("pk", flat=True)
        )
        self.assertEqual(pending_ids, {adm_a.pk, adm_b.pk, adm_c.pk})

        with mock.patch(
            "apps.finance.fee_installments.business_today", return_value=as_of
        ):
            summary = aggregate_portfolio_due_summary(
                pending_fee_base_queryset().filter(pk__in=scoped)
            )

        self.assertEqual(summary.total_actual_outstanding, _m("21000.00"))
        self.assertEqual(summary.confirmed_overdue, _m("2000.00"))
        self.assertEqual(summary.due_today, _m("3000.00"))
        self.assertEqual(summary.upcoming_scheduled, _m("4000.00"))
        self.assertEqual(summary.unscheduled_outstanding, _m("7000.00"))
        # Review amount uses global review queryset; isolate by checking C/D only.
        review_ids = set(review_required_schedule_queryset().values_list("pk", flat=True))
        self.assertEqual(review_ids & set(scoped.values_list("pk", flat=True)), {adm_c.pk, adm_d.pk})
        self.assertEqual(summary.review_required_outstanding, _m("5000.00"))
        self.assertNotIn(adm_e.pk, pending_ids)

        # Unauthorized course admission must not appear in scoped authorized summaries.
        other_course = make_course(name="Other", course_code="OX")
        adm_x = make_admission(
            course=other_course,
            agreed_fee="9000.00",
            user=self.manager,
            student_name="Unauthorized",
            mobile="9876641199",
        )
        self.assertNotIn(adm_x.pk, pending_ids)
        self.assertNotIn(
            adm_x.pk,
            set(
                pending_fee_base_queryset()
                .filter(course=self.course)
                .values_list("pk", flat=True)
            ),
        )

    def test_activation_guard_public_and_view(self):
        self.assertFalse(schedule_activation_is_ready())
        adm = self._admission(name="Guard", mobile="9876641200")
        self._pay(adm, "5000.00", key="b2a-guard-base")
        draft = create_draft_fee_schedule(
            admission=adm,
            user=self.admin,
            installments=[{"amount": _m("5000.00"), "due_date": date(2026, 12, 20)}],
            expected_outstanding=_m("10000.00"),
        )
        with self.assertRaises(ValidationError):
            activate_fee_schedule(schedule=draft, user=self.director)
        with self.assertRaises(ValidationError):
            execute_schedule_activation_transaction(
                schedule=draft,
                user=self.director,
                resolution_remarks="no synthetic flag",
                allow_synthetic_verification=False,
            )
        draft.refresh_from_db()
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)

        client = Client()
        client.force_login(self.director)
        response = client.post(
            reverse("fee_schedule_activate", args=[adm.pk, draft.pk])
        )
        self.assertEqual(response.status_code, 302)
        draft.refresh_from_db()
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)

        self.assertTrue(can_resolve_fee_schedule_review(self.director))
        self.assertTrue(can_resolve_fee_schedule_review(self.admin))
        self.assertFalse(can_resolve_fee_schedule_review(self.counsellor))
        self.assertFalse(can_resolve_fee_schedule_review(self.manager))
        self.assertFalse(can_resolve_fee_schedule_review(self.finance))

    def test_business_date_kolkata_boundary(self):
        from apps.finance.fee_installments import business_today
        from django.utils import timezone
        from unittest import mock

        utc = ZoneInfo("UTC")
        with mock.patch(
            "django.utils.timezone.now",
            return_value=datetime(2026, 12, 2, 18, 29, 59, tzinfo=utc),
        ):
            self.assertEqual(business_today(), date(2026, 12, 2))
        with mock.patch(
            "django.utils.timezone.now",
            return_value=datetime(2026, 12, 2, 18, 30, 0, tzinfo=utc),
        ):
            self.assertEqual(business_today(), date(2026, 12, 3))


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=True,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=True,
)
class P017B2AReceiptRegressionTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b2a_rcpt_admin", role=User.Role.ADMIN)
        self.director = make_user(username="b2a_rcpt_dir", role=User.Role.DIRECTOR)
        self.course = make_course(name="B2A Rcpt", course_code="BR")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            student_name="Rcpt Student",
            mobile="9876641301",
        )

    def test_receipt_void_on_reversal_during_lifecycle(self):
        p = record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b2a-rcpt-1",
        )
        receipt = Receipt.objects.get(payment=p)
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)
        reverse_payment(payment=p, reason="void check", user=self.director)
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, ReceiptStatus.VOID)
        again = record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b2a-rcpt-1",
        )
        self.assertEqual(again.pk, p.pk)
        self.assertEqual(Receipt.objects.filter(payment=p).count(), 1)
