"""P019-B3 Faculty Compensation entitlement approval tests."""

from datetime import date
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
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
    approve_entitlement,
    cancel_approved_entitlement,
    create_entitlement_draft,
    reject_entitlement,
    reopen_rejected_entitlement,
    submit_entitlement,
)
from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationApprovalHistory,
    FacultyCompensationEntitlement,
    Payment,
)


def _course(name, code):
    course, _ = Course.objects.get_or_create(
        name=name, defaults={"course_code": code, "is_active": True}
    )
    if not course.course_code:
        course.course_code = code
        course.save(update_fields=["course_code"])
    return course


class FacultyCompensationB3Base(TestCase):
    def setUp(self):
        self.director = make_user(username="fce3_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fce3_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fce3_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fce3_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fce3_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="FC3", name="FCE3 Centre A")
        self.centre_b = create_centre(actor=self.director, code="FC4", name="FCE3 Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.accountant, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.admin, centre=self.centre_a, make_default=True
        )
        self.course = _course("Spoken English", "SE")
        self.faculty = Faculty.objects.create(
            name="B3 Trainer", mobile="9000666001", is_active=True
        )
        self.faculty.courses.add(self.course)
        agreement = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course,
            scheme="FIXED",
            fixed_amount="10000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.agreement = activate_agreement(actor=self.director, agreement=agreement)

    def _pending(self, *, actor=None, period_start=None, period_end=None):
        actor = actor or self.manager
        start = period_start or date(2026, 2, 1)
        end = period_end or date(2026, 2, 28)
        draft = create_entitlement_draft(
            actor=actor,
            agreement=self.agreement,
            period_start=start,
            period_end=end,
        )
        return submit_entitlement(actor=actor, entitlement=draft)


class FacultyCompensationApprovalTests(FacultyCompensationB3Base):
    def test_admin_approves_manager_submission(self):
        pending = self._pending()
        approved = approve_entitlement(actor=self.admin, entitlement=pending)
        self.assertEqual(
            approved.approval_status, FacultyCompensationEntitlement.ApprovalStatus.APPROVED
        )
        self.assertEqual(approved.approved_by_id, self.admin.pk)
        self.assertIsNotNone(approved.approved_at)
        self.assertTrue(
            FacultyCompensationApprovalHistory.objects.filter(
                entitlement=approved, event_type="APPROVED"
            ).exists()
        )

    def test_self_approval_blocked_for_creator_and_submitter(self):
        pending = self._pending(actor=self.director)
        with self.assertRaises(ValidationError):
            approve_entitlement(actor=self.director, entitlement=pending)
        with self.assertRaises(ValidationError):
            reject_entitlement(
                actor=self.director, entitlement=pending, reason="self reject"
            )
        # Different Director/Admin may decide.
        approved = approve_entitlement(actor=self.admin, entitlement=pending)
        self.assertEqual(approved.approval_status, "APPROVED")

    def test_manager_and_finance_cannot_approve(self):
        pending = self._pending()
        with self.assertRaises(ValidationError):
            approve_entitlement(actor=self.manager, entitlement=pending)
        with self.assertRaises(ValidationError):
            approve_entitlement(actor=self.accountant, entitlement=pending)

    def test_reject_reopen_resubmit(self):
        pending = self._pending()
        rejected = reject_entitlement(
            actor=self.admin, entitlement=pending, reason="Incorrect period"
        )
        self.assertEqual(rejected.approval_status, "REJECTED")
        self.assertEqual(rejected.rejection_reason, "Incorrect period")
        reopened = reopen_rejected_entitlement(
            actor=self.manager, entitlement=rejected, reason="fix period"
        )
        self.assertEqual(reopened.approval_status, "DRAFT")
        resubmitted = submit_entitlement(actor=self.manager, entitlement=reopened)
        self.assertEqual(resubmitted.approval_status, "PENDING_APPROVAL")
        self.assertEqual(resubmitted.submission_version, 2)

    def test_cancel_approved_unpaid(self):
        pending = self._pending(period_start=date(2026, 3, 1), period_end=date(2026, 3, 31))
        approved = approve_entitlement(actor=self.admin, entitlement=pending)
        cancelled = cancel_approved_entitlement(
            actor=self.director, entitlement=approved, reason="Contract ended"
        )
        self.assertEqual(cancelled.approval_status, "CANCELLED")
        self.assertEqual(cancelled.cancellation_reason, "Contract ended")

    def test_financial_separation(self):
        before_e = Expense.objects.count()
        before_p = Payment.objects.count()
        before_ep = ExpensePayment.objects.count()
        pending = self._pending(period_start=date(2026, 4, 1), period_end=date(2026, 4, 30))
        approve_entitlement(actor=self.admin, entitlement=pending)
        self.assertEqual(Expense.objects.count(), before_e)
        self.assertEqual(Payment.objects.count(), before_p)
        self.assertEqual(ExpensePayment.objects.count(), before_ep)

    def test_views_permissions(self):
        pending = self._pending(period_start=date(2026, 5, 1), period_end=date(2026, 5, 31))
        approve_url = reverse("faculty_compensation_entitlement_approve", args=[pending.pk])
        detail_url = reverse("faculty_compensation_entitlement_detail", args=[pending.pk])

        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(approve_url).status_code, 403)

        self.client.force_login(self.admin)
        resp = self.client.post(approve_url)
        self.assertEqual(resp.status_code, 302)
        pending.refresh_from_db()
        self.assertEqual(pending.approval_status, "APPROVED")

        self.client.force_login(self.counsellor)
        self.assertEqual(self.client.get(detail_url).status_code, 403)

    def test_migration_0021_present(self):
        self.assertTrue(
            Path(
                "apps/finance/migrations/0021_faculty_compensation_entitlement_approval.py"
            ).exists()
        )
        self.assertFalse(
            FacultyCompensationEntitlement._meta.get_field("approved_by").null is False
        )
        self.assertIn("REOPENED", FacultyCompensationApprovalHistory.EventType.values)
