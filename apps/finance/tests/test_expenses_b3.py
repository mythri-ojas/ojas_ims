"""P018-B3 expense approval, rejection, withdraw, reopen, cancel."""

import tempfile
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
from apps.finance.expense_approvals import (
    approve_expense,
    cancel_approved_expense,
    reject_expense,
    reopen_rejected_expense,
    withdraw_expense,
)
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import (
    add_expense_attachment,
    create_expense_draft,
    submit_expense,
    update_expense_draft,
)
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseApprovalHistory, ExpenseAttachment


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


class ExpenseB3BaseTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        self.settings_override.enable()

        self.director = make_user(username="b3_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b3_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="b3_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b3_fin", role=User.Role.FINANCE)

        self.centre_a = create_centre(actor=self.director, code="ATP", name="Centre A")
        self.centre_b = create_centre(actor=self.director, code="HYD", name="Centre B")
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_a)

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

    def _attach(self, expense, actor=None):
        if not (expense.missing_document_reason or "").strip():
            expense.missing_document_reason = "Docs pending"
            expense.save(update_fields=["missing_document_reason"])
        return add_expense_attachment(
            actor=actor or self.manager,
            expense=expense,
            upload=_pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )

    def _submit(self, expense, *, actor=None):
        self._attach(expense, actor=actor)
        return submit_expense(actor=actor or self.manager, expense=expense)

    def _pending(self):
        exp = self._draft()
        self._submit(exp)
        exp.refresh_from_db()
        return exp


class ExpenseApprovalServiceTests(ExpenseB3BaseTests):
    def test_approve_sets_approved_fields_and_history(self):
        expense = self._pending()
        approve_expense(actor=self.director, expense=expense, remarks="Looks good")
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.APPROVED)
        self.assertEqual(expense.approved_by_id, self.director.pk)
        self.assertIsNotNone(expense.approved_at)
        self.assertEqual(expense.submission_version, 1)
        hist = expense.approval_history.filter(
            event_type=ExpenseApprovalHistory.EventType.APPROVE
        )
        self.assertEqual(hist.count(), 1)
        self.assertEqual(hist.first().amount_snapshot, expense.amount)

    def test_reject_requires_reason(self):
        expense = self._pending()
        with self.assertRaises(ValidationError):
            reject_expense(actor=self.director, expense=expense, reason="   ")

    def test_self_approve_blocked(self):
        expense = self._pending()
        with self.assertRaises(ValidationError):
            approve_expense(actor=self.manager, expense=expense)

    def test_self_reject_blocked(self):
        expense = self._pending()
        with self.assertRaises(ValidationError):
            reject_expense(actor=self.manager, expense=expense, reason="No")

    def test_withdraw_pending_to_draft(self):
        expense = self._pending()
        first_number = expense.expense_number
        withdraw_expense(actor=self.manager, expense=expense, reason="Need fixes")
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.DRAFT)
        self.assertEqual(expense.expense_number, first_number)

    def test_resubmit_increments_submission_version(self):
        expense = self._pending()
        first_number = expense.expense_number
        withdraw_expense(actor=self.manager, expense=expense, reason="Fix amount")
        expense.refresh_from_db()
        submit_expense(actor=self.manager, expense=expense)
        expense.refresh_from_db()
        self.assertEqual(expense.expense_number, first_number)
        self.assertEqual(expense.submission_version, 2)
        self.assertEqual(
            expense.approval_history.filter(
                event_type=ExpenseApprovalHistory.EventType.SUBMIT
            ).count(),
            2,
        )

    def test_reopen_rejected_and_resubmit(self):
        expense = self._pending()
        reject_expense(actor=self.director, expense=expense, reason="Wrong vendor")
        reopen_rejected_expense(actor=self.manager, expense=expense)
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.DRAFT)
        submit_expense(actor=self.manager, expense=expense)
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)
        self.assertEqual(expense.submission_version, 2)

    def test_cancel_approved_unpaid(self):
        expense = self._pending()
        approve_expense(actor=self.director, expense=expense)
        cancel_approved_expense(actor=self.director, expense=expense, reason="Duplicate")
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.CANCELLED)
        self.assertTrue((expense.cancellation_reason or "").startswith("Duplicate"))

    def test_idempotent_approve(self):
        expense = self._pending()
        approve_expense(
            actor=self.director, expense=expense, idempotency_key="idem-approve-1"
        )
        again = approve_expense(
            actor=self.director, expense=expense, idempotency_key="idem-approve-1"
        )
        self.assertEqual(again.approval_status, Expense.ApprovalStatus.APPROVED)
        self.assertEqual(
            ExpenseApprovalHistory.objects.filter(idempotency_key="idem-approve-1").count(),
            1,
        )

    def test_reject_after_approve_fails(self):
        expense = self._pending()
        approve_expense(actor=self.director, expense=expense)
        with self.assertRaises(ValidationError):
            reject_expense(actor=self.director, expense=expense, reason="Too late")

    def test_approved_amount_not_editable(self):
        expense = self._pending()
        approve_expense(actor=self.director, expense=expense)
        expense.refresh_from_db()
        with self.assertRaises(ValidationError):
            update_expense_draft(
                actor=self.manager,
                expense=expense,
                **_draft_kwargs(amount=Decimal("1.00"), title="Changed"),
            )

    def test_expense_payment_model_available(self):
        from apps import finance as finance_pkg

        self.assertTrue(hasattr(finance_pkg.models, "ExpensePayment"))


class ExpenseApprovalHttpTests(ExpenseB3BaseTests):
    def setUp(self):
        super().setUp()
        self.client = Client()

    def test_pending_list_requires_approver(self):
        self.client.force_login(self.manager)
        url = reverse("expense_pending_list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)

    def test_director_sees_pending_register(self):
        self._pending()
        self.client.force_login(self.director)
        response = self.client.get(reverse("expense_pending_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pending expense approvals")

    def test_approve_post(self):
        expense = self._pending()
        self.client.force_login(self.director)
        response = self.client.post(
            reverse("expense_approve", kwargs={"pk": expense.pk}),
            {"remarks": "OK"},
        )
        self.assertEqual(response.status_code, 302)
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.APPROVED)

    def test_centre_b_isolation(self):
        other = create_expense_draft(
            actor=self.director,
            centre=self.centre_b,
            category=self.category,
            **_draft_kwargs(),
        )
        add_expense_attachment(
            actor=self.director,
            expense=other,
            upload=_pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.director, expense=other)
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_b)
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("expense_approve", kwargs={"pk": other.pk}),
            {"remarks": "OK"},
        )
        self.assertIn(response.status_code, (403, 302))
        other.refresh_from_db()
        if response.status_code == 302:
            self.assertEqual(
                other.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL
            )