"""P019-B3A consolidated acceptance for faculty compensation entitlement approval."""

from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance import models as finance_models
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
    Payment,
)
from apps.finance.tests._faculty_compensation_b3a_scenario_defs import build_scenarios
from common.permissions import can_approve_faculty_compensation_entitlements


class _Ctx:
    def __init__(self, test: "FacultyCompensationB3AAcceptanceTests"):
        self.test = test
        for name in (
            "director",
            "admin",
            "manager",
            "accountant",
            "counsellor",
            "pending_other",
            "pending_for_admin",
            "approved",
            "approved_for_cancel_ui",
            "rejected",
            "reopened",
            "resubmitted",
            "cancelled",
            "self_pending",
            "draft_row",
            "other_centre_pending",
            "baseline_expense",
            "baseline_epayment",
        ):
            setattr(self, name, getattr(test, name))

    def fm(self):
        return finance_models

    def assert_true(self, value):
        self.test.assertTrue(value)

    def assert_false(self, value):
        self.test.assertFalse(value)

    def assert_eq(self, a, b):
        self.test.assertEqual(a, b)

    def assert_raises_validation(self, fn):
        with self.test.assertRaises(ValidationError):
            fn()

    def client_as(self, user):
        client = Client()
        client.force_login(user)
        return client

    def can_approve(self, user):
        return can_approve_faculty_compensation_entitlements(user)

    def has_event(self, row, event_type):
        return FacultyCompensationApprovalHistory.objects.filter(
            entitlement=row, event_type=event_type
        ).exists()

    def list_status(self, user):
        return self.client_as(user).get(reverse("faculty_compensation_entitlement_list")).status_code

    def detail_status(self, user, row):
        return self.client_as(user).get(
            reverse("faculty_compensation_entitlement_detail", args=[row.pk])
        ).status_code

    def filter_status(self, status):
        return self.client_as(self.director).get(
            reverse("faculty_compensation_entitlement_list"), {"status": status}
        ).status_code

    def list_contains(self, user, text):
        resp = self.client_as(user).get(reverse("faculty_compensation_entitlement_list"))
        return text.lower() in resp.content.decode("utf-8").lower()

    def detail_html(self, user, row):
        resp = self.client_as(user).get(
            reverse("faculty_compensation_entitlement_detail", args=[row.pk])
        )
        return resp.content.decode("utf-8")

    def detail_contains(self, user, row, text):
        return text.lower() in self.detail_html(user, row).lower()

    def approve_post_status(self, user, row):
        return self.client_as(user).post(
            reverse("faculty_compensation_entitlement_approve", args=[row.pk])
        ).status_code

    def reject_post_status(self, user, row):
        return self.client_as(user).post(
            reverse("faculty_compensation_entitlement_reject", args=[row.pk]),
            {"reason": "nope"},
        ).status_code

    def try_self_approve(self):
        return approve_entitlement(actor=self.director, entitlement=self.self_pending)

    def try_self_reject(self):
        return reject_entitlement(
            actor=self.director, entitlement=self.self_pending, reason="self"
        )

    def try_manager_approve(self):
        return approve_entitlement(actor=self.manager, entitlement=self.pending_other)

    def try_finance_approve(self):
        return approve_entitlement(actor=self.accountant, entitlement=self.pending_other)

    def try_reject_no_reason(self):
        return reject_entitlement(actor=self.admin, entitlement=self.pending_other, reason="")

    def try_cancel_no_reason(self):
        return cancel_approved_entitlement(
            actor=self.director, entitlement=self.approved_for_cancel_ui, reason=""
        )

    def try_cancel_draft(self):
        return cancel_approved_entitlement(
            actor=self.director, entitlement=self.draft_row, reason="no"
        )

    def try_approve_draft(self):
        return approve_entitlement(actor=self.admin, entitlement=self.draft_row)

    def try_reopen_pending(self):
        return reopen_rejected_entitlement(actor=self.manager, entitlement=self.pending_other)

    def try_counsellor_reopen(self):
        return reopen_rejected_entitlement(actor=self.counsellor, entitlement=self.rejected)


