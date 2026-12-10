"""P021-B4 focused financial integrity unit tests (F-FIN-01 / F-FIN-02)."""

from __future__ import annotations

from decimal import Decimal

from django.contrib.admin.sites import site as admin_site
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.admin import ExpensePaymentAdmin, PaymentAdmin, ReceiptAdmin
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, Payment, Receipt
from apps.finance.services import create_official_receipt, record_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import PaymentMode, PaymentStatus


class ReceiptCallerGatingTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b4_rcp_adm", role=User.Role.ADMIN)
        self.course = make_course(name="B4 Receipt Course", course_code="B4R")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="10000.00",
            user=self.admin,
            student_name="B4 Receipt Stu",
            mobile="9876544401",
        )
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=False,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=False,
        ):
            self.payment = record_payment(
                admission=self.admission,
                amount="1000.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="b4-rcp-1",
            )

    def test_direct_create_blocked_when_issuance_disabled(self):
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=False,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=False,
            RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
        ):
            with self.assertRaises(ValidationError) as ctx:
                create_official_receipt(payment=self.payment, user=self.admin)
        self.assertIn("RECEIPT_ISSUANCE_ENABLED", str(ctx.exception))
        self.assertFalse(Receipt.objects.filter(payment=self.payment).exists())

    @override_settings(
        RECEIPT_ISSUANCE_ENABLED=True,
        RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    )
    def test_direct_create_allowed_when_synthetic_active(self):
        receipt = create_official_receipt(payment=self.payment, user=self.admin)
        self.assertTrue(receipt.receipt_number.startswith("MOT"))
        self.assertEqual(receipt.payment_id, self.payment.pk)

    def test_reversed_payment_cannot_receive_receipt(self):
        self.payment.status = PaymentStatus.REVERSED
        self.payment.reversed_by = self.admin
        self.payment.reversed_at = timezone.now()
        self.payment.reversal_reason = "test reverse for gate"
        self.payment.save()
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=True,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
        ):
            with self.assertRaises(ValidationError):
                create_official_receipt(payment=self.payment, user=self.admin)


class ExpensePaymentImmutabilityTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="b4_exp_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b4_exp_adm", role=User.Role.ADMIN)
        self.centre = create_centre(actor=self.director, code="B4E", name="B4 Exp Centre")
        assign_user_to_centre(
            actor=self.director, user=self.director, centre=self.centre, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B4 Exp Cat", code="B4EC")
        exp = create_expense_draft(
            actor=self.director,
            centre=self.centre,
            category=self.cat,
            title="B4 immutable",
            expense_date=self.today,
            vendor_name="Vendor",
            amount=Decimal("5000.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        add_expense_attachment(
            actor=self.director,
            expense=exp,
            upload=SimpleUploadedFile("b4.pdf", b"%PDF-1.4 b4", content_type="application/pdf"),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.director, expense=exp)
        approve_expense(actor=self.admin, expense=exp)
        self.payment = record_expense_payment(
            actor=self.director,
            expense=exp,
            amount="2000.00",
            mode="CASH",
            payment_date=self.today,
        )

    def test_save_freezes_amount_and_number(self):
        self.payment.amount = Decimal("1.00")
        self.payment.payment_number = "EXPPAY-HACK"
        self.payment.save()
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.amount, Decimal("2000.00"))
        self.assertNotEqual(self.payment.payment_number, "EXPPAY-HACK")

    def test_save_cannot_clear_reversal_after_reverse(self):
        reverse_expense_payment(
            actor=self.director, payment=self.payment, reason="B4 reverse lock"
        )
        self.payment.refresh_from_db()
        self.payment.status = ExpensePayment.Status.POSTED
        self.payment.reversal_reason = ""
        self.payment.reversed_by = None
        self.payment.reversed_at = None
        self.payment.save()
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, ExpensePayment.Status.REVERSED)
        self.assertTrue(self.payment.reversal_reason)


class AdminFinancialChangeDeniedTests(TestCase):
    def test_payment_admin_change_denied(self):
        user = make_user(username="b4_adm_fin", role=User.Role.FINANCE, is_staff=True)
        request = RequestFactory().get("/admin/")
        request.user = user
        admin = PaymentAdmin(Payment, admin_site)
        self.assertTrue(admin.has_module_permission(request))
        self.assertTrue(admin.has_view_permission(request))
        self.assertFalse(admin.has_change_permission(request))
        self.assertFalse(admin.has_add_permission(request))
        self.assertFalse(admin.has_delete_permission(request))

    def test_expense_payment_admin_change_denied(self):
        user = make_user(username="b4_adm_dir", role=User.Role.DIRECTOR, is_staff=True)
        request = RequestFactory().get("/admin/")
        request.user = user
        admin = ExpensePaymentAdmin(ExpensePayment, admin_site)
        self.assertFalse(admin.has_change_permission(request))

    def test_receipt_admin_change_denied(self):
        user = make_user(username="b4_adm_rcp", role=User.Role.ADMIN, is_staff=True)
        request = RequestFactory().get("/admin/")
        request.user = user
        admin = ReceiptAdmin(Receipt, admin_site)
        self.assertFalse(admin.has_change_permission(request))
