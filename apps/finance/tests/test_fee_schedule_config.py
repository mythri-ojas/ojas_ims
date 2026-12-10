"""P017-B2.2 draft fee schedule configuration acceptance (A–AD)."""

from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_schedules import (
    SCHEDULE_ACTIVATION_BLOCKED_REASON,
    activate_fee_schedule,
    create_draft_fee_schedule,
    current_draft_schedule,
    revise_draft_fee_schedule,
    schedule_activation_is_ready,
)
from apps.finance.models import FeeInstallment, FeeSchedule, Payment
from apps.finance.services import admission_financial_summary, record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import AdmissionStatus, FeeScheduleStatus, PaymentMode, PaymentStatus


def _rows(*amounts_and_offsets, today=None, past_reason=""):
    today = today or timezone.localdate()
    rows = []
    for index, item in enumerate(amounts_and_offsets, start=1):
        if len(item) == 2:
            amount, offset = item
            reason = ""
        else:
            amount, offset, reason = item
        due = today + timedelta(days=offset)
        rows.append(
            {
                "sequence": index,
                "amount": Decimal(amount),
                "due_date": due,
                "past_due_date_reason": reason or (past_reason if offset < 0 else ""),
                "remarks": "",
            }
        )
    return rows


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=True,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=True,
)
class FeeScheduleConfigServiceTests(TestCase):
    def setUp(self):
        self.director = make_user(username="b22_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b22_admin", role=User.Role.ADMIN)
        self.counsellor = make_user(username="b22_cou", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="b22_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b22_fin", role=User.Role.FINANCE)
        self.course = make_course(name="B22 Course", course_code="B2")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            student_name="B22 Student",
            mobile="9876602201",
        )
        record_payment(
            admission=self.admission,
            amount="5000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b22-seed-pay",
        )
        self.today = timezone.localdate()

    def test_a_valid_full_schedule(self):
        schedule = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("4000.00", 5), ("3000.00", 20), ("3000.00", 35)),
            expected_outstanding=Decimal("10000.00"),
        )
        self.assertEqual(schedule.status, FeeScheduleStatus.DRAFT)
        self.assertEqual(schedule.total_scheduled_amount, Decimal("10000.00"))
        self.assertEqual(schedule.version, 1)
        self.assertEqual(schedule.installments.count(), 3)

    def test_b_valid_partial_schedule(self):
        schedule = create_draft_fee_schedule(
            admission=self.admission,
            user=self.admin,
            installments=_rows(("4000.00", 5), ("3000.00", 20), ("2000.00", 35)),
            expected_outstanding=Decimal("10000.00"),
        )
        self.assertEqual(schedule.total_scheduled_amount, Decimal("9000.00"))
        unscheduled = (
            schedule.outstanding_baseline_snapshot - schedule.total_scheduled_amount
        )
        self.assertEqual(unscheduled, Decimal("1000.00"))

    def test_c_excess_schedule_rejected(self):
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("5000.00", 5), ("6000.00", 20)),
                expected_outstanding=Decimal("10000.00"),
            )
        self.assertEqual(FeeSchedule.objects.count(), 0)
        self.assertEqual(FeeInstallment.objects.count(), 0)

    def test_d_zero_installment_rejected(self):
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("0.00", 5)),
            )
        self.assertEqual(FeeSchedule.objects.count(), 0)

    def test_e_negative_installment_rejected(self):
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("-100.00", 5)),
            )

    def test_f_empty_schedule_rejected(self):
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=[],
            )

    def test_g_due_today_without_past_reason(self):
        schedule = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 0)),
            expected_outstanding=Decimal("10000.00"),
        )
        inst = schedule.installments.get()
        self.assertEqual(inst.due_date, self.today)
        self.assertEqual(inst.past_due_date_reason, "")

    def test_h_future_due_date(self):
        schedule = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 10)),
            expected_outstanding=Decimal("10000.00"),
        )
        self.assertEqual(schedule.installments.get().due_date, self.today + timedelta(days=10))

    def test_i_past_due_without_reason_rejected(self):
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("10000.00", -2)),
            )

    def test_j_past_due_with_reason(self):
        schedule = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", -2, "Missed prior commitment")),
            expected_outstanding=Decimal("10000.00"),
        )
        self.assertEqual(
            schedule.installments.get().past_due_date_reason,
            "Missed prior commitment",
        )

    def test_k_same_date_deterministic_order(self):
        schedule = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=[
                {
                    "sequence": 2,
                    "amount": Decimal("3000.00"),
                    "due_date": self.today + timedelta(days=5),
                    "past_due_date_reason": "",
                    "remarks": "",
                },
                {
                    "sequence": 1,
                    "amount": Decimal("4000.00"),
                    "due_date": self.today + timedelta(days=5),
                    "past_due_date_reason": "",
                    "remarks": "",
                },
                {
                    "sequence": 3,
                    "amount": Decimal("3000.00"),
                    "due_date": self.today + timedelta(days=20),
                    "past_due_date_reason": "",
                    "remarks": "",
                },
            ],
            expected_outstanding=Decimal("10000.00"),
        )
        ordered = list(schedule.installments.order_by("due_date", "sequence", "id"))
        self.assertEqual([i.sequence for i in ordered], [1, 2, 3])
        self.assertEqual(ordered[0].amount, Decimal("4000.00"))

    def test_lmn_authorized_roles(self):
        mobiles = {
            self.director.username: "9876602202",
            self.admin.username: "9876602203",
            self.counsellor.username: "9876602204",
        }
        for user in (self.director, self.admin, self.counsellor):
            adm = make_admission(
                course=self.course,
                agreed_fee="8000.00",
                user=self.admin,
                student_name=f"Auth {user.username}",
                mobile=mobiles[user.username],
            )
            schedule = create_draft_fee_schedule(
                admission=adm,
                user=user,
                installments=_rows(("8000.00", 7)),
                expected_outstanding=Decimal("8000.00"),
            )
            self.assertEqual(schedule.created_by_id, user.pk)

    def test_o_unauthorized_manager_rejected(self):
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.manager,
                installments=_rows(("10000.00", 5)),
            )

    def test_p_fully_paid_rejected(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="5000.00",
            user=self.admin,
            student_name="Paid Student",
            mobile="9876602211",
        )
        record_payment(
            admission=adm,
            amount="5000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b22-full",
        )
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=adm,
                user=self.counsellor,
                installments=_rows(("1000.00", 5)),
            )

    def test_q_cancelled_rejected(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="9000.00",
            user=self.admin,
            student_name="Cancel Student",
            mobile="9876602212",
        )
        adm.status = AdmissionStatus.CANCELLED
        adm.save(update_fields=["status"])
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=adm,
                user=self.counsellor,
                installments=_rows(("9000.00", 5)),
            )

    def test_r_draft_revision_preserves_previous(self):
        first = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("4000.00", 5), ("6000.00", 20)),
            expected_outstanding=Decimal("10000.00"),
        )
        second = revise_draft_fee_schedule(
            admission=self.admission,
            user=self.admin,
            installments=_rows(("5000.00", 5), ("5000.00", 25)),
            revision_reason="Rebalanced installments",
            expected_previous_version=1,
            expected_outstanding=Decimal("10000.00"),
        )
        first.refresh_from_db()
        self.assertEqual(first.status, FeeScheduleStatus.SUPERSEDED)
        self.assertEqual(first.installments.count(), 2)
        self.assertEqual(first.installments.get(sequence=1).amount, Decimal("4000.00"))
        self.assertEqual(second.version, 2)
        self.assertEqual(second.status, FeeScheduleStatus.DRAFT)
        self.assertEqual(second.supersedes_id, first.pk)
        self.assertEqual(second.revision_reason, "Rebalanced installments")

    def test_s_revision_without_reason_rejected(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        with self.assertRaises(ValidationError):
            revise_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("9000.00", 5)),
                revision_reason="   ",
                expected_outstanding=Decimal("10000.00"),
            )

    def test_t_stale_outstanding_after_payment(self):
        with self.assertRaises(ValidationError) as ctx:
            # Simulate form opened at 10000 then payment collected.
            record_payment(
                admission=self.admission,
                amount="3000.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="b22-stale-pay",
            )
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("4000.00", 5), ("3000.00", 20), ("3000.00", 35)),
                expected_outstanding=Decimal("10000.00"),
            )
        self.assertIn("Outstanding balance changed", str(ctx.exception))
        self.assertEqual(FeeSchedule.objects.count(), 0)
        self.assertEqual(
            admission_financial_summary(self.admission)["outstanding"],
            Decimal("7000.00"),
        )

    def test_u_v_activation_fail_closed(self):
        schedule = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        self.assertFalse(schedule_activation_is_ready())
        with self.assertRaises(ValidationError) as ctx:
            activate_fee_schedule(schedule=schedule, user=self.director)
        message = str(ctx.exception).lower()
        self.assertIn("activation is unavailable", message)
        self.assertIn("b2a", message)
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.DRAFT)
        with override_settings(RECEIPT_ISSUANCE_ENABLED=True):
            # Env tampering must not open the gate.
            self.assertFalse(schedule_activation_is_ready())

    def test_w_audit_failure_rolls_back(self):
        with patch(
            "apps.finance.fee_schedules.emit_fee_schedule_audit",
            side_effect=RuntimeError("audit unavailable"),
        ):
            with self.assertRaises(RuntimeError):
                create_draft_fee_schedule(
                    admission=self.admission,
                    user=self.counsellor,
                    installments=_rows(("10000.00", 5)),
                    expected_outstanding=Decimal("10000.00"),
                )
        self.assertEqual(FeeSchedule.objects.count(), 0)
        self.assertEqual(FeeInstallment.objects.count(), 0)

    def test_y_duplicate_create_rejected(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("9000.00", 5)),
                expected_outstanding=Decimal("10000.00"),
            )
        self.assertEqual(FeeSchedule.objects.filter(status=FeeScheduleStatus.DRAFT).count(), 1)

    def test_z_historical_integrity(self):
        first = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("4000.00", 5), ("6000.00", 20)),
            expected_outstanding=Decimal("10000.00"),
        )
        snap_amount = first.installments.get(sequence=1).amount
        snap_due = first.installments.get(sequence=1).due_date
        revise_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 8)),
            revision_reason="Collapse to one installment",
            expected_previous_version=1,
            expected_outstanding=Decimal("10000.00"),
        )
        first.refresh_from_db()
        self.assertEqual(first.installments.get(sequence=1).amount, snap_amount)
        self.assertEqual(first.installments.get(sequence=1).due_date, snap_due)
        self.assertEqual(first.agreed_fee_snapshot, Decimal("15000.00"))

    def test_aa_payment_with_draft_present(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        pay = record_payment(
            admission=self.admission,
            amount="2000.00",
            mode=PaymentMode.UPI,
            user=self.admin,
            external_reference="UPI-B22",
            idempotency_key="b22-with-draft",
        )
        self.assertEqual(pay.status, PaymentStatus.POSTED)
        draft = current_draft_schedule(self.admission)
        self.assertEqual(draft.total_scheduled_amount, Decimal("10000.00"))
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)

    def test_ab_reversal_with_draft_present(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        pay = Payment.objects.get(admission=self.admission, status=PaymentStatus.POSTED)
        reverse_payment(payment=pay, user=self.director, reason="B22 reverse with draft")
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.REVERSED)
        draft = current_draft_schedule(self.admission)
        self.assertEqual(draft.status, FeeScheduleStatus.DRAFT)
        from apps.finance.services import payment_official_receipt

        receipt = payment_official_receipt(pay)
        if receipt is not None:
            self.assertEqual(receipt.status, "VOID")


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=True,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=True,
)
class FeeScheduleConfigViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.counsellor = make_user(username="b22v_cou", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="b22v_mgr", role=User.Role.MANAGER)
        self.admin = make_user(username="b22v_admin", role=User.Role.ADMIN)
        self.course = make_course(name="B22V Course", course_code="BV")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="12000.00",
            user=self.admin,
            student_name="View Student",
            mobile="9876602299",
        )
        record_payment(
            admission=self.admission,
            amount="2000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b22v-pay",
        )
        self.today = timezone.localdate()

    def _post_configure(self, user, *, amounts=("5000.00", "5000.00"), offsets=(5, 20), reason=""):
        self.client.force_login(user)
        data = {
            "expected_outstanding": "10000.00",
            "remarks": "",
            "installments-TOTAL_FORMS": str(len(amounts)),
            "installments-INITIAL_FORMS": "0",
            "installments-MIN_NUM_FORMS": "1",
            "installments-MAX_NUM_FORMS": "1000",
        }
        if reason:
            data["revision_reason"] = reason
            data["expected_previous_version"] = "1"
        for i, (amount, offset) in enumerate(zip(amounts, offsets)):
            data[f"installments-{i}-sequence"] = str(i + 1)
            data[f"installments-{i}-amount"] = amount
            data[f"installments-{i}-due_date"] = (
                self.today + timedelta(days=offset)
            ).isoformat()
            data[f"installments-{i}-past_due_date_reason"] = ""
            data[f"installments-{i}-remarks"] = ""
        return self.client.post(
            reverse("fee_schedule_configure", args=[self.admission.pk]),
            data,
        )

    def test_n_counsellor_can_configure_via_view(self):
        response = self._post_configure(self.counsellor)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(FeeSchedule.objects.filter(admission=self.admission).count(), 1)

    def test_o_manager_forbidden(self):
        response = self._post_configure(self.manager)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(FeeSchedule.objects.count(), 0)

    def test_u_direct_activation_rejected(self):
        self.client.force_login(self.counsellor)
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        schedule = current_draft_schedule(self.admission)
        response = self.client.post(
            reverse(
                "fee_schedule_activate",
                args=[self.admission.pk, schedule.pk],
            )
        )
        self.assertEqual(response.status_code, 302)
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.DRAFT)

    def test_x_cross_admission_activate_404(self):
        other = make_admission(
            course=self.course,
            agreed_fee="9000.00",
            user=self.admin,
            student_name="Other",
            mobile="9876602288",
        )
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        schedule = current_draft_schedule(self.admission)
        self.client.force_login(self.counsellor)
        response = self.client.post(
            reverse("fee_schedule_activate", args=[other.pk, schedule.pk])
        )
        self.assertEqual(response.status_code, 404)
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.DRAFT)

    def test_ac_stale_draft_display(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        record_payment(
            admission=self.admission,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b22v-stale",
        )
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("fee_schedule_detail", args=[self.admission.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "no longer match")
        self.assertContains(response, "DRAFT")

    def test_ad_fee_dues_actions_present(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revise Draft")
        self.assertContains(response, "View Installments")
        self.assertContains(response, "Total Outstanding")

    def test_admission_detail_schedule_section(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("admission_detail", args=[self.admission.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fee installment schedule")
        self.assertContains(response, "DRAFT v1")
        self.assertContains(response, SCHEDULE_ACTIVATION_BLOCKED_REASON.split()[0])


@override_settings(
    RECEIPT_ISSUANCE_ENABLED=True,
    RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
    RECEIPT_VOID_INTEGRATION_READY=True,
)
class FeeScheduleConfigAcceptanceExtraTests(TestCase):
    """B2.2A supplemental acceptance: stale version, e2e, edge eligibility."""

    def setUp(self):
        self.director = make_user(username="b22a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b22a_admin", role=User.Role.ADMIN)
        self.counsellor = make_user(username="b22a_cou", role=User.Role.COUNSELLOR)
        self.finance = make_user(username="b22a_fin", role=User.Role.FINANCE)
        self.course = make_course(name="B22A Course", course_code="BA")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.admin,
            student_name="B22A Student",
            mobile="9876602301",
        )
        record_payment(
            admission=self.admission,
            amount="5000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b22a-seed",
        )
        self.today = timezone.localdate()

    def test_past_due_whitespace_reason_rejected(self):
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("10000.00", -3, "   ")),
            )

    def test_zero_fee_admission_rejected(self):
        adm = make_admission(
            course=self.course,
            agreed_fee="0.00",
            user=self.admin,
            student_name="Zero Fee",
            mobile="9876602302",
        )
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=adm,
                user=self.counsellor,
                installments=_rows(("100.00", 5)),
            )

    def test_finance_role_cannot_configure(self):
        with self.assertRaises(ValidationError):
            create_draft_fee_schedule(
                admission=self.admission,
                user=self.finance,
                installments=_rows(("10000.00", 5)),
            )

    def test_stale_revision_version_rejected(self):
        create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("4000.00", 5), ("6000.00", 20)),
            expected_outstanding=Decimal("10000.00"),
        )
        revise_draft_fee_schedule(
            admission=self.admission,
            user=self.admin,
            installments=_rows(("5000.00", 5), ("5000.00", 15)),
            revision_reason="Admin revised first",
            expected_previous_version=1,
            expected_outstanding=Decimal("10000.00"),
        )
        with self.assertRaises(ValidationError) as ctx:
            revise_draft_fee_schedule(
                admission=self.admission,
                user=self.counsellor,
                installments=_rows(("7000.00", 5)),
                revision_reason="Stale counsellor revise",
                expected_previous_version=1,
                expected_outstanding=Decimal("10000.00"),
            )
        self.assertIn("changed by another user", str(ctx.exception).lower())
        self.assertEqual(
            FeeSchedule.objects.filter(
                admission=self.admission, status=FeeScheduleStatus.DRAFT
            ).count(),
            1,
        )
        current = current_draft_schedule(self.admission)
        self.assertEqual(current.version, 2)
        self.assertEqual(current.total_scheduled_amount, Decimal("10000.00"))

    def test_director_activation_view_rejected(self):
        schedule = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("10000.00", 5)),
            expected_outstanding=Decimal("10000.00"),
        )
        client = Client()
        client.force_login(self.director)
        response = client.post(
            reverse("fee_schedule_activate", args=[self.admission.pk, schedule.pk])
        )
        self.assertEqual(response.status_code, 302)
        schedule.refresh_from_db()
        self.assertEqual(schedule.status, FeeScheduleStatus.DRAFT)

    def test_e2e_draft_payment_revise_activate_reverse(self):
        from apps.finance.fee_schedules import draft_is_stale
        from apps.finance.services import payment_official_receipt

        v1 = create_draft_fee_schedule(
            admission=self.admission,
            user=self.counsellor,
            installments=_rows(("4000.00", 5), ("3000.00", 20), ("2000.00", 35)),
            expected_outstanding=Decimal("10000.00"),
        )
        self.assertEqual(v1.total_scheduled_amount, Decimal("9000.00"))
        self.assertEqual(
            v1.outstanding_baseline_snapshot - v1.total_scheduled_amount,
            Decimal("1000.00"),
        )

        pay2 = record_payment(
            admission=self.admission,
            amount="3000.00",
            mode=PaymentMode.UPI,
            user=self.admin,
            external_reference="UPI-B22A",
            idempotency_key="b22a-e2e-pay2",
        )
        summary = admission_financial_summary(self.admission)
        self.assertEqual(summary["total_paid"], Decimal("8000.00"))
        self.assertEqual(summary["outstanding"], Decimal("7000.00"))
        self.assertTrue(draft_is_stale(v1, summary=summary))
        v1.refresh_from_db()
        self.assertEqual(v1.outstanding_baseline_snapshot, Decimal("10000.00"))
        self.assertEqual(v1.status, FeeScheduleStatus.DRAFT)

        v2 = revise_draft_fee_schedule(
            admission=self.admission,
            user=self.admin,
            installments=_rows(("3000.00", 5), ("3000.00", 20)),
            revision_reason="Realigned after payment",
            expected_previous_version=1,
            expected_outstanding=Decimal("7000.00"),
        )
        self.assertEqual(v2.version, 2)
        self.assertEqual(v2.total_scheduled_amount, Decimal("6000.00"))
        self.assertEqual(
            v2.outstanding_baseline_snapshot - v2.total_scheduled_amount,
            Decimal("1000.00"),
        )
        v1.refresh_from_db()
        self.assertEqual(v1.status, FeeScheduleStatus.SUPERSEDED)
        self.assertEqual(v1.total_scheduled_amount, Decimal("9000.00"))

        with self.assertRaises(ValidationError):
            activate_fee_schedule(schedule=v2, user=self.director)
        v2.refresh_from_db()
        self.assertEqual(v2.status, FeeScheduleStatus.DRAFT)

        reverse_payment(payment=pay2, user=self.director, reason="B22A e2e reverse")
        pay2.refresh_from_db()
        self.assertEqual(pay2.status, PaymentStatus.REVERSED)
        summary_after = admission_financial_summary(self.admission)
        self.assertEqual(summary_after["total_paid"], Decimal("5000.00"))
        self.assertEqual(summary_after["outstanding"], Decimal("10000.00"))
        v1.refresh_from_db()
        v2.refresh_from_db()
        self.assertEqual(v1.status, FeeScheduleStatus.SUPERSEDED)
        self.assertEqual(v2.status, FeeScheduleStatus.DRAFT)
        self.assertEqual(v1.total_scheduled_amount, Decimal("9000.00"))
        self.assertEqual(v2.total_scheduled_amount, Decimal("6000.00"))
        receipt = payment_official_receipt(pay2)
        if receipt is not None:
            self.assertEqual(receipt.status, "VOID")