class FacultyCompensationB3AAcceptanceTests(TestCase):
    def setUp(self):
        self.director = make_user(username="fce3a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="fce3a_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="fce3a_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="fce3a_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="fce3a_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B3A", name="B3A Centre A")
        self.centre_b = create_centre(actor=self.director, code="B3B", name="B3A Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.accountant, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.admin, centre=self.centre_a, make_default=True
        )
        self.course, _ = Course.objects.get_or_create(
            name="Spoken English", defaults={"course_code": "SE", "is_active": True}
        )
        if not self.course.course_code:
            self.course.course_code = "SE"
            self.course.save(update_fields=["course_code"])
        self.faculty = Faculty.objects.create(
            name="B3A Trainer", mobile="9000777001", is_active=True
        )
        self.faculty.courses.add(self.course)
        agreement = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course,
            scheme="FIXED",
            fixed_amount="10000",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.agreement = activate_agreement(actor=self.director, agreement=agreement)
        other_ag = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_b,
            course=self.course,
            scheme="FIXED",
            fixed_amount="5000",
            effective_from=date(2026, 1, 1),
        )
        self.other_agreement = activate_agreement(actor=self.director, agreement=other_ag)

        self.baseline_expense = Expense.objects.count()
        self.baseline_epayment = ExpensePayment.objects.count()
        self.baseline_payment = Payment.objects.count()

        def period(offset_days):
            start = date(2026, 1, 1) + timedelta(days=offset_days)
            return start, start

        def make_pending(actor, offset):
            start, end = period(offset)
            draft = create_entitlement_draft(
                actor=actor,
                agreement=self.agreement,
                period_start=start,
                period_end=end,
            )
            return submit_entitlement(actor=actor, entitlement=draft)

        self.pending_other = make_pending(self.manager, 0)
        self.pending_for_admin = make_pending(self.manager, 1)
        self.self_pending = make_pending(self.director, 2)

        approved_src = make_pending(self.manager, 3)
        self.approved = approve_entitlement(actor=self.admin, entitlement=approved_src)

        cancel_ui_src = make_pending(self.manager, 4)
        self.approved_for_cancel_ui = approve_entitlement(
            actor=self.admin, entitlement=cancel_ui_src
        )

        cancelled_src = make_pending(self.manager, 5)
        cancelled_src = approve_entitlement(actor=self.admin, entitlement=cancelled_src)
        self.cancelled = cancel_approved_entitlement(
            actor=self.director, entitlement=cancelled_src, reason="Ended"
        )

        rejected_src = make_pending(self.manager, 6)
        self.rejected = reject_entitlement(
            actor=self.admin, entitlement=rejected_src, reason="Wrong period"
        )

        reopen_src = make_pending(self.manager, 7)
        reopen_src = reject_entitlement(
            actor=self.admin, entitlement=reopen_src, reason="fix me"
        )
        self.reopened = reopen_rejected_entitlement(
            actor=self.manager, entitlement=reopen_src, reason="fixed"
        )
        self.resubmitted = submit_entitlement(actor=self.manager, entitlement=self.reopened)

        start, end = period(8)
        self.draft_row = create_entitlement_draft(
            actor=self.manager,
            agreement=self.agreement,
            period_start=start,
            period_end=end,
        )

        other_draft = create_entitlement_draft(
            actor=self.director,
            agreement=self.other_agreement,
            period_start=date(2026, 6, 1),
            period_end=date(2026, 6, 30),
        )
        self.other_centre_pending = submit_entitlement(
            actor=self.director, entitlement=other_draft
        )

    def test_matrix_scenarios(self):
        ctx = _Ctx(self)
        scenarios = build_scenarios(ctx)
        self.assertGreaterEqual(len(scenarios), 160)
        failures = []
        for sid, fn in scenarios:
            try:
                fn()
            except Exception as exc:  # noqa: BLE001
                failures.append(f"{sid}: {exc}")
        self.assertEqual(failures, [], msg="\n".join(failures[:30]))

    def test_e2e_approve_reject_reopen_cancel(self):
        draft = create_entitlement_draft(
            actor=self.accountant,
            agreement=self.agreement,
            period_start=date(2026, 8, 1),
            period_end=date(2026, 8, 31),
        )
        pending = submit_entitlement(actor=self.accountant, entitlement=draft)
        with self.assertRaises(ValidationError):
            approve_entitlement(actor=self.accountant, entitlement=pending)
        approved = approve_entitlement(actor=self.admin, entitlement=pending)
        self.assertEqual(approved.approval_status, "APPROVED")

        pending2 = create_entitlement_draft(
            actor=self.manager,
            agreement=self.agreement,
            period_start=date(2026, 9, 1),
            period_end=date(2026, 9, 30),
        )
        pending2 = submit_entitlement(actor=self.manager, entitlement=pending2)
        rejected = reject_entitlement(actor=self.admin, entitlement=pending2, reason="bad")
        reopened = reopen_rejected_entitlement(actor=self.manager, entitlement=rejected)
        self.assertEqual(reopened.approval_status, "DRAFT")

        cancelled = cancel_approved_entitlement(
            actor=self.director, entitlement=approved, reason="stop"
        )
        self.assertEqual(cancelled.approval_status, "CANCELLED")
        self.assertEqual(Expense.objects.count(), self.baseline_expense)
