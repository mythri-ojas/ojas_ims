"""P021-B5 private file and confidential delivery unit tests (F-FILE-01/02)."""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.confidential_delivery import (
    apply_confidential_headers,
    extension_matches_kind,
    safe_content_disposition_filename,
)
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import (
    add_expense_attachment,
    create_expense_draft,
    sanitize_attachment_filename,
    validate_attachment_upload,
)
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment
from apps.finance.private_storage import private_expense_storage
from apps.finance.services import create_official_receipt, record_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import PaymentMode


class FilenameAndValidationTests(TestCase):
    def test_sanitize_strips_path_traversal(self):
        self.assertEqual(sanitize_attachment_filename("../etc/passwd.pdf"), "passwd.pdf")
        self.assertEqual(sanitize_attachment_filename("C:\\Windows\\evil.pdf"), "evil.pdf")
        self.assertNotIn("\n", safe_content_disposition_filename('a"\r\nb.pdf'))

    def test_extension_must_match_kind(self):
        self.assertTrue(extension_matches_kind("invoice.pdf", "application/pdf"))
        self.assertFalse(extension_matches_kind("invoice.exe", "application/pdf"))
        self.assertTrue(extension_matches_kind("noext", "application/pdf"))

    def test_rejects_html_and_mismatch(self):
        html = SimpleUploadedFile("x.html", b"<html>hi</html>", content_type="text/html")
        with self.assertRaises(ValidationError):
            validate_attachment_upload(html)
        mismatched = SimpleUploadedFile(
            "fake.pdf", b"\xff\xd8\xff\xd9", content_type="application/pdf"
        )
        with self.assertRaises(ValidationError):
            validate_attachment_upload(mismatched)

    def test_accepts_valid_pdf(self):
        pdf = SimpleUploadedFile("ok.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        name, kind, size = validate_attachment_upload(pdf)
        self.assertEqual(kind, "application/pdf")
        self.assertEqual(name, "ok.pdf")
        self.assertGreater(size, 0)


class AttachmentDownloadSecurityTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="b5_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b5_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b5_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B5A", name="B5 Centre A")
        self.centre_b = create_centre(actor=self.director, code="B5B", name="B5 Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B5 Cat", code="B5C")
        self.expense = create_expense_draft(
            actor=self.director,
            centre=self.centre_a,
            category=self.cat,
            title="B5 attach",
            expense_date=self.today,
            vendor_name="V",
            amount=Decimal("100.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        self.attachment = add_expense_attachment(
            actor=self.director,
            expense=self.expense,
            upload=SimpleUploadedFile("inv.pdf", b"%PDF-1.4 inv", content_type="application/pdf"),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )

    def test_download_sets_confidential_headers(self):
        c = Client()
        self.assertTrue(c.login(username="b5_dir", password="pass12345"))
        url = reverse(
            "expense_attachment_download",
            kwargs={"pk": self.expense.pk, "attachment_id": self.attachment.pk},
        )
        resp = c.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Cache-Control"], "private, no-store")
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertIn("attachment", resp["Content-Disposition"])

    def test_counsellor_denied(self):
        c = Client()
        self.assertTrue(c.login(username="b5_cou", password="pass12345"))
        url = reverse(
            "expense_attachment_download",
            kwargs={"pk": self.expense.pk, "attachment_id": self.attachment.pk},
        )
        self.assertEqual(c.get(url).status_code, 403)

    def test_cross_centre_manager_404(self):
        c = Client()
        self.assertTrue(c.login(username="b5_mgr", password="pass12345"))
        # Manager has Centre A — create B expense via director and try download.
        exp_b = create_expense_draft(
            actor=self.director,
            centre=self.centre_b,
            category=self.cat,
            title="B only",
            expense_date=self.today,
            vendor_name="V",
            amount=Decimal("50.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        att_b = add_expense_attachment(
            actor=self.director,
            expense=exp_b,
            upload=SimpleUploadedFile("b.pdf", b"%PDF-1.4 b", content_type="application/pdf"),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        url = reverse(
            "expense_attachment_download",
            kwargs={"pk": exp_b.pk, "attachment_id": att_b.pk},
        )
        self.assertEqual(c.get(url).status_code, 404)

    def test_private_storage_rejects_public_url(self):
        with self.assertRaises(ValueError):
            private_expense_storage.url(self.attachment.file.name)
        # Still FileSystemStorage — no AlterField migration required.
        self.assertEqual(private_expense_storage.__class__.__name__, "FileSystemStorage")


class ReceiptConfidentialHeadersTests(TestCase):
    def setUp(self):
        self.admin = make_user(username="b5_rcp_adm", role=User.Role.ADMIN)
        self.counsellor = make_user(username="b5_rcp_cou", role=User.Role.COUNSELLOR)
        course = make_course(name="B5 Receipt", course_code="B5R")
        admission = make_admission(
            course=course,
            agreed_fee="10000.00",
            user=self.admin,
            student_name="B5 Stu",
            mobile="9876577701",
        )
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=False,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=False,
        ):
            self.payment = record_payment(
                admission=admission,
                amount="1000.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="b5-rcp-1",
            )
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=True,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
        ):
            self.receipt = create_official_receipt(payment=self.payment, user=self.admin)

    def test_receipt_html_and_pdf_headers(self):
        c = Client()
        self.assertTrue(c.login(username="b5_rcp_adm", password="pass12345"))
        detail = c.get(reverse("receipt_detail", kwargs={"pk": self.receipt.pk}))
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail["Cache-Control"], "private, no-store")
        pdf = c.get(reverse("receipt_pdf", kwargs={"pk": self.receipt.pk}))
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Cache-Control"], "private, no-store")
        self.assertEqual(pdf["X-Content-Type-Options"], "nosniff")

    def test_blank_role_receipt_denied(self):
        blank = make_user(username="b5_rcp_blank", role=User.Role.COUNSELLOR)
        User.objects.filter(pk=blank.pk).update(role="")
        blank.refresh_from_db()
        c = Client()
        self.assertTrue(c.login(username="b5_rcp_blank", password="pass12345"))
        self.assertEqual(
            c.get(reverse("receipt_detail", kwargs={"pk": self.receipt.pk})).status_code,
            403,
        )

    def test_apply_headers_helper(self):
        resp = apply_confidential_headers(HttpResponse(b"x"))
        self.assertEqual(resp["Cache-Control"], "private, no-store")
