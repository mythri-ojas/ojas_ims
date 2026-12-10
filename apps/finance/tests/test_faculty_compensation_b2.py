"""P019-B2 Faculty Compensation entitlement drafting tests."""

from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.batches.models import Batch
from apps.batches.services import save_new_batch
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    create_entitlement_draft,
    revise_entitlement_draft,
    submit_entitlement,
    withdraw_entitlement,
)
from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationApprovalHistory,
    FacultyCompensationEntitlement,
    FacultyCompensationEntitlementSequence,
    Payment,
)
from common.choices import AdmissionStatus, BatchStatus, PaymentMode, PaymentStatus


def _course(name, code):
    course, _ = Course.objects.get_or_create(
        name=name, defaults={"course_code": code, "is_active": True}
    )
    if not course.course_code:
        course.course_code = code
        course.save(update_fields=["course_code"])
    return course


def _faculty(name="Trainer Ent", mobile="9000222001", courses=None):
    faculty = Faculty.objects.create(name=name, mobile=mobile, is_active=True)
    if courses:
        faculty.courses.add(*courses)
    return faculty


class FacultyCompensationB2Base(TestCase):
    def setUp(self):
        self.director = make_user(username="fce_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fce_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fce_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fce_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fce_coun", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="FCE", name="FCE Centre A")
        self.centre_b = create_centre(actor=self.director, code="FCF", name="FCE Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.accountant, centre=self.centre_a, make_default=True
        )
        self.course_se = _course("Spoken English", "SE")
        self.course_py = _course("Python", "PY")
        self.faculty = _faculty(courses=[self.course_se, self.course_py])
        self.fixed_agreement = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="10000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.fixed_agreement = activate_agreement(
            actor=self.director, agreement=self.fixed_agreement
        )
        self.percent_agreement = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_py,
            scheme="PERCENT_COLLECTIONS",
            percent_rate="40.00",
            effective_from=date(2026, 1, 1),
        )
        self.percent_agreement = activate_agreement(
            actor=self.director, agreement=self.percent_agreement
        )

    def _batch_for(self, course):
        batch = Batch(
            course=course,
            faculty=self.faculty,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 6, 30),
            start_time=time(10, 0),
            end_time=time(12, 0),
            status=BatchStatus.ONGOING,
            max_capacity=20,
            created_by=self.director,
            updated_by=self.director,
        )
        return save_new_batch(batch)

    def _posted_payment(self, *, batch, amount, payment_date, payment_number, status=None):
        admission = Admission(
            student_name=f"Student {payment_number}",
            mobile=f"98765{payment_number[-4:]}",
            course=batch.course,
            batch=batch,
            admission_date=payment_date,
            agreed_fee=Decimal("50000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.director,
            updated_by=self.director,
        )
        admission = save_new_admission(admission)
        return Payment.objects.create(
            payment_number=payment_number,
            admission=admission,
            batch_at_payment=batch,
            amount=Decimal(amount),
            payment_date=payment_date,
            mode=PaymentMode.CASH,
            status=status or PaymentStatus.POSTED,
            collected_by=self.accountant,
        )


class FacultyCompensationEntitlementCalcTests(FacultyCompensationB2Base):
    def test_fixed_draft_and_submit_allocates_fce(self):
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=self.fixed_agreement,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
        )
        self.assertEqual(draft.approval_status, FacultyCompensationEntitlement.ApprovalStatus.DRAFT)
        self.assertIsNone(draft.entitlement_number)
        self.assertEqual(draft.calculated_amount, Decimal("10000.00"))
        self.assertEqual(draft.base_collections_amount, Decimal("0.00"))
        self.assertEqual(draft.scheme_snapshot, "FIXED")

        submitted = submit_entitlement(actor=self.manager, entitlement=draft)
        self.assertEqual(
            submitted.approval_status,
            FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL,
        )
        self.assertTrue(submitted.entitlement_number.startswith("FCE-"))
        self.assertEqual(submitted.submission_version, 1)
        events = list(
            FacultyCompensationApprovalHistory.objects.filter(entitlement=submitted).values_list(
                "event_type", flat=True
            )
        )
        self.assertEqual(events, ["CREATED", "SUBMITTED"])

    def test_percent_uses_posted_attributed_only(self):
        batch = self._batch_for(self.course_py)
        self._posted_payment(
            batch=batch, amount="10000.00", payment_date=date(2026, 3, 10), payment_number="PAY-FCE-1001"
        )
        self._posted_payment(
            batch=batch, amount="5000.00", payment_date=date(2026, 3, 12), payment_number="PAY-FCE-1002"
        )
        # Outside period
        self._posted_payment(
            batch=batch, amount="9000.00", payment_date=date(2026, 4, 1), payment_number="PAY-FCE-1003"
        )
        # NULL attribution excluded
        orphan_adm = Admission(
            student_name="Orphan",
            mobile="9876511999",
            course=self.course_py,
            batch=batch,
            admission_date=date(2026, 3, 5),
            agreed_fee=Decimal("20000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=self.director,
            updated_by=self.director,
        )
        orphan_adm = save_new_admission(orphan_adm)
        Payment.objects.create(
            payment_number="PAY-FCE-1004",
            admission=orphan_adm,
            batch_at_payment=None,
            amount=Decimal("8000.00"),
            payment_date=date(2026, 3, 11),
            mode=PaymentMode.CASH,
            status=PaymentStatus.POSTED,
            collected_by=self.accountant,
        )
        # REVERSED excluded
        from apps.finance.services import reverse_payment

        rev = self._posted_payment(
            batch=batch, amount="7000.00", payment_date=date(2026, 3, 13), payment_number="PAY-FCE-1005"
        )
        reverse_payment(payment=rev, user=self.director, reason="test reverse for entitlement base")

        draft = create_entitlement_draft(
            actor=self.accountant,
            agreement=self.percent_agreement,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
        )
        # 40% of 15000 = 6000
        self.assertEqual(draft.base_collections_amount, Decimal("15000.00"))
        self.assertEqual(draft.calculated_amount, Decimal("6000.00"))
        self.assertEqual(draft.percent_rate_snapshot, Decimal("40.00"))
        self.assertIsNotNone(draft.base_payment_frontier)

    def test_percent_zero_base_rejected(self):
        with self.assertRaises(ValidationError):
            create_entitlement_draft(
                actor=self.director,
                agreement=self.percent_agreement,
                period_start=date(2026, 5, 1),
                period_end=date(2026, 5, 31),
            )

    def test_inactive_agreement_rejected(self):
        draft_ag = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="2000",
            effective_from=date(2027, 1, 1),
        )
        with self.assertRaises(ValidationError):
            create_entitlement_draft(
                actor=self.director,
                agreement=draft_ag,
                period_start=date(2027, 1, 1),
                period_end=date(2027, 1, 31),
            )

    def test_revise_submit_withdraw_cycle(self):
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=self.fixed_agreement,
            period_start=date(2026, 6, 1),
            period_end=date(2026, 6, 30),
            notes="first",
        )
        revised = revise_entitlement_draft(
            actor=self.manager,
            entitlement=draft,
            period_start=date(2026, 6, 1),
            period_end=date(2026, 6, 15),
            notes="revised",
        )
        self.assertEqual(revised.notes, "revised")
        self.assertEqual(revised.period_end, date(2026, 6, 15))
        pending = submit_entitlement(actor=self.manager, entitlement=revised)
        self.assertEqual(
            pending.approval_status,
            FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL,
        )
        number = pending.entitlement_number
        withdrawn = withdraw_entitlement(
            actor=self.manager, entitlement=pending, reason="needs adjustment"
        )
        self.assertEqual(
            withdrawn.approval_status, FacultyCompensationEntitlement.ApprovalStatus.DRAFT
        )
        self.assertEqual(withdrawn.entitlement_number, number)
        resubmit = submit_entitlement(actor=self.manager, entitlement=withdrawn)
        self.assertEqual(resubmit.submission_version, 2)
        self.assertEqual(resubmit.entitlement_number, number)

    def test_idempotent_create(self):
        first = create_entitlement_draft(
            actor=self.director,
            agreement=self.fixed_agreement,
            period_start=date(2026, 7, 1),
            period_end=date(2026, 7, 31),
            idempotency_key="fce-idem-1",
        )
        second = create_entitlement_draft(
            actor=self.director,
            agreement=self.fixed_agreement,
            period_start=date(2026, 8, 1),
            period_end=date(2026, 8, 31),
            idempotency_key="fce-idem-1",
        )
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(second.period_start, date(2026, 7, 1))

    def test_financial_separation(self):
        before_e = Expense.objects.count()
        before_p = Payment.objects.count()
        before_ep = ExpensePayment.objects.count()
        create_entitlement_draft(
            actor=self.director,
            agreement=self.fixed_agreement,
            period_start=date(2026, 9, 1),
            period_end=date(2026, 9, 30),
        )
        self.assertEqual(Expense.objects.count(), before_e)
        self.assertEqual(Payment.objects.count(), before_p)
        self.assertEqual(ExpensePayment.objects.count(), before_ep)


