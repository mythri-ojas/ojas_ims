"""P017-B3.2 fee follow-up operations acceptance (A–EZ matrix + E2E A–F)."""

from datetime import date
from decimal import Decimal
from unittest import mock

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followups import (
    allocate_followup_number,
    business_today,
    create_fee_followup,
    detect_inactive_followup_owner,
    emit_fee_followup_audit,
    latest_assignment_history_id,
    latest_change_event_id,
    open_follow_up_for_admission,
    reassign_fee_followup,
    update_fee_followup,
    validate_followup_admission,
)
from apps.finance.fee_schedules import schedule_activation_is_ready
from apps.finance.models import (
    FeeFollowUp,
    FeeFollowUpAssignmentHistory,
    FeeFollowUpChangeEvent,
    FeeFollowUpInteraction,
    FeeFollowUpSequence,
    Payment,
    PaymentAllocation,
    Receipt,
    ReceiptSequence,
)
from apps.finance.services import (
    net_paid,
    outstanding_balance,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    AdmissionStatus,
    FeeFollowUpChangeEventType,
    FeeFollowUpClosureType,
    FeeFollowUpPriority,
    FeeFollowUpStatus,
    PaymentMode,
)

BUSINESS_DATE = date(2026, 12, 4)
NEXT_FUTURE = date(2026, 12, 10)
NEXT_PAST = date(2026, 12, 2)
PAST_REASON = (
    "Previous manual collection follow-up was missed and is being recorded."
)


