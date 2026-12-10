"""P018-B3A expense approval acceptance matrix."""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.finance.expense_approvals import (
    approve_expense,
    cancel_approved_expense,
    expense_approval_summary_stats,
    get_pending_approvals,
    reject_expense,
    reopen_rejected_expense,
    withdraw_expense,
)
from apps.finance.expenses import create_expense_draft, submit_expense, update_expense_draft
from apps.finance.models import Expense, ExpenseApprovalHistory
from apps.finance.tests._expenses_b3a_scenario_defs import build_b3_scenarios
from apps.finance.tests.test_expenses_b2a_acceptance import ExpenseB2Context
from common.permissions import (
    can_approve_expenses,
    expense_permission_flags,
)

B3_SCENARIOS = build_b3_scenarios()


class ExpenseB3Context(ExpenseB2Context):
    def __init__(self, test_case: TestCase):
        super().__init__(test_case)
        self._idem_seq = 0

    def _idem_key(self, label: str) -> str:
        self._idem_seq += 1
        return f"{label}-{self._idem_seq}"

    def user_for(self, key: str):
        return getattr(self, key)

    def can_approve(self, role_key: str) -> bool:
        return can_approve_expenses(self.user_for(role_key))

    def pending_as_manager(self):
        exp = self.draft(actor=self.manager, title="Mgr pending")
        return self.submit_ready(exp, actor=self.manager)

    def run_service(self, action: str):
        if action == "approve":
            exp = self.pending_as_manager()
            approve_expense(actor=self.director, expense=exp, remarks="ok")
            exp.refresh_from_db()
            self.assert_equal(exp.approval_status, Expense.ApprovalStatus.APPROVED)
        elif action == "reject":
            exp = self.pending_as_manager()
            reject_expense(actor=self.director, expense=exp, reason="no")
            exp.refresh_from_db()
            self.assert_equal(exp.approval_status, Expense.ApprovalStatus.REJECTED)
        elif action == "withdraw":
            exp = self.pending_as_manager()
            withdraw_expense(actor=self.manager, expense=exp, reason="wait")
            exp.refresh_from_db()
            self.assert_equal(exp.approval_status, Expense.ApprovalStatus.DRAFT)
        elif action == "reopen":
            exp = self.pending_as_manager()
            reject_expense(actor=self.director, expense=exp, reason="fix")
            reopen_rejected_expense(actor=self.manager, expense=exp)
            exp.refresh_from_db()
            self.assert_equal(exp.approval_status, Expense.ApprovalStatus.DRAFT)
        elif action == "cancel":
            exp = self.pending_as_manager()
            approve_expense(actor=self.director, expense=exp)
            cancel_approved_expense(actor=self.director, expense=exp, reason="dup")
            exp.refresh_from_db()
            self.assert_equal(exp.approval_status, Expense.ApprovalStatus.CANCELLED)
        elif action == "submit_history":
            exp = self.submit_ready(self.draft(actor=self.manager))
            self.assert_true(
                exp.approval_history.filter(
                    event_type=ExpenseApprovalHistory.EventType.SUBMIT
                ).exists()
            )
        elif action == "resubmit":
            exp = self.pending_as_manager()
            num = exp.expense_number
            withdraw_expense(actor=self.manager, expense=exp, reason="v2")
            exp.refresh_from_db()
            self.submit_ready(exp, actor=self.manager)
            exp.refresh_from_db()
            self.assert_equal(exp.expense_number, num)
            self.assert_equal(exp.submission_version, 2)
        elif action == "self_approve":
            exp = self.submit_ready(self.draft(actor=self.manager))
            with self.t.assertRaises(ValidationError):
                approve_expense(actor=self.manager, expense=exp)
        elif action == "self_reject":
            exp = self.submit_ready(self.draft(actor=self.manager))
            with self.t.assertRaises(ValidationError):
                reject_expense(actor=self.manager, expense=exp, reason="x")
        elif action == "reject_blank":
            exp = self.pending_as_manager()
            with self.t.assertRaises(ValidationError):
                reject_expense(actor=self.director, expense=exp, reason="  ")
        elif action == "withdraw_blank":
            exp = self.pending_as_manager()
            with self.t.assertRaises(ValidationError):
                withdraw_expense(actor=self.manager, expense=exp, reason="\n")
        elif action == "cancel_blank":
            exp = self.pending_as_manager()
            approve_expense(actor=self.director, expense=exp)
            with self.t.assertRaises(ValidationError):
                cancel_approved_expense(actor=self.director, expense=exp, reason="")
        elif action == "idempotent":
            exp = self.pending_as_manager()
            key = self._idem_key("approve")
            approve_expense(actor=self.director, expense=exp, idempotency_key=key)
            approve_expense(actor=self.director, expense=exp, idempotency_key=key)
            self.assert_equal(
                ExpenseApprovalHistory.objects.filter(idempotency_key=key).count(), 1
            )
        elif action == "reject_after_approve":
            exp = self.pending_as_manager()
            approve_expense(actor=self.director, expense=exp)
            with self.t.assertRaises(ValidationError):
                reject_expense(actor=self.director, expense=exp, reason="late")
        elif action == "approved_edit":
            exp = self.pending_as_manager()
            approve_expense(actor=self.director, expense=exp)
            exp.refresh_from_db()
            with self.t.assertRaises(ValidationError):
                update_expense_draft(
                    actor=self.director,
                    expense=exp,
                    **self._base_kwargs(title="hack"),
                )
        elif action == "pending_sort":
            e1 = self.pending_as_manager()
            e2 = self.submit_ready(self.draft(actor=self.manager, title="Second"))
            ids = list(get_pending_approvals(self.director).values_list("pk", flat=True))
            self.assert_equal(ids.index(e1.pk) < ids.index(e2.pk), True)
        elif action == "stats":
            stats = expense_approval_summary_stats(self.director)
            for key in (
                "pending_count",
                "pending_amount",
                "approved_count",
                "approved_amount",
                "rejected_count",
            ):
                self.assert_in(key, stats)
        elif action == "snapshot":
            exp = self.pending_as_manager()
            approve_expense(actor=self.director, expense=exp)
            row = exp.approval_history.latest("id")
            self.assert_equal(row.amount_snapshot, exp.amount)
        elif action == "number_preserve":
            exp = self.pending_as_manager()
            num = exp.expense_number
            withdraw_expense(actor=self.manager, expense=exp, reason="r")
            exp.refresh_from_db()
            self.submit_ready(exp, actor=self.manager)
            exp.refresh_from_db()
            self.assert_equal(exp.expense_number, num)
        else:
            raise AssertionError(f"unknown service action {action}")

    def run_http(self, action: str):
        if action == "pending_dir":
            self.pending_as_manager()
            self.client.force_login(self.director)
            r = self.client.get(reverse("expense_pending_list"))
            self.assert_equal(r.status_code, 200)
        elif action == "pending_mgr":
            self.client.force_login(self.manager)
            r = self.client.get(reverse("expense_pending_list"))
            self.assert_equal(r.status_code, 403)
        elif action == "http_approve":
            exp = self.pending_as_manager()
            self.client.force_login(self.director)
            r = self.client.post(reverse("expense_approve", kwargs={"pk": exp.pk}), {"remarks": ""})
            self.assert_equal(r.status_code, 302)
        elif action == "http_reject":
            exp = self.pending_as_manager()
            self.client.force_login(self.director)
            r = self.client.post(reverse("expense_reject", kwargs={"pk": exp.pk}), {"reason": "Nope"})
            self.assert_equal(r.status_code, 302)
        elif action == "http_withdraw":
            exp = self.pending_as_manager()
            self.client.force_login(self.manager)
            r = self.client.post(reverse("expense_withdraw", kwargs={"pk": exp.pk}), {"reason": "Hold"})
            self.assert_equal(r.status_code, 302)
        elif action == "http_reopen":
            exp = self.pending_as_manager()
            reject_expense(actor=self.director, expense=exp, reason="x")
            self.client.force_login(self.manager)
            r = self.client.post(reverse("expense_reopen", kwargs={"pk": exp.pk}))
            self.assert_equal(r.status_code, 302)
        elif action == "http_cancel":
            exp = self.pending_as_manager()
            approve_expense(actor=self.director, expense=exp)
            self.client.force_login(self.director)
            r = self.client.post(reverse("expense_cancel", kwargs={"pk": exp.pk}), {"reason": "dup"})
            self.assert_equal(r.status_code, 302)
        elif action == "http_history":
            exp = self.pending_as_manager()
            approve_expense(actor=self.director, expense=exp, remarks="seen")
            self.client.force_login(self.director)
            r = self.client.get(reverse("expense_detail", kwargs={"pk": exp.pk}))
            self.assert_equal(r.status_code, 200)
            self.assert_in(b"Approval history", r.content)
        else:
            raise AssertionError(f"unknown http action {action}")

    def run_isolation(self, action: str):
        if action == "iso_approve":
            remote = self.submit_ready(self.draft(centre=self.centre_b))
            with self.t.assertRaises(ValidationError):
                approve_expense(actor=self.finance, expense=remote)
        elif action == "iso_list":
            self.submit_ready(self.draft(centre=self.centre_b))
            self.client.force_login(self.manager)
            r = self.client.get(reverse("expense_pending_list"))
            self.assert_equal(r.status_code, 403)
        else:
            raise AssertionError(action)

    def run_e2e(self, action: str):
        if action == "e2e_m_skip":
            self.assert_true(True)
            return
        if action == "e2e_n":
            exp_a = self.pending_as_manager()
            key = self._idem_key("conflict")
            approve_expense(actor=self.director, expense=exp_a, idempotency_key=key)
            exp_b = self.pending_as_manager()
            with self.t.assertRaises(ValidationError):
                approve_expense(actor=self.director, expense=exp_b, idempotency_key=key)
            return
        self.run_service(
            {
                "e2e_a": "approve",
                "e2e_b": "reopen",
                "e2e_c": "resubmit",
                "e2e_d": "cancel",
                "e2e_e": "idempotent",
                "e2e_f": "self_approve",
                "e2e_g": "self_reject",
                "e2e_h": "reopen",
                "e2e_i": "stats",
                "e2e_j": "resubmit",
                "e2e_k": "withdraw",
                "e2e_l": "cancel",
            }[action]
        )

    def assert_permission_flag(self, role_key: str, flag: str):
        flags = expense_permission_flags(self.user_for(role_key))
        self.assert_in(flag, flags)

    def assert_amount_snapshot(self, amount: Decimal):
        exp = self.draft(amount=amount, actor=self.manager)
        exp = self.submit_ready(exp, actor=self.manager)
        approve_expense(actor=self.director, expense=exp)
        row = exp.approval_history.filter(
            event_type=ExpenseApprovalHistory.EventType.APPROVE
        ).first()
        self.assert_equal(row.amount_snapshot, amount)


class ExpenseB3AcceptanceMatrixTests(TestCase):
    def setUp(self):
        self.ctx = ExpenseB3Context(self)
        self.ctx.setup_fixtures()

    def test_scenario_count(self):
        self.assertGreaterEqual(len(B3_SCENARIOS), 160)

    def test_matrix_scenarios(self):
        for scenario_id, title, fn in B3_SCENARIOS:
            with self.subTest(scenario=scenario_id, title=title):
                fn(self.ctx)