"""P018-B4A expense payment acceptance matrix."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.finance.expense_approvals import (
    approve_expense,
    cancel_approved_expense,
    reject_expense,
)
from apps.finance.expense_payments import (
    ExpenseDerivedPaymentStatus,
    allocate_exppay_number,
    derive_payment_status,
    expense_payment_summary_stats,
    record_expense_payment,
    reverse_expense_payment,
)
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment
from apps.finance.tests._expenses_b4a_scenario_defs import build_b4_scenarios
from apps.finance.tests.test_expenses_b3a_acceptance import ExpenseB3Context
from common.permissions import can_record_expense_payments, can_reverse_expense_payments

B4_SCENARIOS = build_b4_scenarios()


class ExpenseB4Context(ExpenseB3Context):
    def can_record(self, role_key: str) -> bool:
        return can_record_expense_payments(self.user_for(role_key))

    def can_reverse(self, role_key: str) -> bool:
        return can_reverse_expense_payments(self.user_for(role_key))

    def _approved_with(self, **kwargs):
        exp = self.draft(actor=self.manager, **kwargs)
        if kwargs.get("funding_classification") == Expense.FundingClassification.ORG_ALREADY_PAID:
            self.attach(exp, document_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF)
        exp = self.submit_ready(exp, actor=self.manager)
        approve_expense(actor=self.director, expense=exp)
        exp.refresh_from_db()
        return exp

    def _pay(self, expense, *, amount=None, mode=ExpensePayment.Mode.CASH, **kwargs):
        return record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=amount or expense.amount,
            mode=mode,
            **kwargs,
        )

    def run_service(self, action: str):
        if action == "vendor_full":
            exp = self._approved_with()
            self._pay(exp)
            self.assert_equal(derive_payment_status(exp), ExpenseDerivedPaymentStatus.FULLY_PAID)
        elif action == "partial":
            exp = self._approved_with(amount=Decimal("500.00"))
            self._pay(exp, amount=Decimal("200.00"))
            self.assert_equal(derive_payment_status(exp), ExpenseDerivedPaymentStatus.PARTIALLY_PAID)
        elif action == "retro":
            exp = self._approved_with(
                funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID
            )
            pay = self._pay(
                exp,
                mode=ExpensePayment.Mode.BANK_TRANSFER,
                transaction_reference="R1",
                payment_date=self.business_today() - timedelta(days=2),
                backdate_reason="Already paid",
            )
            self.assert_true(pay.is_retrospective)
        elif action == "reimburse":
            exp = self._approved_with(
                funding_classification=Expense.FundingClassification.EMPLOYEE_FUNDED,
                incurred_by=self.manager,
            )
            pay = self._pay(exp, mode=ExpensePayment.Mode.UPI, transaction_reference="U1")
            self.assert_equal(pay.payment_kind, ExpensePayment.PaymentKind.REIMBURSEMENT)
        elif action == "ref_required":
            exp = self._approved_with()
            with self.t.assertRaises(ValidationError):
                self._pay(exp, mode=ExpensePayment.Mode.UPI, transaction_reference="")
        elif action == "cancel_block":
            exp = self._approved_with()
            self._pay(exp)
            with self.t.assertRaises(ValidationError):
                cancel_approved_expense(actor=self.director, expense=exp, reason="x")
        elif action == "reverse":
            exp = self._approved_with()
            pay = self._pay(exp)
            reverse_expense_payment(actor=self.director, payment=pay, reason="fix")
            self.assert_equal(derive_payment_status(exp), ExpenseDerivedPaymentStatus.UNPAID)
        elif action == "idem":
            exp = self._approved_with()
            key = self._idem_key("pay")
            p1 = self._pay(exp, idempotency_key=key)
            p2 = self._pay(exp, idempotency_key=key)
            self.assert_equal(p1.pk, p2.pk)
        elif action == "overpay":
            exp = self._approved_with(amount=Decimal("100.00"))
            with self.t.assertRaises(ValidationError):
                self._pay(exp, amount=Decimal("101.00"))
        elif action == "draft_na":
            exp = self.draft(actor=self.manager)
            self.assert_equal(derive_payment_status(exp), ExpenseDerivedPaymentStatus.N_A)
        elif action == "future":
            exp = self._approved_with()
            with self.t.assertRaises(ValidationError):
                self._pay(
                    exp,
                    amount=Decimal("10.00"),
                    payment_date=self.business_today() + timedelta(days=1),
                )
        elif action == "backdate":
            exp = self._approved_with()
            with self.t.assertRaises(ValidationError):
                self._pay(
                    exp,
                    amount=Decimal("10.00"),
                    payment_date=self.business_today() - timedelta(days=1),
                )
            self._pay(
                exp,
                amount=Decimal("10.00"),
                payment_date=self.business_today() - timedelta(days=1),
                backdate_reason="Bank lag",
            )
        elif action == "number":
            num = allocate_exppay_number()
            self.assert_true(num.startswith("EXPPAY-"))
        elif action == "mgr_block":
            exp = self._approved_with()
            with self.t.assertRaises(ValidationError):
                record_expense_payment(
                    actor=self.manager,
                    expense=exp,
                    amount=exp.amount,
                    mode=ExpensePayment.Mode.CASH,
                )
        elif action == "admin_rev":
            exp = self._approved_with()
            pay = self._pay(exp)
            with self.t.assertRaises(ValidationError):
                reverse_expense_payment(actor=self.admin, payment=pay, reason="no")
        else:
            raise AssertionError(action)

    def run_http(self, action: str):
        if action == "form_fin":
            exp = self._approved_with()
            self.client.force_login(self.finance)
            r = self.client.get(reverse("expense_payment_create", kwargs={"pk": exp.pk}))
            self.assert_equal(r.status_code, 200)
        elif action == "form_mgr":
            exp = self._approved_with()
            self.client.force_login(self.manager)
            r = self.client.get(reverse("expense_payment_create", kwargs={"pk": exp.pk}))
            self.assert_equal(r.status_code, 403)
        elif action == "post_cash":
            exp = self._approved_with()
            self.client.force_login(self.finance)
            r = self.client.post(
                reverse("expense_payment_create", kwargs={"pk": exp.pk}),
                {
                    "amount": str(exp.amount),
                    "payment_date": self.business_today().isoformat(),
                    "mode": ExpensePayment.Mode.CASH,
                },
            )
            self.assert_equal(r.status_code, 302)
        elif action == "detail_unpaid":
            exp = self._approved_with()
            self.client.force_login(self.director)
            r = self.client.get(reverse("expense_detail", kwargs={"pk": exp.pk}))
            self.assert_equal(r.status_code, 200)
            self.assert_in("UNPAID", r.content.decode())
        elif action == "detail_paid":
            exp = self._approved_with()
            self._pay(exp)
            self.client.force_login(self.director)
            r = self.client.get(reverse("expense_detail", kwargs={"pk": exp.pk}))
            self.assert_in("FULLY_PAID", r.content.decode())
        else:
            raise AssertionError(action)

    def run_e2e(self, action: str):
        if action == "e2e_a":
            exp = self._approved_with()
            self._pay(exp)
            self.assert_equal(derive_payment_status(exp), ExpenseDerivedPaymentStatus.FULLY_PAID)
        elif action == "e2e_b":
            exp = self._approved_with(amount=Decimal("1000.00"))
            self._pay(exp, amount=Decimal("400.00"))
            self._pay(exp, amount=Decimal("600.00"))
            self.assert_equal(derive_payment_status(exp), ExpenseDerivedPaymentStatus.FULLY_PAID)
        elif action == "e2e_c":
            exp = self._approved_with()
            pay = self._pay(exp)
            reverse_expense_payment(actor=self.director, payment=pay, reason="undo")
            self._pay(exp)
            self.assert_equal(derive_payment_status(exp), ExpenseDerivedPaymentStatus.FULLY_PAID)
        elif action == "e2e_d":
            self.run_service("retro")
        elif action == "e2e_e":
            self.run_service("reimburse")
        elif action == "e2e_f":
            exp = self.pending_as_manager()
            reject_expense(actor=self.director, expense=exp, reason="no")
            self.assert_equal(ExpensePayment.objects.filter(expense=exp).count(), 0)
        elif action == "e2e_g":
            exp = self._approved_with()
            cancel_approved_expense(actor=self.director, expense=exp, reason="dup")
            exp.refresh_from_db()
            self.assert_equal(exp.approval_status, Expense.ApprovalStatus.CANCELLED)
        elif action == "e2e_h":
            self.run_service("idem")
        elif action == "e2e_i":
            exp = self._approved_with()
            self._pay(
                exp,
                mode=ExpensePayment.Mode.CARD,
                transaction_reference="CARD123",
            )
        elif action == "e2e_j":
            stats = expense_payment_summary_stats(self.director)
            for key in (
                "posted_count",
                "posted_amount",
                "unpaid_approved_count",
                "unpaid_approved_amount",
            ):
                self.assert_in(key, stats)
        else:
            raise AssertionError(action)

    def assert_payable_amount(self, amount: Decimal):
        exp = self._approved_with(amount=amount)
        self._pay(exp, amount=amount)
        self.assert_equal(derive_payment_status(exp), ExpenseDerivedPaymentStatus.FULLY_PAID)

    def business_today(self):
        from apps.finance.fee_followups import business_today

        return business_today()

    def attach(self, expense, *, document_type=ExpenseAttachment.DocumentType.INVOICE):
        from apps.finance.tests.test_expenses_b2a_acceptance import _pdf
        from apps.finance.expenses import add_expense_attachment

        return add_expense_attachment(
            actor=self.manager,
            expense=expense,
            upload=_pdf(),
            document_type=document_type,
        )


class ExpenseB4AcceptanceMatrixTests(TestCase):
    def setUp(self):
        self.ctx = ExpenseB4Context(self)
        self.ctx.setup_fixtures()
        assign_user_to_centre(
            actor=self.ctx.director, user=self.ctx.finance, centre=self.ctx.centre_a
        )

    def test_scenario_count(self):
        self.assertGreaterEqual(len(B4_SCENARIOS), 200)

    def test_matrix_scenarios(self):
        for scenario_id, title, fn in B4_SCENARIOS:
            with self.subTest(scenario=scenario_id, title=title):
                fn(self.ctx)