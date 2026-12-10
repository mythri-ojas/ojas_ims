"""P017-B2.1 FeeSchedule / FeeInstallment database foundation tests (A–X)."""

from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.models import FeeInstallment, FeeSchedule, Payment
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import FeeScheduleStatus, PaymentMode
from common.permissions import can_configure_fee_schedules, can_collect_payments


def _make_schedule(
    *,
    admission,
    user,
    version=1,
    status=FeeScheduleStatus.DRAFT,
    agreed="15000.00",
    paid="5000.00",
    outstanding="10000.00",
    total_scheduled="9000.00",
    supersedes=None,
    revision_reason="",
    baseline_last_payment=None,
    **extra,
):
    return FeeSchedule.objects.create(
        admission=admission,
        version=version,
        status=status,
        supersedes=supersedes,
        revision_reason=revision_reason,
        agreed_fee_snapshot=Decimal(agreed),
        valid_paid_baseline_snapshot=Decimal(paid),
        outstanding_baseline_snapshot=Decimal(outstanding),
        total_scheduled_amount=Decimal(total_scheduled),
        baseline_last_payment=baseline_last_payment,
        created_by=user,
        updated_by=user,
        **extra,
    )


class FeeScheduleModelTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="fs_admin", role=User.Role.ADMIN)
        self.counsellor = make_user(username="fs_cou", role=User.Role.COUNSELLOR)
        self.manager = make_user(username="fs_mgr", role=User.Role.MANAGER)
        self.course = make_course(name="Schedule Course", course_code="SC")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="15000.00",
            user=self.manager,
            student_name="Schedule Student",
            mobile="9876601001",
        )

    def test_scenario_a_create_valid_schedule(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        self.assertEqual(schedule.admission_id, self.admission.pk)
        self.assertEqual(schedule.version, 1)
        self.assertEqual(schedule.status, FeeScheduleStatus.DRAFT)
        self.assertEqual(schedule.outstanding_baseline_snapshot, Decimal("10000.00"))

    def test_scenario_b_create_multiple_installments(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        today = timezone.localdate()
        rows = [
            FeeInstallment.objects.create(
                schedule=schedule,
                sequence=1,
                amount=Decimal("4000.00"),
                due_date=today + timedelta(days=5),
                created_by=self.counsellor,
            ),
            FeeInstallment.objects.create(
                schedule=schedule,
                sequence=2,
                amount=Decimal("3000.00"),
                due_date=today + timedelta(days=20),
                created_by=self.counsellor,
            ),
            FeeInstallment.objects.create(
                schedule=schedule,
                sequence=3,
                amount=Decimal("2000.00"),
                due_date=today + timedelta(days=35),
                created_by=self.counsellor,
            ),
        ]
        self.assertEqual(len(rows), 3)
        self.assertEqual(schedule.installments.count(), 3)

    def test_scenario_c_reject_negative_amount(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        inst = FeeInstallment(
            schedule=schedule,
            sequence=1,
            amount=Decimal("-1.00"),
            due_date=timezone.localdate(),
            created_by=self.counsellor,
        )
        with self.assertRaises(ValidationError):
            inst.full_clean()

    def test_scenario_d_reject_zero_amount(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        inst = FeeInstallment(
            schedule=schedule,
            sequence=1,
            amount=Decimal("0.00"),
            due_date=timezone.localdate(),
            created_by=self.counsellor,
        )
        with self.assertRaises(ValidationError):
            inst.full_clean()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeeInstallment.objects.create(
                    schedule=schedule,
                    sequence=1,
                    amount=Decimal("0.00"),
                    due_date=timezone.localdate(),
                    created_by=self.counsellor,
                )

    def test_scenario_e_reject_invalid_sequence(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        inst = FeeInstallment(
            schedule=schedule,
            sequence=0,
            amount=Decimal("1000.00"),
            due_date=timezone.localdate(),
            created_by=self.counsellor,
        )
        with self.assertRaises(ValidationError):
            inst.full_clean()

    def test_scenario_f_reject_duplicate_sequence(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=1,
            amount=Decimal("1000.00"),
            due_date=timezone.localdate(),
            created_by=self.counsellor,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FeeInstallment.objects.create(
                    schedule=schedule,
                    sequence=1,
                    amount=Decimal("2000.00"),
                    due_date=timezone.localdate() + timedelta(days=1),
                    created_by=self.counsellor,
                )

    def test_scenario_g_allow_same_due_date(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        due = timezone.localdate() + timedelta(days=10)
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=1,
            amount=Decimal("4000.00"),
            due_date=due,
            created_by=self.counsellor,
        )
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=2,
            amount=Decimal("3000.00"),
            due_date=due,
            created_by=self.counsellor,
        )
        self.assertEqual(schedule.installments.filter(due_date=due).count(), 2)

    def test_scenario_h_deterministic_ordering(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        due_a = timezone.localdate() + timedelta(days=15)
        due_b = timezone.localdate() + timedelta(days=30)
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=2,
            amount=Decimal("3000.00"),
            due_date=due_a,
            created_by=self.counsellor,
        )
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=1,
            amount=Decimal("4000.00"),
            due_date=due_a,
            created_by=self.counsellor,
        )
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=3,
            amount=Decimal("2000.00"),
            due_date=due_b,
            created_by=self.counsellor,
        )
        ordered = list(
            schedule.installments.order_by("due_date", "sequence", "id").values_list(
                "sequence", flat=True
            )
        )
        self.assertEqual(ordered, [1, 2, 3])

    def test_scenario_i_separate_versions(self):
        v1 = _make_schedule(
            admission=self.admission,
            user=self.counsellor,
            version=1,
            status=FeeScheduleStatus.SUPERSEDED,
        )
        v2 = _make_schedule(
            admission=self.admission,
            user=self.counsellor,
            version=2,
            status=FeeScheduleStatus.ACTIVE,
            supersedes=v1,
            revision_reason="Student requested revised dates.",
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        self.assertEqual(FeeSchedule.objects.filter(admission=self.admission).count(), 2)
        self.assertEqual(v2.supersedes_id, v1.pk)

    def test_scenario_j_reject_duplicate_version(self):
        _make_schedule(admission=self.admission, user=self.counsellor, version=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                _make_schedule(admission=self.admission, user=self.counsellor, version=1)

    def test_scenario_k_one_active_schedule_constraint(self):
        _make_schedule(
            admission=self.admission,
            user=self.counsellor,
            version=1,
            status=FeeScheduleStatus.ACTIVE,
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                _make_schedule(
                    admission=self.admission,
                    user=self.counsellor,
                    version=2,
                    status=FeeScheduleStatus.ACTIVE,
                    revision_reason="Second active should fail.",
                    activated_at=timezone.now(),
                    activated_by=self.admin,
                )

    def test_scenario_l_preserve_superseded(self):
        v1 = _make_schedule(
            admission=self.admission,
            user=self.counsellor,
            version=1,
            status=FeeScheduleStatus.SUPERSEDED,
            superseded_at=timezone.now(),
        )
        _make_schedule(
            admission=self.admission,
            user=self.counsellor,
            version=2,
            status=FeeScheduleStatus.ACTIVE,
            supersedes=v1,
            revision_reason="Revised installment plan.",
            activated_at=timezone.now(),
            activated_by=self.admin,
        )
        v1.refresh_from_db()
        self.assertEqual(v1.status, FeeScheduleStatus.SUPERSEDED)
        self.assertTrue(FeeSchedule.objects.filter(pk=v1.pk).exists())

    def test_scenario_m_invalid_previous_schedule_relationship(self):
        other = make_admission(
            course=self.course,
            agreed_fee="12000.00",
            user=self.manager,
            student_name="Other Student",
            mobile="9876601002",
        )
        foreign = _make_schedule(admission=other, user=self.counsellor, version=1)
        schedule = FeeSchedule(
            admission=self.admission,
            version=2,
            status=FeeScheduleStatus.DRAFT,
            supersedes=foreign,
            revision_reason="Trying wrong admission prior.",
            agreed_fee_snapshot=Decimal("15000.00"),
            valid_paid_baseline_snapshot=Decimal("5000.00"),
            outstanding_baseline_snapshot=Decimal("10000.00"),
            total_scheduled_amount=Decimal("9000.00"),
            created_by=self.counsellor,
        )
        with self.assertRaises(ValidationError) as ctx:
            schedule.full_clean()
        self.assertIn("supersedes", ctx.exception.message_dict)

    def test_scenario_n_mandatory_revision_reason(self):
        prior = _make_schedule(
            admission=self.admission,
            user=self.counsellor,
            version=1,
            status=FeeScheduleStatus.SUPERSEDED,
        )
        schedule = FeeSchedule(
            admission=self.admission,
            version=2,
            status=FeeScheduleStatus.DRAFT,
            supersedes=prior,
            revision_reason="   ",
            agreed_fee_snapshot=Decimal("15000.00"),
            valid_paid_baseline_snapshot=Decimal("5000.00"),
            outstanding_baseline_snapshot=Decimal("10000.00"),
            total_scheduled_amount=Decimal("9000.00"),
            created_by=self.counsellor,
        )
        with self.assertRaises(ValidationError) as ctx:
            schedule.full_clean()
        self.assertIn("revision_reason", ctx.exception.message_dict)

    def test_scenario_o_decimal_precision(self):
        schedule = _make_schedule(
            admission=self.admission,
            user=self.counsellor,
            agreed="15000.50",
            paid="100.25",
            outstanding="14900.25",
            total_scheduled="100.00",
        )
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=1,
            amount=Decimal("100.00"),
            due_date=timezone.localdate(),
            created_by=self.counsellor,
        )
        schedule.refresh_from_db()
        self.assertEqual(schedule.agreed_fee_snapshot, Decimal("15000.50"))
        self.assertEqual(schedule.valid_paid_baseline_snapshot, Decimal("100.25"))

    def test_scenario_p_protective_relationships(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        FeeInstallment.objects.create(
            schedule=schedule,
            sequence=1,
            amount=Decimal("1000.00"),
            due_date=timezone.localdate(),
            created_by=self.counsellor,
        )
        with self.assertRaises(Exception):
            self.admission.delete()
        with self.assertRaises(Exception):
            schedule.delete()

    def test_scenario_q_admissions_without_schedules_valid(self):
        self.assertFalse(FeeSchedule.objects.filter(admission=self.admission).exists())
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admission_detail", kwargs={"pk": self.admission.pk}))
        self.assertEqual(response.status_code, 200)

    def test_scenario_r_no_automatic_historical_schedules(self):
        make_admission(
            course=self.course,
            agreed_fee="8000.00",
            user=self.manager,
            student_name="No Schedule Auto",
            mobile="9876601003",
        )
        self.assertEqual(FeeSchedule.objects.count(), 0)
        self.assertEqual(FeeInstallment.objects.count(), 0)

    def test_scenario_u_fee_dues_listing_unchanged(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("fee_dues_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pending Fee Admissions")
        self.assertNotContains(response, "Configure Fee Schedule")
        self.assertNotContains(response, "Add Installment")

    def test_scenario_v_payment_workflow_unchanged(self):
        pay = record_payment(
            admission=self.admission,
            amount="2000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="fs-v-pay",
        )
        self.assertEqual(pay.amount, Decimal("2000.00"))
        self.assertEqual(Payment.objects.filter(admission=self.admission).count(), 1)

    def test_scenario_w_past_due_dates_structurally_allowed(self):
        schedule = _make_schedule(admission=self.admission, user=self.counsellor)
        past = timezone.localdate() - timedelta(days=3)
        inst = FeeInstallment.objects.create(
            schedule=schedule,
            sequence=1,
            amount=Decimal("1500.00"),
            due_date=past,
            past_due_date_reason="Student already overdue before schedule capture.",
            created_by=self.counsellor,
        )
        self.assertEqual(inst.due_date, past)
        self.assertTrue(inst.past_due_date_reason)

    def test_scenario_x_allocation_models_exist_activation_still_blocked(self):
        from django.apps import apps

        from apps.finance.fee_schedules import schedule_activation_is_ready

        self.assertFalse(apps.is_installed("apps.finance.allocations"))
        model_names = {m.__name__ for m in apps.get_app_config("finance").get_models()}
        self.assertIn("FeeSchedule", model_names)
        self.assertIn("FeeInstallment", model_names)
        # P017-B2.3 introduced allocation/baseline models; activation remains blocked.
        self.assertIn("PaymentAllocation", model_names)
        self.assertIn("FeeScheduleBaselinePayment", model_names)
        # P017-B3.1 introduced fee follow-up foundation models (no operational services).
        self.assertIn("FeeFollowUp", model_names)
        self.assertFalse(schedule_activation_is_ready())
        self.assertTrue(can_configure_fee_schedules(self.counsellor))
        self.assertFalse(can_collect_payments(self.counsellor))
        self.assertFalse(can_configure_fee_schedules(self.manager))

    def test_baseline_snapshot_consistency_validation(self):
        schedule = FeeSchedule(
            admission=self.admission,
            version=1,
            status=FeeScheduleStatus.DRAFT,
            agreed_fee_snapshot=Decimal("15000.00"),
            valid_paid_baseline_snapshot=Decimal("5000.00"),
            outstanding_baseline_snapshot=Decimal("9999.00"),
            total_scheduled_amount=Decimal("1000.00"),
            created_by=self.counsellor,
        )
        with self.assertRaises(ValidationError) as ctx:
            schedule.full_clean()
        self.assertIn("outstanding_baseline_snapshot", ctx.exception.message_dict)

    def test_review_required_independent_of_active_lifecycle(self):
        schedule = _make_schedule(
            admission=self.admission,
            user=self.counsellor,
            status=FeeScheduleStatus.ACTIVE,
            activated_at=timezone.now(),
            activated_by=self.admin,
            review_required=True,
            review_reason="Fee decrease after schedule activation.",
            review_flagged_at=timezone.now(),
        )
        self.assertEqual(schedule.status, FeeScheduleStatus.ACTIVE)
        self.assertTrue(schedule.review_required)


class FeeScheduleMigrationSmokeTests(TransactionTestCase):
    """Scenario S/T-style smoke: models usable after migrate in isolated test DB."""

    def test_scenario_s_t_tables_exist_and_start_empty_for_new_rows(self):
        self.assertEqual(FeeSchedule.objects.count(), 0)
        self.assertEqual(FeeInstallment.objects.count(), 0)
        manager = make_user(username="fs_mig_mgr", role=User.Role.MANAGER)
        counsellor = make_user(username="fs_mig_cou", role=User.Role.COUNSELLOR)
        course = make_course(name="Mig Course", course_code="MG")
        admission = make_admission(
            course=course,
            agreed_fee="10000.00",
            user=manager,
            student_name="Mig Student",
            mobile="9876601999",
        )
        schedule = _make_schedule(
            admission=admission,
            user=counsellor,
            agreed="10000.00",
            paid="0.00",
            outstanding="10000.00",
            total_scheduled="0.00",
        )
        self.assertIsNotNone(schedule.pk)
