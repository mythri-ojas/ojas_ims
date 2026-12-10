"""P018-B4 expense payment workflows A–J."""

import tempfile
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_approvals import approve_expense, cancel_approved_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import (
    ExpenseDerivedPaymentStatus,
    allocate_exppay_number,
    derive_payment_status,
    outstanding_payable,
    record_expense_payment,
    reverse_expense_payment,
    valid_paid_amount,
)
from apps.finance.expenses import (
    add_expense_attachment,
    create_expense_draft,
    submit_expense,
)
from apps.finance.fee_followups import business_today
from apps.finance.models import (
    Expense,
    ExpenseAttachment,
    ExpensePayment,
    ExpensePaymentSequence,
)


def _pdf(name="bill.pdf", content=b"%PDF-1.4 test"):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


def _draft_kwargs(**extra):
    today = business_today()
    data = {
        "title": "Office supplies",
        "expense_date": today,
        "vendor_name": "Vendor Co",
        "amount": Decimal("2500.00"),
        "documents_available": True,
        "funding_classification": Expense.FundingClassification.ORG_OBLIGATION,
        "is_capital": False,
        "missing_document_reason": "",
    }
    data.update(extra)
    return data


class ExpenseB4BaseTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        self.settings_override.enable()

        self.director = make_user(username="b4_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b4_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="b4_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b4_fin", role=User.Role.FINANCE)

        self.centre_a = create_centre(actor=self.director, code="ATP", name="Centre A")
        self.centre_b = create_centre(actor=self.director, code="HYD", name="Centre B")
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_a)
        assign_user_to_centre(actor=self.director, user=self.finance, centre=self.centre_a)

        self.category = create_expense_category(actor=self.director, name="Office", code="OFF")

    def tearDown(self):
        self.settings_override.disable()

    def _draft(self, *, actor=None, centre=None, **kwargs):
        return create_expense_draft(
            actor=actor or self.manager,
            centre=centre or self.centre_a,
            category=self.category,
            **_draft_kwargs(**kwargs),
        )

    def _attach(self, expense, *, doc_type=ExpenseAttachment.DocumentType.INVOICE, actor=None):
        if not (expense.missing_document_reason or "").strip():
            expense.missing_document_reason = "Docs pending"
            expense.save(update_fields=["missing_document_reason"])
        return add_expense_attachment(
            actor=actor or self.manager,
            expense=expense,
            upload=_pdf(),
            document_type=doc_type,
        )

    def _submit(self, expense, *, actor=None):
        if expense.funding_classification == Expense.FundingClassification.ORG_ALREADY_PAID:
            self._attach(expense, doc_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF, actor=actor)
        self._attach(expense, actor=actor)
        return submit_expense(actor=actor or self.manager, expense=expense)

    def _approved(self, **kwargs):
        exp = self._draft(**kwargs)
        self._submit(exp)
        approve_expense(actor=self.director, expense=exp)
        exp.refresh_from_db()
        return exp