class FacultyCompensationEntitlementPermissionTests(FacultyCompensationB2Base):
    def test_roles_and_centre_isolation(self):
        other = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_b,
            course=self.course_se,
            scheme="FIXED",
            fixed_amount="3000",
            effective_from=date(2026, 1, 1),
        )
        other = activate_agreement(actor=self.director, agreement=other)
        row = create_entitlement_draft(
            actor=self.director,
            agreement=other,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
        )
        list_url = reverse("faculty_compensation_entitlement_list")
        detail_url = reverse("faculty_compensation_entitlement_detail", args=[row.pk])
        create_url = reverse("faculty_compensation_entitlement_create")

        self.client.force_login(self.counsellor)
        self.assertEqual(self.client.get(list_url).status_code, 403)

        self.client.force_login(self.accountant)
        self.assertEqual(self.client.get(list_url).status_code, 200)
        self.assertEqual(self.client.get(create_url).status_code, 200)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

        self.client.force_login(self.director)
        self.assertEqual(self.client.get(detail_url).status_code, 200)
        self.assertContains(self.client.get(list_url), "not a payout")

    def test_counsellor_cannot_draft_via_service(self):
        with self.assertRaises(ValidationError):
            create_entitlement_draft(
                actor=self.counsellor,
                agreement=self.fixed_agreement,
                period_start=date(2026, 2, 1),
                period_end=date(2026, 2, 28),
            )

    def test_orm_register_bounded(self):
        for i in range(20):
            create_entitlement_draft(
                actor=self.director,
                agreement=self.fixed_agreement,
                period_start=date(2026, 1, 1) + timedelta(days=i),
                period_end=date(2026, 1, 1) + timedelta(days=i),
            )
        self.client.force_login(self.director)
        with CaptureQueriesContext(connection) as ctx:
            resp = self.client.get(reverse("faculty_compensation_entitlement_list"))
        self.assertEqual(resp.status_code, 200)
        self.assertLessEqual(len(ctx), 30)


class FacultyCompensationEntitlementMigrationTests(TestCase):
    def test_migration_and_models_present(self):
        self.assertTrue(
            Path(
                "apps/finance/migrations/0020_faculty_compensation_entitlement_foundation.py"
            ).exists()
        )
        self.assertTrue(FacultyCompensationEntitlement._meta.db_table)
        self.assertTrue(FacultyCompensationEntitlementSequence._meta.db_table)
        self.assertTrue(FacultyCompensationApprovalHistory._meta.db_table)