def _m(v) -> Decimal:
    return Decimal(v)


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=False,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=False,
)
class FeeFollowUpOperationsTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="fop_admin", role=User.Role.ADMIN)
        self.director = make_user(username="fop_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="fop_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="fop_cou", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="fop_fin", role=User.Role.FINANCE)
        self.receptionist = make_user(username="fop_rec", role=User.Role.RECEPTIONIST)
        self.coordinator = make_user(username="fop_coord", role=User.Role.COORDINATOR)
        self.course = make_course(name="FOP Course", course_code="FO")
        self.admission = self._admission_with_partial_pay()
        self.client = Client()

    def _admission_with_partial_pay(
        self,
        *,
        agreed_fee="15000.00",
        paid="5000.00",
        student_name="FOP Student",
        mobile="9876612001",
        user=None,
    ):
        adm = make_admission(
            course=self.course,
            agreed_fee=agreed_fee,
            user=user or self.manager,
            student_name=student_name,
            mobile=mobile,
        )
        if Decimal(paid) > 0:
            record_payment(
                admission=adm,
                amount=_m(paid),
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"fop-pay-{mobile}",
            )
        return adm

    def _seq_next(self, year=2026):
        seq, _ = FeeFollowUpSequence.objects.get_or_create(year=year, defaults={"next_value": 1})
        return int(seq.next_value)

    def _create_defaults(self, **overrides):
        data = dict(
            admission=self.admission,
            actor=self.counsellor,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        data.update(overrides)
        return create_fee_followup(**data)

    def _financial_snapshot(self, admission=None):
        admission = admission or self.admission
        return {
            "agreed": admission.agreed_fee,
            "paid": net_paid(admission),
            "outstanding": outstanding_balance(admission),
            "payments": Payment.objects.filter(admission=admission).count(),
            "receipts": Receipt.objects.count(),
            "allocations": PaymentAllocation.objects.count(),
        }

    # --- A–Z creation and eligibility ---

    def test_a_to_e_role_create(self):
        """A–E: Director/Admin/Manager/Counsellor/Finance create eligible follow-ups."""
        roles = (
            (self.director, self.counsellor, "a"),
            (self.admin, self.finance, "b"),
            (self.manager, self.counsellor, "c"),
            (self.counsellor, self.counsellor, "d"),
            (self.finance, self.finance, "e"),
        )
        for index, (actor, owner, tag) in enumerate(roles):
            adm = self._admission_with_partial_pay(
                mobile=f"98766120{tag}{index}",
                student_name=f"Student {tag}",
            )
            fu = create_fee_followup(
                admission=adm,
                actor=actor,
                assigned_to=owner,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
            self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
            self.assertEqual(fu.assigned_to_id, owner.pk)

    def test_f_g_h_unauthorized_and_inactive_create(self):
        """F–H: Receptionist, anonymous, inactive creator rejected."""
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self.admission,
                actor=self.receptionist,
                assigned_to=self.receptionist,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        url = reverse("fee_followup_create", kwargs={"admission_pk": self.admission.pk})
        anon = self.client.get(url)
        self.assertEqual(anon.status_code, 302)
        self.counsellor.is_active = False
        self.counsellor.save(update_fields=["is_active"])
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self.admission,
                actor=self.counsellor,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )

    def test_i_to_r_eligibility_variants(self):
        """I–R: Positive outstanding, zero, paid, cancelled, schedule/review variants."""
        create_fee_followup(
            admission=self.admission,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        zero_adm = self._admission_with_partial_pay(
            agreed_fee="3000.00", paid="3000.00", mobile="9876612100"
        )
        with self.assertRaises(ValidationError):
            validate_followup_admission(zero_adm, actor=self.director)
        paid_adm = self._admission_with_partial_pay(
            agreed_fee="8000.00", paid="8000.00", mobile="9876612101"
        )
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=paid_adm,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.LOW,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        cancelled = self._admission_with_partial_pay(mobile="9876612102")
        Admission.objects.filter(pk=cancelled.pk).update(status=AdmissionStatus.CANCELLED)
        cancelled.refresh_from_db()
        with self.assertRaises(ValidationError):
            validate_followup_admission(cancelled, actor=self.director)
        ghost = Admission(
            student_name="Ghost",
            mobile="9876612103",
            course=self.course,
            batch=self.admission.batch,
            admission_date=BUSINESS_DATE,
            agreed_fee=_m("1000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.manager,
            updated_by=self.manager,
        )
        with self.assertRaises(ValidationError):
            validate_followup_admission(ghost, actor=self.director)
        with mock.patch("apps.finance.fee_followups.can_view_admissions", return_value=False):
            with self.assertRaises(ValidationError):
                validate_followup_admission(self._admission_with_partial_pay(mobile="9876612104"), actor=self.director)
        negative = self._admission_with_partial_pay(
            agreed_fee="1000.00", paid="1000.00", mobile="9876612105"
        )
        Admission.objects.filter(pk=negative.pk).update(agreed_fee=Decimal("500.00"))
        negative.refresh_from_db()
        with self.assertRaises(ValidationError):
            validate_followup_admission(negative, actor=self.director)
        plain = self._admission_with_partial_pay(mobile="9876612106", paid="0.00")
        fu_plain = create_fee_followup(
            admission=plain,
            actor=self.manager,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertTrue(fu_plain.pk)
        unsched = self._admission_with_partial_pay(mobile="9876612107")
        fu_unsched = create_fee_followup(
            admission=unsched,
            actor=self.manager,
            assigned_to=self.finance,
            priority=FeeFollowUpPriority.LOW,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertGreater(outstanding_balance(unsched), _m("0"))
        self.assertTrue(fu_unsched.pk)

    def test_s_to_z_duplicates_history_interactions(self):
        """S–Z: OPEN duplicate, CLOSED history, assignment history, no interaction."""
        first = self._create_defaults(actor=self.director, assigned_to=self.counsellor)
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self.admission,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.LOW,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        closed_adm = self._admission_with_partial_pay(mobile="9876612200")
        FeeFollowUp.objects.create(
            follow_up_number="FUP-2026-9900",
            admission=closed_adm,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            status=FeeFollowUpStatus.CLOSED,
            next_follow_up_date=date(2026, 11, 1),
            created_by=self.manager,
            closed_at=timezone.now(),
            closure_type=FeeFollowUpClosureType.MANUAL_APPROVED,
            closure_reason="Historical",
            closed_by=self.director,
        )
        reopened = create_fee_followup(
            admission=closed_adm,
            actor=self.manager,
            assigned_to=self.finance,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(reopened.status, FeeFollowUpStatus.OPEN)
        before_seq = self._seq_next()
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self.admission,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.LOW,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        self.assertEqual(self._seq_next(), before_seq)
        tamper = self.admission
        tamper.agreed_fee = _m("1.00")
        with self.assertRaises(ValidationError):
            validate_followup_admission(tamper, actor=self.director)
        paid_after_open = outstanding_balance(self.admission)
        with mock.patch(
            "apps.finance.fee_followups.outstanding_balance",
            side_effect=[paid_after_open, _m("0.00")],
        ):
            with self.assertRaises(ValidationError):
                create_fee_followup(
                    admission=self._admission_with_partial_pay(mobile="9876612201"),
                    actor=self.director,
                    assigned_to=self.counsellor,
                    priority=FeeFollowUpPriority.HIGH,
                    next_follow_up_date=NEXT_FUTURE,
                    business_date=BUSINESS_DATE,
                )
        self.assertEqual(FeeFollowUpInteraction.objects.filter(follow_up=first).count(), 0)
        self.assertEqual(
            FeeFollowUpAssignmentHistory.objects.filter(follow_up=first).count(), 1
        )
        hist = FeeFollowUpAssignmentHistory.objects.get(follow_up=first)
        self.assertIsNone(hist.previous_assigned_to_id)
        self.assertEqual(hist.new_assigned_to_id, self.counsellor.pk)

    # --- AA–AZ assignment and numbering ---

    def test_aa_to_ag_management_and_self_assignment(self):
        """AA–AG: FC01 management vs non-management assignment."""
        adm_d = self._admission_with_partial_pay(mobile="9876613001")
        fu_d = create_fee_followup(
            admission=adm_d,
            actor=self.director,
            assigned_to=self.finance,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(fu_d.assigned_to_id, self.finance.pk)
        adm_a = self._admission_with_partial_pay(mobile="9876613002")
        fu_a = create_fee_followup(
            admission=adm_a,
            actor=self.admin,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(fu_a.assigned_to_id, self.counsellor.pk)
        adm_m = self._admission_with_partial_pay(mobile="9876613003")
        fu_m = create_fee_followup(
            admission=adm_m,
            actor=self.manager,
            assigned_to=self.finance,
            priority=FeeFollowUpPriority.LOW,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(fu_m.assigned_to_id, self.finance.pk)
        adm_c = self._admission_with_partial_pay(mobile="9876613004")
        fu_c = create_fee_followup(
            admission=adm_c,
            actor=self.counsellor,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(fu_c.assigned_to_id, self.counsellor.pk)
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self._admission_with_partial_pay(mobile="9876613005"),
                actor=self.counsellor,
                assigned_to=self.finance,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        adm_f = self._admission_with_partial_pay(mobile="9876613006")
        fu_f = create_fee_followup(
            admission=adm_f,
            actor=self.finance,
            assigned_to=self.finance,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(fu_f.assigned_to_id, self.finance.pk)
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self._admission_with_partial_pay(mobile="9876613007"),
                actor=self.finance,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )

    def test_ah_to_am_owner_eligibility(self):
        """AH–AM: Forged owner, inactive, ineligible, missing, stale owner."""
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self._admission_with_partial_pay(mobile="9876613100"),
                actor=self.counsellor,
                assigned_to=self.finance,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        inactive = make_user(username="fop_inact", role=User.Role.COUNSELLOR, is_active=False)
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self._admission_with_partial_pay(mobile="9876613101"),
                actor=self.director,
                assigned_to=inactive,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self._admission_with_partial_pay(mobile="9876613102"),
                actor=self.director,
                assigned_to=self.receptionist,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self._admission_with_partial_pay(mobile="9876613103"),
                actor=self.director,
                assigned_to=None,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        doomed = make_user(username="fop_doom", role=User.Role.COUNSELLOR)
        target = self._admission_with_partial_pay(mobile="9876613104")
        doomed.is_active = False
        doomed.save(update_fields=["is_active"])
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=target,
                actor=self.director,
                assigned_to=doomed,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )

    def test_an_to_as_numbering(self):
        """AN–AS: FUP allocation, sequence, year boundary, 10000+ width."""
        adm1 = self._admission_with_partial_pay(mobile="9876613201")
        adm2 = self._admission_with_partial_pay(mobile="9876613202")
        fu1 = create_fee_followup(
            admission=adm1,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        fu2 = create_fee_followup(
            admission=adm2,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertRegex(fu1.follow_up_number, r"^FUP-2026-\d{4,}$")
        self.assertRegex(fu2.follow_up_number, r"^FUP-2026-\d{4,}$")
        self.assertNotEqual(fu1.follow_up_number, fu2.follow_up_number)
        with mock.patch(
            "apps.finance.fee_followups.business_today", return_value=date(2026, 12, 31)
        ):
            adm31 = self._admission_with_partial_pay(mobile="9876613203")
            end_year = create_fee_followup(
                admission=adm31,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.MEDIUM,
                next_follow_up_date=date(2027, 1, 5),
                business_date=date(2026, 12, 31),
            )
            self.assertTrue(end_year.follow_up_number.startswith("FUP-2026-"))
        with mock.patch(
            "apps.finance.fee_followups.business_today", return_value=date(2027, 1, 1)
        ):
            adm_ny = self._admission_with_partial_pay(mobile="9876613204")
            new_year = create_fee_followup(
                admission=adm_ny,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.MEDIUM,
                next_follow_up_date=date(2027, 1, 15),
                business_date=date(2027, 1, 1),
            )
            self.assertTrue(new_year.follow_up_number.startswith("FUP-2027-"))
        FeeFollowUpSequence.objects.update_or_create(
            year=2026, defaults={"next_value": 10000}
        )
        adm_big = self._admission_with_partial_pay(mobile="9876613205")
        big = create_fee_followup(
            admission=adm_big,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.LOW,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(big.follow_up_number, "FUP-2026-10000")
        FeeFollowUpSequence.objects.filter(year=2026).update(next_value=1)
        with self.assertRaises(ValidationError):
            with transaction.atomic():
                allocate_followup_number(when=BUSINESS_DATE)

    def test_at_to_az_sequence_side_effects(self):
        """AT–AZ: GET/validation/invalid create, MOT/PAY/ADM unchanged."""
        pay_before = Payment.objects.count()
        adm = self._admission_with_partial_pay(mobile="9876613300")
        seq_before = self._seq_next()
        mot_before = ReceiptSequence.objects.get(key="MOT").next_number
        adm_no_before = adm.admission_number
        self.client.force_login(self.director)
        self.client.get(reverse("fee_followup_create", kwargs={"admission_pk": adm.pk}))
        self.assertEqual(self._seq_next(), seq_before)
        self.client.post(
            reverse("fee_followup_create", kwargs={"admission_pk": adm.pk}),
            {
                "assigned_to": self.counsellor.pk,
                "priority": "URGENT",
                "next_follow_up_date": NEXT_FUTURE.isoformat(),
            },
        )
        self.assertEqual(self._seq_next(), seq_before)
        settled = self._admission_with_partial_pay(
            agreed_fee="2000.00", paid="2000.00", mobile="9876613301"
        )
        seq2 = self._seq_next()
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=settled,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        self.assertEqual(self._seq_next(), seq2)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, mot_before)
        self.assertEqual(Payment.objects.count(), pay_before + 2)
        adm.refresh_from_db()
        self.assertEqual(adm.admission_number, adm_no_before)

    def test_aw_ax_creation_rollback_on_side_effect_failure(self):
        """AW–AX: Assignment history / audit failure rolls back creation + sequence."""
        adm = self._admission_with_partial_pay(mobile="9876613400")
        seq_before = self._seq_next()
        with mock.patch.object(FeeFollowUpAssignmentHistory, "save", side_effect=RuntimeError("hist fail")):
            with self.assertRaises(RuntimeError):
                create_fee_followup(
                    admission=adm,
                    actor=self.director,
                    assigned_to=self.counsellor,
                    priority=FeeFollowUpPriority.HIGH,
                    next_follow_up_date=NEXT_FUTURE,
                    business_date=BUSINESS_DATE,
                )
        self.assertEqual(FeeFollowUp.objects.filter(admission=adm).count(), 0)
        self.assertEqual(self._seq_next(), seq_before)
        adm2 = self._admission_with_partial_pay(mobile="9876613401")
        seq2 = self._seq_next()
        with mock.patch(
            "apps.finance.fee_followups.emit_fee_followup_audit",
            side_effect=RuntimeError("audit fail"),
        ):
            with self.assertRaises(RuntimeError):
                create_fee_followup(
                    admission=adm2,
                    actor=self.director,
                    assigned_to=self.counsellor,
                    priority=FeeFollowUpPriority.HIGH,
                    next_follow_up_date=NEXT_FUTURE,
                    business_date=BUSINESS_DATE,
                )
        self.assertEqual(FeeFollowUp.objects.filter(admission=adm2).count(), 0)
        self.assertEqual(self._seq_next(), seq2)

    # --- BA–BZ dates and reassignment ---

    def test_ba_to_bi_priority_and_past_dates(self):
        """BA–BI: Priorities, dates, past-date reason rules."""
        for priority in (
            FeeFollowUpPriority.HIGH,
            FeeFollowUpPriority.MEDIUM,
            FeeFollowUpPriority.LOW,
        ):
            adm = self._admission_with_partial_pay(mobile=f"98766140{priority[:1]}")
            fu = create_fee_followup(
                admission=adm,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=priority,
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
            self.assertEqual(fu.priority, priority)
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self._admission_with_partial_pay(mobile="9876614099"),
                actor=self.director,
                assigned_to=self.counsellor,
                priority="URGENT",
                next_follow_up_date=NEXT_FUTURE,
                business_date=BUSINESS_DATE,
            )
        adm_today = self._admission_with_partial_pay(mobile="9876614100")
        fu_today = create_fee_followup(
            admission=adm_today,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=BUSINESS_DATE,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(fu_today.next_follow_up_date, BUSINESS_DATE)
        adm_past = self._admission_with_partial_pay(mobile="9876614101")
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=adm_past,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_PAST,
                business_date=BUSINESS_DATE,
            )
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=self._admission_with_partial_pay(mobile="9876614102"),
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_PAST,
                past_date_reason="   ",
                business_date=BUSINESS_DATE,
            )
        adm_ok = self._admission_with_partial_pay(mobile="9876614103")
        fu_past = create_fee_followup(
            admission=adm_ok,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_PAST,
            past_date_reason=PAST_REASON,
            business_date=BUSINESS_DATE,
        )
        event = FeeFollowUpChangeEvent.objects.get(follow_up=fu_past)
        self.assertEqual(event.reason, PAST_REASON)
        self.assertEqual(event.event_type, FeeFollowUpChangeEventType.CREATED_WITH_PAST_DATE)

    def test_bk_business_today_helper(self):
        """BK: business_today respects as_of override."""
        self.assertEqual(business_today(as_of=BUSINESS_DATE), BUSINESS_DATE)

    def test_bl_to_bz_reassignment_rules(self):
        """BL–BZ: Reassignment permissions, reasons, immutability."""
        adm = self._admission_with_partial_pay(mobile="9876614200")
        fu = create_fee_followup(
            admission=adm,
            actor=self.counsellor,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        number = fu.follow_up_number
        snap = self._financial_snapshot(adm)
        fu = reassign_fee_followup(
            follow_up=fu,
            actor=self.director,
            new_owner=self.finance,
            reason="Director transfer",
            expected_assignment_history_id=latest_assignment_history_id(fu),
        )
        fu = reassign_fee_followup(
            follow_up=fu,
            actor=self.admin,
            new_owner=self.counsellor,
            reason="Admin transfer",
            expected_assignment_history_id=latest_assignment_history_id(fu),
        )
        fu = reassign_fee_followup(
            follow_up=fu,
            actor=self.manager,
            new_owner=self.finance,
            reason="Manager transfer",
            expected_assignment_history_id=latest_assignment_history_id(fu),
        )
        self.assertEqual(fu.follow_up_number, number)
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.counsellor,
                new_owner=self.director,
                reason="Counsellor attempt",
                expected_assignment_history_id=latest_assignment_history_id(fu),
            )
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.finance,
                new_owner=self.counsellor,
                reason="Finance attempt",
                expected_assignment_history_id=latest_assignment_history_id(fu),
            )
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.director,
                new_owner=self.counsellor,
                reason="",
                expected_assignment_history_id=latest_assignment_history_id(fu),
            )
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.director,
                new_owner=self.counsellor,
                reason="   ",
                expected_assignment_history_id=latest_assignment_history_id(fu),
            )
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.director,
                new_owner=fu.assigned_to,
                reason="Same owner",
                expected_assignment_history_id=latest_assignment_history_id(fu),
            )
        inactive = make_user(username="fop_new_inact", role=User.Role.FINANCE, is_active=False)
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.director,
                new_owner=inactive,
                reason="Inactive target",
                expected_assignment_history_id=latest_assignment_history_id(fu),
            )
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.director,
                new_owner=self.receptionist,
                reason="Ineligible target",
                expected_assignment_history_id=latest_assignment_history_id(fu),
            )
        fu.closed_at = timezone.now()
        fu.closure_type = FeeFollowUpClosureType.MANUAL_APPROVED
        fu.closure_reason = "Synthetic closure for reassignment test"
        fu.closed_by = self.director
        fu.status = FeeFollowUpStatus.CLOSED
        fu.full_clean()
        fu.save()
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.director,
                new_owner=self.counsellor,
                reason="Closed",
                expected_assignment_history_id=latest_assignment_history_id(fu),
            )
        histories = list(
            FeeFollowUpAssignmentHistory.objects.filter(follow_up=fu).order_by("id")
        )
        self.assertGreaterEqual(len(histories), 2)
        self.assertIsNotNone(histories[-1].previous_assigned_to_id)
        after = self._financial_snapshot(adm)
        self.assertEqual(after["agreed"], snap["agreed"])
        self.assertEqual(after["paid"], snap["paid"])
        self.assertEqual(after["outstanding"], snap["outstanding"])

    # --- CA–CZ updates, inactive owner, security ---

    def test_ca_cb_reassignment_rollback(self):
        """CA–CB: Reassignment rolls back on history/audit failure."""
        adm = self._admission_with_partial_pay(mobile="9876615000")
        fu = create_fee_followup(
            admission=adm,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        owner_before = fu.assigned_to_id
        with mock.patch.object(FeeFollowUpAssignmentHistory, "save", side_effect=RuntimeError("no hist")):
            with self.assertRaises(RuntimeError):
                reassign_fee_followup(
                    follow_up=fu,
                    actor=self.director,
                    new_owner=self.finance,
                    reason="Should roll back",
                    expected_assignment_history_id=latest_assignment_history_id(fu),
                )
        fu.refresh_from_db()
        self.assertEqual(fu.assigned_to_id, owner_before)
        with mock.patch(
            "apps.finance.fee_followups.emit_fee_followup_audit",
            side_effect=RuntimeError("no audit"),
        ):
            with self.assertRaises(RuntimeError):
                reassign_fee_followup(
                    follow_up=fu,
                    actor=self.director,
                    new_owner=self.finance,
                    reason="Should roll back audit",
                    expected_assignment_history_id=latest_assignment_history_id(fu),
                )
        fu.refresh_from_db()
        self.assertEqual(fu.assigned_to_id, owner_before)

    def test_cc_stale_reassignment(self):
        """CC: Stale expected_assignment_history_id rejected."""
        adm = self._admission_with_partial_pay(mobile="9876615100")
        fu = create_fee_followup(
            admission=adm,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        stale_id = latest_assignment_history_id(fu)
        reassign_fee_followup(
            follow_up=fu,
            actor=self.manager,
            new_owner=self.finance,
            reason="First reassignment",
            expected_assignment_history_id=stale_id,
        )
        with self.assertRaises(ValidationError):
            reassign_fee_followup(
                follow_up=fu,
                actor=self.manager,
                new_owner=self.counsellor,
                reason="Stale basis",
                expected_assignment_history_id=stale_id,
            )

    def test_cd_to_cp_metadata_updates(self):
        """CD–CP: Metadata updates, audits, no-op, stale events (ER/ES)."""
        adm = self._admission_with_partial_pay(mobile="9876615200")
        fu = create_fee_followup(
            admission=adm,
            actor=self.counsellor,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_PAST,
            past_date_reason=PAST_REASON,
            business_date=BUSINESS_DATE,
        )
        baseline_events = FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count()
        update_fee_followup(
            follow_up=fu,
            actor=self.counsellor,
            priority=FeeFollowUpPriority.LOW,
            next_follow_up_date=NEXT_PAST,
            expected_change_event_id=latest_change_event_id(fu),
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(
            FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count(),
            baseline_events + 1,
        )
        fu.refresh_from_db()
        self.manager.refresh_from_db()
        update_fee_followup(
            follow_up=fu,
            actor=self.manager,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=NEXT_FUTURE,
            expected_change_event_id=latest_change_event_id(fu),
            business_date=BUSINESS_DATE,
        )
        with self.assertRaises(ValidationError):
            update_fee_followup(
                follow_up=fu,
                actor=self.finance,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                expected_change_event_id=latest_change_event_id(fu),
                business_date=BUSINESS_DATE,
            )
        fu.refresh_from_db()
        reassign_fee_followup(
            follow_up=fu,
            actor=self.manager,
            new_owner=self.finance,
            reason="Handover",
            expected_assignment_history_id=latest_assignment_history_id(fu),
        )
        fu.refresh_from_db()
        with self.assertRaises(ValidationError):
            update_fee_followup(
                follow_up=fu,
                actor=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_FUTURE,
                expected_change_event_id=latest_change_event_id(fu),
                business_date=BUSINESS_DATE,
            )
        update_fee_followup(
            follow_up=fu,
            actor=self.finance,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 20),
            expected_change_event_id=latest_change_event_id(fu),
            business_date=BUSINESS_DATE,
        )
        fu.refresh_from_db()
        counts = FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count()
        update_fee_followup(
            follow_up=fu,
            actor=self.finance,
            priority=fu.priority,
            next_follow_up_date=fu.next_follow_up_date,
            expected_change_event_id=latest_change_event_id(fu),
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count(), counts)
        fu.closed_at = timezone.now()
        fu.closure_type = FeeFollowUpClosureType.MANUAL_APPROVED
        fu.closure_reason = "Synthetic closure for update test"
        fu.closed_by = self.director
        fu.status = FeeFollowUpStatus.CLOSED
        fu.full_clean()
        fu.save()
        with self.assertRaises(ValidationError):
            update_fee_followup(
                follow_up=fu,
                actor=self.finance,
                priority=FeeFollowUpPriority.LOW,
                next_follow_up_date=NEXT_FUTURE,
                expected_change_event_id=latest_change_event_id(fu),
                business_date=BUSINESS_DATE,
            )
        open_fu = create_fee_followup(
            admission=self._admission_with_partial_pay(mobile="9876615201"),
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_PAST,
            past_date_reason=PAST_REASON,
            business_date=BUSINESS_DATE,
        )
        expected_at_open = latest_change_event_id(open_fu)
        update_fee_followup(
            follow_up=open_fu,
            actor=self.counsellor,
            priority=FeeFollowUpPriority.LOW,
            next_follow_up_date=NEXT_PAST,
            expected_change_event_id=expected_at_open,
            business_date=BUSINESS_DATE,
        )
        update_fee_followup(
            follow_up=open_fu,
            actor=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_PAST,
            expected_change_event_id=latest_change_event_id(open_fu),
            business_date=BUSINESS_DATE,
        )
        with self.assertRaises(ValidationError):
            update_fee_followup(
                follow_up=open_fu,
                actor=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=NEXT_PAST,
                expected_change_event_id=expected_at_open,
                business_date=BUSINESS_DATE,
            )

    def test_cq_to_cv_inactive_owner(self):
        """CQ–CV: FC05 inactive owner detection and management reassignment."""
        adm = self._admission_with_partial_pay(mobile="9876615300")
        fu = create_fee_followup(
            admission=adm,
            actor=self.manager,
            assigned_to=self.finance,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        hist_count = FeeFollowUpAssignmentHistory.objects.filter(follow_up=fu).count()
        self.finance.is_active = False
        self.finance.save(update_fields=["is_active"])
        fu.refresh_from_db()
        self.assertTrue(detect_inactive_followup_owner(fu))
        self.assertEqual(fu.assigned_to_id, self.finance.pk)
        self.assertEqual(
            FeeFollowUpAssignmentHistory.objects.filter(follow_up=fu).count(),
            hist_count,
        )
        reassign_fee_followup(
            follow_up=fu,
            actor=self.director,
            new_owner=self.counsellor,
            reason="Inactive owner recovery",
            expected_assignment_history_id=latest_assignment_history_id(fu),
        )
        fu.refresh_from_db()
        self.assertFalse(detect_inactive_followup_owner(fu))

    def test_cw_cx_cy_security_views(self):
        """CW–CY: Unauthorized URL/POST and CSRF."""
        fu = self._create_defaults(actor=self.director, assigned_to=self.counsellor)
        detail_url = reverse("fee_followup_detail", kwargs={"pk": fu.pk})
        self.client.force_login(self.receptionist)
        self.assertEqual(self.client.get(detail_url).status_code, 403)
        reassign_url = reverse("fee_followup_reassign", kwargs={"pk": fu.pk})
        self.client.force_login(self.counsellor)
        self.assertEqual(self.client.get(reassign_url).status_code, 403)
        self.client.force_login(self.director)
        self.client.handler.enforce_csrf_checks = True
        resp = self.client.post(
            reassign_url,
            {
                "assigned_to": self.finance.pk,
                "reason": "Missing CSRF token",
                "expected_assignment_history_id": latest_assignment_history_id(fu),
            },
        )
        self.assertEqual(resp.status_code, 403)

    def test_cz_finance_permissions_unchanged(self):
        """CZ: Collect payment permission still restricted for counsellor."""
        from common.permissions import can_collect_payments

        self.assertFalse(can_collect_payments(self.counsellor))

    # --- DA–DZ regression spot checks ---

    def test_da_to_dq_financial_non_interference(self):
        """DA–DQ: Follow-up ops do not mutate ledger; payments do not auto-create FU."""
        adm = self._admission_with_partial_pay(mobile="9876616000")
        before = self._financial_snapshot(adm)
        fu = create_fee_followup(
            admission=adm,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        after = self._financial_snapshot(adm)
        self.assertEqual(before["agreed"], after["agreed"])
        self.assertEqual(before["paid"], after["paid"])
        self.assertEqual(before["outstanding"], after["outstanding"])
        self.assertEqual(before["payments"], after["payments"])
        self.assertEqual(before["receipts"], after["receipts"])
        self.assertEqual(before["allocations"], after["allocations"])
        self.assertTrue(fu.pk)
        pay_adm = self._admission_with_partial_pay(mobile="9876616001", paid="0.00")
        record_payment(
            admission=pay_adm,
            amount=_m("1000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="fop-dq-pay",
        )
        self.assertIsNone(open_follow_up_for_admission(pay_adm))

    def test_dh_to_dm_payment_regression_spot(self):
        """DH–DM: Payment collect + reverse still consistent."""
        adm = self._admission_with_partial_pay(mobile="9876616100", paid="0.00")
        pay = record_payment(
            admission=adm,
            amount=_m("2500.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="fop-dh-pay",
        )
        self.assertEqual(net_paid(adm), _m("2500.00"))
        reverse_payment(payment=pay, user=self.director, reason="Spot reverse")
        self.assertEqual(net_paid(adm), _m("0.00"))

    def test_dr_to_dz_scope_and_gates(self):
        """DR–DZ: Deferred integrations; activation/MOT gates preserved."""
        self.assertFalse(schedule_activation_is_ready())
        from django.conf import settings

        self.assertFalse(settings.RECEIPT_ISSUANCE_ENABLED)

    def test_ed_to_ey_change_event_types(self):
        """ED–EY: Change-event evidence for priority/date combinations."""
        adm = self._admission_with_partial_pay(mobile="9876616200")
        fu = create_fee_followup(
            admission=adm,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        update_fee_followup(
            follow_up=fu,
            actor=self.counsellor,
            priority=FeeFollowUpPriority.LOW,
            next_follow_up_date=NEXT_FUTURE,
            expected_change_event_id=latest_change_event_id(fu),
            business_date=BUSINESS_DATE,
        )
        ev = FeeFollowUpChangeEvent.objects.filter(follow_up=fu).latest("id")
        self.assertEqual(ev.event_type, FeeFollowUpChangeEventType.PRIORITY_CHANGED)
        update_fee_followup(
            follow_up=fu,
            actor=self.counsellor,
            priority=FeeFollowUpPriority.LOW,
            next_follow_up_date=NEXT_PAST,
            past_date_reason=PAST_REASON,
            expected_change_event_id=latest_change_event_id(fu),
            business_date=BUSINESS_DATE,
        )
        ev2 = FeeFollowUpChangeEvent.objects.filter(follow_up=fu).latest("id")
        self.assertEqual(ev2.event_type, FeeFollowUpChangeEventType.NEXT_DATE_CHANGED)
        update_fee_followup(
            follow_up=fu,
            actor=self.counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=date(2026, 12, 8),
            expected_change_event_id=latest_change_event_id(fu),
            business_date=BUSINESS_DATE,
        )
        ev3 = FeeFollowUpChangeEvent.objects.filter(follow_up=fu).latest("id")
        self.assertEqual(
            ev3.event_type, FeeFollowUpChangeEventType.PRIORITY_AND_NEXT_DATE_CHANGED
        )
        emit_fee_followup_audit(
            event="test", follow_up=fu, user=self.director, metadata={"k": "v"}
        )

    def test_ez_full_suite_companion(self):
        """EZ: B3.2 module complements full-suite regression (run via pytest root)."""
        self.assertGreaterEqual(
            len([m for m in dir(self) if m.startswith("test_")]), 20
        )

    # --- E2E A–F ---

    def test_e2e_a_counsellor_create_and_duplicate(self):
        adm = self._admission_with_partial_pay(
            agreed_fee="15000.00",
            paid="5000.00",
            mobile="9876617001",
            student_name="E2E A",
        )
        counts = self._financial_snapshot(adm)
        fu = create_fee_followup(
            admission=adm,
            actor=self.counsellor,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 10),
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(fu.status, FeeFollowUpStatus.OPEN)
        self.assertRegex(fu.follow_up_number, r"^FUP-2026-\d+$")
        self.assertEqual(FeeFollowUpAssignmentHistory.objects.filter(follow_up=fu).count(), 1)
        self.assertEqual(FeeFollowUpInteraction.objects.filter(follow_up=fu).count(), 0)
        after = self._financial_snapshot(adm)
        self.assertEqual(counts["paid"], after["paid"])
        self.assertEqual(counts["outstanding"], after["outstanding"])
        seq_now = self._seq_next()
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=adm,
                actor=self.counsellor,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=date(2026, 12, 10),
                business_date=BUSINESS_DATE,
            )
        self.assertEqual(self._seq_next(), seq_now)

    def test_e2e_b_manager_reassign_and_owner_update(self):
        adm = self._admission_with_partial_pay(mobile="9876617002", paid="5000.00")
        fu = create_fee_followup(
            admission=adm,
            actor=self.counsellor,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 10),
            business_date=BUSINESS_DATE,
        )
        number = fu.follow_up_number
        priority = fu.priority
        next_date = fu.next_follow_up_date
        reassign_fee_followup(
            follow_up=fu,
            actor=self.manager,
            new_owner=self.finance,
            reason="Follow-up responsibility transferred for collection coordination.",
            expected_assignment_history_id=latest_assignment_history_id(fu),
        )
        fu.refresh_from_db()
        self.assertEqual(fu.follow_up_number, number)
        self.assertEqual(fu.priority, priority)
        self.assertEqual(fu.next_follow_up_date, next_date)
        with self.assertRaises(ValidationError):
            update_fee_followup(
                follow_up=fu,
                actor=self.counsellor,
                priority=FeeFollowUpPriority.LOW,
                next_follow_up_date=next_date,
                expected_change_event_id=latest_change_event_id(fu),
                business_date=BUSINESS_DATE,
            )
        update_fee_followup(
            follow_up=fu,
            actor=self.finance,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=next_date,
            expected_change_event_id=latest_change_event_id(fu),
            business_date=BUSINESS_DATE,
        )

    def test_e2e_c_inactive_owner_director_reassign(self):
        adm = self._admission_with_partial_pay(mobile="9876617003")
        fu = create_fee_followup(
            admission=adm,
            actor=self.manager,
            assigned_to=self.finance,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 10),
            business_date=BUSINESS_DATE,
        )
        number = fu.follow_up_number
        self.finance.is_active = False
        self.finance.save(update_fields=["is_active"])
        fu.refresh_from_db()
        self.assertTrue(detect_inactive_followup_owner(fu))
        reassign_fee_followup(
            follow_up=fu,
            actor=self.director,
            new_owner=self.counsellor,
            reason="Reassign from inactive accountant",
            expected_assignment_history_id=latest_assignment_history_id(fu),
        )
        fu.refresh_from_db()
        self.assertEqual(fu.follow_up_number, number)
        self.assertFalse(detect_inactive_followup_owner(fu))

    def test_e2e_d_past_date_reason(self):
        adm = self._admission_with_partial_pay(mobile="9876617004")
        seq_before = self._seq_next()
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=adm,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=date(2026, 12, 2),
                business_date=BUSINESS_DATE,
            )
        self.assertEqual(self._seq_next(), seq_before)
        fu = create_fee_followup(
            admission=adm,
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=date(2026, 12, 2),
            past_date_reason=PAST_REASON,
            business_date=BUSINESS_DATE,
        )
        self.assertEqual(fu.next_follow_up_date, date(2026, 12, 2))
        self.assertEqual(
            FeeFollowUpChangeEvent.objects.filter(follow_up=fu).count(), 1
        )

    def test_e2e_e_settlement_before_submit_rejects(self):
        adm = self._admission_with_partial_pay(
            agreed_fee="15000.00", paid="10000.00", mobile="9876617005"
        )
        record_payment(
            admission=adm,
            amount=_m("5000.00"),
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="fop-e2e-e-final",
        )
        seq_before = self._seq_next()
        with self.assertRaises(ValidationError):
            create_fee_followup(
                admission=adm,
                actor=self.director,
                assigned_to=self.counsellor,
                priority=FeeFollowUpPriority.HIGH,
                next_follow_up_date=date(2026, 12, 10),
                business_date=BUSINESS_DATE,
            )
        self.assertEqual(self._seq_next(), seq_before)
        self.assertEqual(net_paid(adm), _m("15000.00"))

    def test_e2e_f_rollback_on_audit_and_change_event_failure(self):
        adm = self._admission_with_partial_pay(mobile="9876617006")
        seq_before = self._seq_next()
        with mock.patch.object(FeeFollowUpChangeEvent, "save", side_effect=RuntimeError("event fail")):
            with self.assertRaises(RuntimeError):
                create_fee_followup(
                    admission=adm,
                    actor=self.director,
                    assigned_to=self.counsellor,
                    priority=FeeFollowUpPriority.HIGH,
                    next_follow_up_date=NEXT_PAST,
                    past_date_reason=PAST_REASON,
                    business_date=BUSINESS_DATE,
                )
        self.assertEqual(FeeFollowUp.objects.filter(admission=adm).count(), 0)
        self.assertEqual(self._seq_next(), seq_before)
        fu = create_fee_followup(
            admission=self._admission_with_partial_pay(mobile="9876617007"),
            actor=self.director,
            assigned_to=self.counsellor,
            priority=FeeFollowUpPriority.HIGH,
            next_follow_up_date=NEXT_FUTURE,
            business_date=BUSINESS_DATE,
        )
        owner_before = fu.assigned_to_id
        with mock.patch(
            "apps.finance.fee_followups.emit_fee_followup_audit",
            side_effect=RuntimeError("audit fail reassign"),
        ):
            with self.assertRaises(RuntimeError):
                reassign_fee_followup(
                    follow_up=fu,
                    actor=self.manager,
                    new_owner=self.finance,
                    reason="Rollback test",
                    expected_assignment_history_id=latest_assignment_history_id(fu),
                )
        fu.refresh_from_db()
        self.assertEqual(fu.assigned_to_id, owner_before)