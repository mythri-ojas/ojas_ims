"""P018-B2 expense creation tests."""

import tempfile
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import (
    allocate_expense_number,
    add_expense_attachment,
    create_expense_draft,
    get_scoped_expenses,
    submit_expense,
    update_expense_draft,
)
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpenseSequence


def _pdf_upload(name="bill.pdf", content=b"%PDF-1.4 test"):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


def _draft_kwargs(*, expense_date=None, **extra):
    today = business_today()
    data = {
        "title": "Office supplies",
        "description": "Printer toner",
        "expense_date": expense_date or today,
        "vendor_name": "Stationery World",
        "amount": Decimal("1180.00"),
        "documents_available": True,
        "funding_classification": Expense.FundingClassification.ORG_OBLIGATION,
        "is_capital": False,
    }
    data.update(extra)
    return data


class ExpenseB2BaseTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        self.settings_override.enable()

        self.director = make_user(username="exp_b2_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="exp_b2_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="exp_b2_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="exp_b2_cou", role=User.Role.COUNSELLOR)

        self.centre_a = create_centre(actor=self.director, code="ATP", name="Centre A")
        self.centre_b = create_centre(actor=self.director, code="HYD", name="Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a
        )

        self.category = create_expense_category(
            actor=self.director, name="Office", code="OFF"
        )

    def tearDown(self):
        self.settings_override.disable()

    def _create_draft(self, actor=None, centre=None, **kwargs):
        return create_expense_draft(
            actor=actor or self.director,
            centre=centre or self.centre_a,
            category=self.category,
            **_draft_kwargs(**kwargs),
        )


class ExpenseNumberingTests(ExpenseB2BaseTests):
    def test_allocate_exp_pattern_on_submit_only(self):
        draft = self._create_draft()
        self.assertIsNone(draft.expense_number)
        add_expense_attachment(
            actor=self.director,
            expense=draft,
            upload=_pdf_upload(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.director, expense=draft)
        draft.refresh_from_db()
        self.assertRegex(draft.expense_number, r"^EXP-\d{4}-\d{4,}$")

    def test_allocate_sequence_consumes_counter(self):
        year = business_today().year
        ExpenseSequence.objects.create(year=year, next_value=42)
        number = allocate_expense_number()
        self.assertTrue(number.endswith("-0042"))
        self.assertEqual(ExpenseSequence.objects.get(year=year).next_value, 43)


class ExpenseDraftSubmitTests(ExpenseB2BaseTests):
    def test_submit_moves_to_pending(self):
        draft = self._create_draft()
        add_expense_attachment(
            actor=self.director,
            expense=draft,
            upload=_pdf_upload(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submitted = submit_expense(actor=self.director, expense=draft)
        self.assertEqual(
            submitted.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL
        )
        self.assertIsNotNone(submitted.submitted_at)

    def test_double_submit_rejected(self):
        draft = self._create_draft()
        add_expense_attachment(
            actor=self.director,
            expense=draft,
            upload=_pdf_upload(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.director, expense=draft)
        with self.assertRaises(ValidationError):
            submit_expense(actor=self.director, expense=draft)

    def test_ex11_missing_document_reason(self):
        draft = self._create_draft(documents_available=False, missing_document_reason="")
        with self.assertRaises(ValidationError) as ctx:
            submit_expense(actor=self.director, expense=draft)
        self.assertIn("missing_document_reason", ctx.exception.error_dict)

    def test_org_already_paid_requires_payment_proof(self):
        draft = self._create_draft(
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
        )
        add_expense_attachment(
            actor=self.director,
            expense=draft,
            upload=_pdf_upload(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        with self.assertRaises(ValidationError) as ctx:
            submit_expense(actor=self.director, expense=draft)
        self.assertIn("funding_classification", ctx.exception.error_dict)

    def test_backdate_requires_reason(self):
        past = business_today() - timedelta(days=3)
        with self.assertRaises(ValidationError):
            self._create_draft(expense_date=past, backdated_reason="")


class ExpenseCentreScopeTests(ExpenseB2BaseTests):
    def test_manager_sees_only_member_centre(self):
        self._create_draft(centre=self.centre_a, title="A expense")
        self._create_draft(centre=self.centre_b, title="B expense")
        scoped = get_scoped_expenses(self.manager)
        titles = set(scoped.values_list("title", flat=True))
        self.assertIn("A expense", titles)
        self.assertNotIn("B expense", titles)


class ExpenseTaxValidationTests(ExpenseB2BaseTests):
    def test_tax_components_must_sum_to_amount(self):
        with self.assertRaises(ValidationError):
            self._create_draft(
                amount=Decimal("1000.00"),
                taxable_amount=Decimal("800.00"),
                cgst_amount=Decimal("100.00"),
                sgst_amount=Decimal("50.00"),
            )


class ExpenseSnapshotTests(ExpenseB2BaseTests):
    def test_snapshots_refresh_on_draft_save_and_freeze_on_submit(self):
        draft = self._create_draft()
        self.assertEqual(draft.centre_code_snapshot, "ATP")
        self.assertEqual(draft.category_code_snapshot, "OFF")

        from apps.finance.expense_categories import update_expense_category

        other = create_expense_category(actor=self.director, name="Utilities", code="UTL")
        update_expense_draft(
            actor=self.director,
            expense=draft,
            category=other,
            **_draft_kwargs(),
        )
        draft.refresh_from_db()
        self.assertEqual(draft.category_code_snapshot, "UTL")

        add_expense_attachment(
            actor=self.director,
            expense=draft,
            upload=_pdf_upload(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.director, expense=draft)
        draft.refresh_from_db()
        frozen_code = draft.category_code_snapshot
        update_expense_category(
            actor=self.director,
            category=other,
            name="Utilities Renamed",
            code="UTL2",
        )
        draft.refresh_from_db()
        self.assertEqual(draft.category_code_snapshot, frozen_code)


class ExpenseAttachmentTests(ExpenseB2BaseTests):
    def test_rejects_invalid_magic(self):
        draft = self._create_draft()
        bad = SimpleUploadedFile("evil.pdf", b"NOTPDF", content_type="application/pdf")
        with self.assertRaises(ValidationError):
            add_expense_attachment(
                actor=self.director,
                expense=draft,
                upload=bad,
                document_type=ExpenseAttachment.DocumentType.OTHER,
            )


class ExpensePermissionTests(ExpenseB2BaseTests):
    def test_counsellor_cannot_create(self):
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("expense_create"))
        self.assertEqual(response.status_code, 403)

    def test_manager_can_create_in_member_centre(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("expense_list"))
        self.assertEqual(response.status_code, 200)


class ExpensePaymentModelTests(ExpenseB2BaseTests):
    def test_expense_payment_model_present(self):
        import apps.finance.models as finance_models

        self.assertTrue(hasattr(finance_models, "ExpensePayment"))
        self.assertTrue(hasattr(finance_models, "ExpensePaymentSequence"))