"""P017-B3.1 fee follow-up database foundation acceptance (A–BR core)."""

from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_schedules import schedule_activation_is_ready
from apps.finance.models import (
    FeeFollowUp,
    FeeFollowUpAssignmentHistory,
    FeeFollowUpClosureRequest,
    FeeFollowUpInteraction,
    FeeFollowUpReopenReview,
    FeeFollowUpSequence,
    Payment,
    PaymentAllocation,
    Receipt,
)
from apps.finance.services import net_paid, outstanding_balance, record_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpClosureType,
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPriority,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpReopenTriggerType,
    FeeFollowUpStatus,
    PaymentMode,
)
from common.permissions import (
    can_assign_fee_followup,
    can_create_fee_followup,
    can_decide_fee_followup_closure,
    can_manage_fee_followup_reopen_review,
    can_view_fee_followups,
)


def _m(v) -> Decimal:
    return Decimal(v)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeFollowUpFoundationTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="fup_admin", role=User.Role.ADMIN)
        self.director = make_user(username="fup_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="fup_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="fup_cou", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="fup_fin", role=User.Role.FINANCE)
        self.receptionist = make_user(username="fup_rec", role=User.Role.RECEPTIONIST)
        self.course = make_course(name="FUP Course", course_code="FU")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="FUP Student",
            mobile="9876671001",
        )
        self.payment = record_payment(
            admission=self.admission,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="fup-base-pay",
        )

    def _open_follow_up(self, *, number="FUP-2026-0001", admission=None, assignee=None, **extra):
        defaults = dict(
            follow_up_number=number,
            admission=admission or self.admission,
            assigned_to=assignee or self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            status=FeeFollowUpStatus.OPEN,
            next_follow_up_date=date(2026, 12, 5),
            created_by=self.manager,
            updated_by=self.manager,
        )
        defaults.update(extra)
        obj = FeeFollowUp(**defaults)
        obj.full_clean()
        obj.save()
        return obj

    def _closed_follow_up(self, *, number, admission=None, manual=True):
        kwargs = dict(
            follow_up_number=number,
            admission=admission or self.admission,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            status=FeeFollowUpStatus.CLOSED,
            next_follow_up_date=date(2026, 11, 1),
            created_by=self.manager,
            closed_at=timezone.now(),
            closure_reason="Synthetic closed history",
        )
        if manual:
            kwargs["closure_type"] = FeeFollowUpClosureType.MANUAL_APPROVED
            kwargs["closed_by"] = self.director
        else:
            kwargs["closure_type"] = FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT
            kwargs["closed_by"] = None
        obj = FeeFollowUp(**kwargs)
        obj.full_clean()
        obj.save()
        return obj

    # --- A–L lifecycle / uniqueness ---

    def test_a_valid_open_follow_up(self):
        fu = self._open_follow_up()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(fu.assigned_to_id, self.counsellor.pk)

    def test_b_missing_owner_rejected(self):
        fu = FeeFollowUp(
            follow_up_number="FUP-2026-0099",
            admission=self.admission,
            assigned_to=None,
            priority=FeeFollowUpPriority.LOW,
            status=FeeFollowUpStatus.OPEN,
            next_follow_up_date=date(2026, 12, 5),
            created_by=self.manager,
        )
        with self.assertRaises(ValidationError):
            fu.full_clean()

    def test_c_invalid_priority_rejected(self):
        fu = FeeFollowUp(
            follow_up_number="FUP-2026-0098",
            admission=self.admission,
            assigned_to=self.counsellor,
            priority="URGENT",
            status=FeeFollowUpStatus.OPEN,
            next_follow_up_date=date(2026, 12, 5),
            created_by=self.manager,
        )
        with self.assertRaises(ValidationError):
            fu.full_clean()

    def test_d_invalid_lifecycle_rejected(self):
        fu = FeeFollowUp(
            follow_up_number="FUP-2026-0097",
            admission=self.admission,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.LOW,
            status="PENDING",
            next_follow_up_date=date(2026, 12, 5),
            created_by=self.manager,
        )
        with self.assertRaises(ValidationError):
            fu.full_clean()

    def test_e_missing_open_next_date_rejected(self):
        fu = FeeFollowUp(
            follow_up_number="FUP-2026-0096",
            admission=self.admission,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.LOW,
            status=FeeFollowUpStatus.OPEN,
            next_follow_up_date=None,
            created_by=self.manager,
        )
        with self.assertRaises(ValidationError):
            fu.full_clean()

    def test_f_duplicate_number_rejected(self):
        self._open_follow_up(number="FUP-2026-0001")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeeFollowUp.objects.create(
                    follow_up_number="FUP-2026-0001",
                    admission=make_admission(
                        course=self.course,
                        agreed_fee="1000.00",
                        user=self.manager,
                        student_name="Other",
                        mobile="9876671099",
                    ),
                    assigned_to=self.counsellor,
                    priority=FeeFollowUpPriority.LOW,
                    status=FeeFollowUpStatus.OPEN,
                    next_follow_up_date=date(2026, 12, 6),
                    created_by=self.manager,
                )

    def test_g_h_i_j_one_open_and_multiple_closed(self):
        self._open_follow_up(number="FUP-2026-0001")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeeFollowUp.objects.create(
                    follow_up_number="FUP-2026-0002",
                    admission=self.admission,
                    assigned_to=self.counsellor,
                    priority=FeeFollowUpPriority.LOW,
                    status=FeeFollowUpStatus.OPEN,
                    next_follow_up_date=date(2026, 12, 6),
                    created_by=self.manager,
                )
        other = make_admission(
            course=self.course,
            agreed_fee="8000.00",
            user=self.manager,
            student_name="Other Adm",
            mobile="9876671002",
        )
        self._open_follow_up(number="FUP-2026-0010", admission=other)
        closed1 = self._closed_follow_up(number="FUP-2026-0100", admission=other)
        closed2 = self._closed_follow_up(
            number="FUP-2026-0101", admission=other, manual=False
        )
        self.assertEqual(closed1.status, FeeFollowUpStatus.CLOSED)
        self.assertEqual(closed2.closure_type, FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT)
        # Historical CLOSED + one OPEN already exists for other.
        self.assertEqual(
            FeeFollowUp.objects.filter(
                admission=other, status=FeeFollowUpStatus.OPEN
            ).count(),
            1,
        )

    def test_k_l_m_n_closure_metadata(self):
        with self.assertRaises(ValidationError):
            FeeFollowUp(
                follow_up_number="FUP-2026-0200",
                admission=self.admission,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.LOW,
                status=FeeFollowUpStatus.OPEN,
                next_follow_up_date=date(2026, 12, 5),
                created_by=self.manager,
                closed_at=timezone.now(),
                closure_type=FeeFollowUpClosureType.MANUAL_APPROVED,
                closure_reason="bad",
                closed_by=self.director,
            ).full_clean()
        with self.assertRaises(ValidationError):
            FeeFollowUp(
                follow_up_number="FUP-2026-0201",
                admission=self.admission,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.LOW,
                status=FeeFollowUpStatus.CLOSED,
                created_by=self.manager,
            ).full_clean()
        self._closed_follow_up(number="FUP-2026-0202", manual=False)
        self._closed_follow_up(number="FUP-2026-0203", manual=True)

    # --- O–AB interactions / promises ---

    def test_o_to_ab_interactions_and_promises(self):
        fu = self._open_follow_up()
        i1 = FeeFollowUpInteraction(
            follow_up=fu,
            outcome=FeeFollowUpInteractionOutcome.CONTACTED,
            contact_method=FeeFollowUpContactMethod.PHONE,
            remarks="Synthetic student contacted.",
            next_follow_up_date=date(2026, 12, 5),
            recorded_by=self.counsellor,
        )
        i1.full_clean()
        i1.save()
        i2 = FeeFollowUpInteraction(
            follow_up=fu,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            contact_method=FeeFollowUpContactMethod.WHATSAPP,
            remarks="Synthetic payment promise recorded.",
            promised_payment_date=date(2026, 12, 10),
            promised_payment_amount=_m("3000.00"),
            next_follow_up_date=date(2026, 12, 10),
            recorded_by=self.counsellor,
        )
        i2.full_clean()
        i2.save()
        self.assertEqual(fu.interactions.count(), 2)
        self.assertEqual(i2.promised_payment_amount, _m("3000.00"))
        self.assertEqual(net_paid(self.admission), _m("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("10000.00"))
        self.assertEqual(Payment.objects.filter(admission=self.admission).count(), 1)
        self.assertEqual(PaymentAllocation.objects.count(), 0)

        with self.assertRaises(ValidationError):
            FeeFollowUpInteraction(
                follow_up=fu,
                outcome=FeeFollowUpInteractionOutcome.CONTACTED,
                contact_method=FeeFollowUpContactMethod.EMAIL,
                remarks="",
                recorded_by=self.counsellor,
            ).full_clean()
        with self.assertRaises(ValidationError):
            FeeFollowUpInteraction(
                follow_up=fu,
                outcome=FeeFollowUpInteractionOutcome.CONTACTED,
                contact_method=FeeFollowUpContactMethod.EMAIL,
                remarks="   ",
                recorded_by=self.counsellor,
            ).full_clean()
        for method in FeeFollowUpContactMethod:
            FeeFollowUpInteraction(
                follow_up=fu,
                outcome=FeeFollowUpInteractionOutcome.RESCHEDULED,
                contact_method=method,
                remarks=f"Method {method.label}",
                next_follow_up_date=date(2026, 12, 12),
                recorded_by=self.counsellor,
            ).full_clean()
        for outcome in FeeFollowUpInteractionOutcome:
            kwargs = dict(
                follow_up=fu,
                outcome=outcome,
                contact_method=FeeFollowUpContactMethod.OTHER,
                remarks=f"Outcome {outcome.label}",
                recorded_by=self.counsellor,
            )
            if outcome == FeeFollowUpInteractionOutcome.PROMISED_TO_PAY:
                kwargs["promised_payment_date"] = date(2026, 12, 15)
            FeeFollowUpInteraction(**kwargs).full_clean()

        with self.assertRaises(ValidationError):
            FeeFollowUpInteraction(
                follow_up=fu,
                outcome="UNKNOWN",
                contact_method=FeeFollowUpContactMethod.PHONE,
                remarks="bad outcome",
                recorded_by=self.counsellor,
            ).full_clean()
        with self.assertRaises(ValidationError):
            FeeFollowUpInteraction(
                follow_up=fu,
                outcome=FeeFollowUpInteractionOutcome.CONTACTED,
                contact_method="SMS",
                remarks="bad method",
                recorded_by=self.counsellor,
            ).full_clean()
        with self.assertRaises(ValidationError):
            FeeFollowUpInteraction(
                follow_up=fu,
                outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
                contact_method=FeeFollowUpContactMethod.PHONE,
                remarks="missing date",
                recorded_by=self.counsellor,
            ).full_clean()
        ok_no_amount = FeeFollowUpInteraction(
            follow_up=fu,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            contact_method=FeeFollowUpContactMethod.PHONE,
            remarks="promise without amount",
            promised_payment_date=date(2026, 12, 20),
            recorded_by=self.counsellor,
        )
        ok_no_amount.full_clean()
        with self.assertRaises(ValidationError):
            FeeFollowUpInteraction(
                follow_up=fu,
                outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
                contact_method=FeeFollowUpContactMethod.PHONE,
                remarks="zero amount",
                promised_payment_date=date(2026, 12, 20),
                promised_payment_amount=_m("0.00"),
                recorded_by=self.counsellor,
            ).full_clean()
        with self.assertRaises(ValidationError):
            FeeFollowUpInteraction(
                follow_up=fu,
                outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
                contact_method=FeeFollowUpContactMethod.PHONE,
                remarks="negative amount",
                promised_payment_date=date(2026, 12, 20),
                promised_payment_amount=_m("-1.00"),
                recorded_by=self.counsellor,
            ).full_clean()
        paise = FeeFollowUpInteraction(
            follow_up=fu,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            contact_method=FeeFollowUpContactMethod.PHONE,
            remarks="paise",
            promised_payment_date=date(2026, 12, 20),
            promised_payment_amount=_m("1234.56"),
            recorded_by=self.counsellor,
        )
        paise.full_clean()
        paise.save()
        paise.refresh_from_db()
        self.assertEqual(paise.promised_payment_amount, _m("1234.56"))

    # --- AC–AE assignment history ---

    def test_ac_ad_ae_assignment_history(self):
        fu = self._open_follow_up()
        initial = FeeFollowUpAssignmentHistory(
            follow_up=fu,
            previous_assigned_to=None,
            new_assigned_to=self.counsellor,
            assigned_by=self.manager,
            assigned_at=timezone.now(),
            reason="Initial assignment",
        )
        initial.full_clean()
        initial.save()
        reassign = FeeFollowUpAssignmentHistory(
            follow_up=fu,
            previous_assigned_to=self.counsellor,
            new_assigned_to=self.finance,
            assigned_by=self.director,
            assigned_at=timezone.now() + timedelta(seconds=1),
            reason="Reassign to finance",
        )
        reassign.full_clean()
        reassign.save()
        self.assertEqual(fu.assignment_history.count(), 2)
        with self.assertRaises(ValidationError):
            FeeFollowUpAssignmentHistory(
                follow_up=fu,
                previous_assigned_to=self.finance,
                new_assigned_to=self.finance,
                assigned_by=self.manager,
                assigned_at=timezone.now(),
            ).full_clean()

    # --- AF–AM closure requests ---

    def test_af_to_am_closure_requests(self):
        fu = self._open_follow_up()
        pending = FeeFollowUpClosureRequest(
            follow_up=fu,
            requested_by=self.counsellor,
            requested_at=timezone.now(),
            request_reason="Student hardship — request manual close",
            status=FeeFollowUpClosureRequestStatus.PENDING,
        )
        pending.full_clean()
        pending.save()
        fu.refresh_from_db()
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        with self.assertRaises(ValidationError):
            FeeFollowUpClosureRequest(
                follow_up=fu,
                requested_by=self.counsellor,
                requested_at=timezone.now(),
                request_reason="   ",
                status=FeeFollowUpClosureRequestStatus.PENDING,
            ).full_clean()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeeFollowUpClosureRequest.objects.create(
                    follow_up=fu,
                    requested_by=self.counsellor,
                    requested_at=timezone.now(),
                    request_reason="second pending",
                    status=FeeFollowUpClosureRequestStatus.PENDING,
                )
        pending.status = FeeFollowUpClosureRequestStatus.REJECTED
        pending.decided_by = self.manager
        pending.decided_at = timezone.now()
        pending.decision_reason = "Keep chasing"
        pending.full_clean()
        pending.save()
        approved = FeeFollowUpClosureRequest(
            follow_up=fu,
            requested_by=self.counsellor,
            requested_at=timezone.now(),
            request_reason="Retry close",
            status=FeeFollowUpClosureRequestStatus.APPROVED,
            decided_by=self.director,
            decided_at=timezone.now(),
            decision_reason="Approved",
        )
        approved.full_clean()
        approved.save()
        self.assertEqual(fu.closure_requests.count(), 2)
        with self.assertRaises(ValidationError):
            FeeFollowUpClosureRequest(
                follow_up=fu,
                requested_by=self.counsellor,
                requested_at=timezone.now(),
                request_reason="pending with decision",
                status=FeeFollowUpClosureRequestStatus.PENDING,
                decided_by=self.director,
                decided_at=timezone.now(),
            ).full_clean()
        with self.assertRaises(ValidationError):
            FeeFollowUpClosureRequest(
                follow_up=fu,
                requested_by=self.counsellor,
                requested_at=timezone.now(),
                request_reason="approved missing decision",
                status=FeeFollowUpClosureRequestStatus.APPROVED,
            ).full_clean()

    # --- AN–AS reopen reviews ---

    def test_an_to_as_reopen_reviews(self):
        closed = self._closed_follow_up(number="FUP-2026-0300")
        review = FeeFollowUpReopenReview(
            admission=self.admission,
            previous_closed_follow_up=closed,
            trigger_type=FeeFollowUpReopenTriggerType.PAYMENT_REVERSAL,
            source_event_identity=f"PAY_REV:{self.payment.pk}",
            triggered_by=self.director,
            triggered_at=timezone.now(),
            reason="Baseline settlement reversed",
            outstanding_before_snapshot=_m("0.00"),
            outstanding_after_snapshot=_m("5000.00"),
            status=FeeFollowUpReopenReviewStatus.PENDING,
        )
        review.full_clean()
        review.save()
        no_prev = FeeFollowUpReopenReview(
            admission=self.admission,
            previous_closed_follow_up=None,
            trigger_type=FeeFollowUpReopenTriggerType.FEE_INCREASE,
            source_event_identity="FEE_INC:synthetic-1",
            triggered_by=self.admin,
            triggered_at=timezone.now(),
            reason="Fee increase after settlement without prior FU",
            outstanding_before_snapshot=_m("0.00"),
            outstanding_after_snapshot=_m("2000.00"),
            status=FeeFollowUpReopenReviewStatus.PENDING,
        )
        no_prev.full_clean()
        no_prev.save()
        other = make_admission(
            course=self.course,
            agreed_fee="2000.00",
            user=self.manager,
            student_name="Cross",
            mobile="9876671003",
        )
        other_closed = self._closed_follow_up(number="FUP-2026-0301", admission=other)
        with self.assertRaises(ValidationError):
            FeeFollowUpReopenReview(
                admission=self.admission,
                previous_closed_follow_up=other_closed,
                trigger_type=FeeFollowUpReopenTriggerType.FEE_INCREASE,
                source_event_identity="FEE_INC:bad-cross",
                triggered_at=timezone.now(),
                reason="cross admission previous",
                outstanding_before_snapshot=_m("0.00"),
                outstanding_after_snapshot=_m("100.00"),
            ).full_clean()
        replacement = self._open_follow_up(number="FUP-2026-0302")
        with self.assertRaises(ValidationError):
            FeeFollowUpReopenReview(
                admission=other,
                previous_closed_follow_up=other_closed,
                trigger_type=FeeFollowUpReopenTriggerType.FEE_INCREASE,
                source_event_identity="FEE_INC:bad-replace",
                triggered_at=timezone.now(),
                reason="cross replacement",
                outstanding_before_snapshot=_m("0.00"),
                outstanding_after_snapshot=_m("100.00"),
                status=FeeFollowUpReopenReviewStatus.RESOLVED,
                resolved_by=self.director,
                resolved_at=timezone.now(),
                replacement_follow_up=replacement,
            ).full_clean()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeeFollowUpReopenReview.objects.create(
                    admission=self.admission,
                    trigger_type=FeeFollowUpReopenTriggerType.PAYMENT_REVERSAL,
                    source_event_identity=f"PAY_REV:{self.payment.pk}",
                    triggered_at=timezone.now(),
                    reason="duplicate source",
                    outstanding_before_snapshot=_m("0.00"),
                    outstanding_after_snapshot=_m("1.00"),
                )
        self.assertEqual(
            FeeFollowUpReopenReview.objects.filter(admission=self.admission).count(),
            2,
        )

    # --- AT–AX staff / sequence / delete protection ---

    def test_at_au_av_aw_ax_staff_sequence_protect(self):
        fu = self._open_follow_up()
        self.counsellor.is_active = False
        self.counsellor.save(update_fields=["is_active"])
        fu.refresh_from_db()
        self.assertEqual(fu.assigned_to_id, self.counsellor.pk)
        from django.db.models.deletion import ProtectedError

        with self.assertRaises(ProtectedError):
            self.counsellor.delete()
        seq = FeeFollowUpSequence(year=2026, next_value=1)
        seq.full_clean()
        seq.save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeeFollowUpSequence.objects.create(year=2026, next_value=2)
        bad_seq = FeeFollowUpSequence(year=2027, next_value=0)
        with self.assertRaises((ValidationError, IntegrityError)):
            with transaction.atomic():
                bad_seq.full_clean()
                bad_seq.save()
        # full_clean / save of FeeFollowUp must not create or bump sequences
        before = FeeFollowUpSequence.objects.get(year=2026).next_value
        self._closed_follow_up(number="FUP-2026-0400")
        self.assertEqual(FeeFollowUpSequence.objects.get(year=2026).next_value, before)

    # --- AY–BP architecture / regression guards ---

    def test_ay_az_no_mutable_balance_or_promise_missed_fields(self):
        field_names = {f.name for f in FeeFollowUp._meta.fields}
        for banned in (
            "total_paid",
            "actual_outstanding",
            "confirmed_overdue",
            "overdue_days",
            "aging_bucket",
            "promise_missed",
            "payment_status",
        ):
            self.assertNotIn(banned, field_names)
        interaction_fields = {f.name for f in FeeFollowUpInteraction._meta.fields}
        self.assertNotIn("promise_missed", interaction_fields)

    def test_ba_bb_bc_no_automatic_hooks_on_payment(self):
        before_fu = FeeFollowUp.objects.count()
        before_review = FeeFollowUpReopenReview.objects.count()
        record_payment(
            admission=self.admission,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="fup-no-auto",
        )
        self.assertEqual(FeeFollowUp.objects.count(), before_fu)
        self.assertEqual(FeeFollowUpReopenReview.objects.count(), before_review)

    def test_bl_bm_bn_bo_bp_no_routes_activation_receipt_defaults(self):
        from django.conf import settings
        from django.urls import NoReverseMatch

        self.assertFalse(schedule_activation_is_ready())
        with self.assertRaises(NoReverseMatch):
            reverse("fee_followup_list")
        reverse("fee_followup_create", kwargs={"admission_pk": self.admission.pk})
        reverse("fee_followup_detail", kwargs={"pk": 1})
        # Permission foundation present; receptionist cannot view
        self.assertTrue(can_view_fee_followups(self.counsellor))
        self.assertTrue(can_view_fee_followups(self.finance))
        self.assertFalse(can_view_fee_followups(self.receptionist))
        self.assertTrue(can_create_fee_followup(self.counsellor))
        self.assertTrue(can_assign_fee_followup(self.manager))
        self.assertFalse(can_assign_fee_followup(self.counsellor))
        self.assertTrue(can_decide_fee_followup_closure(self.director))
        self.assertFalse(can_decide_fee_followup_closure(self.counsellor))
        self.assertTrue(can_manage_fee_followup_reopen_review(self.admin))
        self.assertFalse(getattr(settings, "RECEIPT_ISSUANCE_ENABLED", True))

    def test_synthetic_database_scenario_43(self):
        """Synthetic representation scenario from task §43 (not operational workflow)."""
        self.assertEqual(outstanding_balance(self.admission), _m("10000.00"))
        fu = self._open_follow_up(number="FUP-2026-0001")
        FeeFollowUpInteraction.objects.create(
            follow_up=fu,
            outcome=FeeFollowUpInteractionOutcome.CONTACTED,
            contact_method=FeeFollowUpContactMethod.PHONE,
            remarks="Synthetic student contacted.",
            next_follow_up_date=date(2026, 12, 5),
            recorded_by=self.counsellor,
        )
        FeeFollowUpInteraction.objects.create(
            follow_up=fu,
            outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
            contact_method=FeeFollowUpContactMethod.WHATSAPP,
            remarks="Synthetic payment promise recorded.",
            promised_payment_date=date(2026, 12, 10),
            promised_payment_amount=_m("3000.00"),
            next_follow_up_date=date(2026, 12, 10),
            recorded_by=self.counsellor,
        )
        FeeFollowUpClosureRequest.objects.create(
            follow_up=fu,
            requested_by=self.counsellor,
            requested_at=timezone.now(),
            request_reason="Synthetic pending closure",
            status=FeeFollowUpClosureRequestStatus.PENDING,
        )
        FeeFollowUpAssignmentHistory.objects.create(
            follow_up=fu,
            previous_assigned_to=None,
            new_assigned_to=self.counsellor,
            assigned_by=self.manager,
            assigned_at=timezone.now(),
            reason="Initial",
        )
        FeeFollowUpAssignmentHistory.objects.create(
            follow_up=fu,
            previous_assigned_to=self.counsellor,
            new_assigned_to=self.finance,
            assigned_by=self.director,
            assigned_at=timezone.now() + timedelta(seconds=1),
            reason="Reassign",
        )
        fu.refresh_from_db()
        self.assertEqual(fu.interactions.count(), 2)
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertEqual(net_paid(self.admission), _m("5000.00"))
        self.assertEqual(outstanding_balance(self.admission), _m("10000.00"))
        self.assertEqual(Receipt.objects.count(), 0)
        self.assertEqual(PaymentAllocation.objects.count(), 0)
        self.assertEqual(fu.assignment_history.count(), 2)


class FeeFollowUpPresenceRegressionTests(TestCase):
    def test_models_present_activation_still_blocked(self):
        from django.apps import apps

        names = {m.__name__ for m in apps.get_app_config("finance").get_models()}
        for required in (
            "FeeFollowUp",
            "FeeFollowUpInteraction",
            "FeeFollowUpAssignmentHistory",
            "FeeFollowUpClosureRequest",
            "FeeFollowUpReopenReview",
            "FeeFollowUpSequence",
        ):
            self.assertIn(required, names)
        self.assertFalse(schedule_activation_is_ready())