class ExpensePaymentServiceTests(ExpenseB4BaseTests):
    def test_allocate_exppay_number(self):
        year = business_today().year
        ExpensePaymentSequence.objects.create(year=year, next_value=9)
        num = allocate_exppay_number()
        self.assertRegex(num, rf"^EXPPAY-{year}-0009$")
        self.assertEqual(ExpensePaymentSequence.objects.get(year=year).next_value, 10)

    def test_vendor_settlement_full_payment(self):
        expense = self._approved()
        pay = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=expense.amount,
            mode=ExpensePayment.Mode.CASH,
        )
        self.assertEqual(pay.payment_kind, ExpensePayment.PaymentKind.VENDOR_SETTLEMENT)
        self.assertFalse(pay.is_retrospective)
        self.assertEqual(derive_payment_status(expense), ExpenseDerivedPaymentStatus.FULLY_PAID)
        self.assertEqual(outstanding_payable(expense), Decimal("0.00"))

    def test_non_cash_requires_reference(self):
        expense = self._approved()
        with self.assertRaises(ValidationError):
            record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=Decimal("100.00"),
                mode=ExpensePayment.Mode.UPI,
                transaction_reference="",
            )

    def test_partial_payment(self):
        expense = self._approved(amount=Decimal("3000.00"))
        record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=Decimal("1000.00"),
            mode=ExpensePayment.Mode.CASH,
        )
        self.assertEqual(derive_payment_status(expense), ExpenseDerivedPaymentStatus.PARTIALLY_PAID)

    def test_manager_cannot_record(self):
        expense = self._approved()
        with self.assertRaises(ValidationError):
            record_expense_payment(
                actor=self.manager,
                expense=expense,
                amount=expense.amount,
                mode=ExpensePayment.Mode.CASH,
            )

    def test_reject_before_pay_no_payment(self):
        from apps.finance.expense_approvals import reject_expense

        exp = self._draft()
        self._submit(exp)
        reject_expense(actor=self.director, expense=exp, reason="no")
        self.assertEqual(ExpensePayment.objects.filter(expense=exp).count(), 0)
        self.assertEqual(derive_payment_status(exp), ExpenseDerivedPaymentStatus.N_A)

    def test_retrospective_org_requires_proof(self):
        expense = self._approved(
            funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
        )
        pay = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=expense.amount,
            mode=ExpensePayment.Mode.BANK_TRANSFER,
            transaction_reference="TXN123",
            payment_date=business_today() - timedelta(days=3),
            backdate_reason="Paid last week",
        )
        self.assertTrue(pay.is_retrospective)
        self.assertEqual(pay.payment_kind, ExpensePayment.PaymentKind.RETROSPECTIVE_ORG)

    def test_retrospective_without_proof_fails(self):
        expense = self._approved(
            funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
        )
        expense.attachments.filter(
            document_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF
        ).update(is_active=False)
        with self.assertRaises(ValidationError):
            record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=expense.amount,
                mode=ExpensePayment.Mode.CASH,
            )

    def test_employee_reimbursement(self):
        expense = self._approved(
            funding_classification=Expense.FundingClassification.EMPLOYEE_FUNDED,
            incurred_by=self.manager,
        )
        pay = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=expense.amount,
            mode=ExpensePayment.Mode.UPI,
            transaction_reference="UPI99",
        )
        self.assertEqual(pay.payment_kind, ExpensePayment.PaymentKind.REIMBURSEMENT)
        self.assertTrue(pay.recipient)

    def test_cancel_blocked_with_posted_payment(self):
        expense = self._approved()
        record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=expense.amount,
            mode=ExpensePayment.Mode.CASH,
        )
        with self.assertRaises(ValidationError):
            cancel_approved_expense(
                actor=self.director, expense=expense, reason="try cancel"
            )

    def test_reverse_director_only(self):
        expense = self._approved()
        pay = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=expense.amount,
            mode=ExpensePayment.Mode.CASH,
        )
        with self.assertRaises(ValidationError):
            reverse_expense_payment(actor=self.finance, payment=pay, reason="nope")
        reverse_expense_payment(actor=self.director, payment=pay, reason="Mistake")
        pay.refresh_from_db()
        self.assertEqual(pay.status, ExpensePayment.Status.REVERSED)
        self.assertEqual(valid_paid_amount(expense), Decimal("0.00"))

    def test_idempotent_record(self):
        expense = self._approved()
        key = "b4-idem-1"
        first = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=expense.amount,
            mode=ExpensePayment.Mode.CASH,
            idempotency_key=key,
        )
        second = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=expense.amount,
            mode=ExpensePayment.Mode.CASH,
            idempotency_key=key,
        )
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(ExpensePayment.objects.filter(expense=expense).count(), 1)

    def test_future_payment_date_blocked(self):
        expense = self._approved()
        with self.assertRaises(ValidationError):
            record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=Decimal("10.00"),
                mode=ExpensePayment.Mode.CASH,
                payment_date=business_today() + timedelta(days=1),
            )

    def test_draft_payment_status_na(self):
        exp = self._draft()
        self.assertEqual(derive_payment_status(exp), ExpenseDerivedPaymentStatus.N_A)


class ExpensePaymentHttpTests(ExpenseB4BaseTests):
    def setUp(self):
        super().setUp()
        self.client = Client()

    def test_finance_can_open_record_form(self):
        expense = self._approved()
        self.client.force_login(self.finance)
        url = reverse("expense_payment_create", kwargs={"pk": expense.pk})
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_manager_record_forbidden(self):
        expense = self._approved()
        self.client.force_login(self.manager)
        url = reverse("expense_payment_create", kwargs={"pk": expense.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_record_payment_post(self):
        expense = self._approved()
        self.client.force_login(self.finance)
        url = reverse("expense_payment_create", kwargs={"pk": expense.pk})
        response = self.client.post(
            url,
            {
                "amount": str(expense.amount),
                "payment_date": business_today().isoformat(),
                "mode": ExpensePayment.Mode.CASH,
            },
        )
        self.assertEqual(response.status_code, 302)
        expense.refresh_from_db()
        self.assertEqual(derive_payment_status(expense), ExpenseDerivedPaymentStatus.FULLY_PAID)

    def test_detail_shows_payment_status(self):
        expense = self._approved()
        self.client.force_login(self.director)
        response = self.client.get(reverse("expense_detail", kwargs={"pk": expense.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "UNPAID")