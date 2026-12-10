"""P016-B3 receipt detail, print, PDF, and presentation acceptance tests."""

from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from reportlab.lib.pagesizes import A5

from apps.accounts.models import User
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.models import Receipt, ReceiptSequence
from apps.finance.receipt_pdf import (
    ReceiptPdfError,
    pdf_page_size_points,
    render_receipt_pdf_bytes,
)
from apps.finance.receipt_presentation import (
    build_receipt_presentation,
    pdf_download_filename,
)
from apps.finance.services import (
    approve_fee_change_request,
    create_fee_change_request,
    create_official_receipt,
    payment_official_receipt,
    record_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import PaymentMode, ReceiptStatus
from common.money import amount_in_words, format_inr


def _enable_synthetic():
    return override_settings(
        RECEIPT_ISSUANCE_ENABLED=True,
        RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
        RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
        RECEIPT_VOID_INTEGRATION_READY=False,
    )


class ReceiptPresentationBase(TestCase):
    def setUp(self):
        self.admin = make_user(username="rx_admin", role=User.Role.ADMIN)
        self.director = make_user(username="rx_dir", role=User.Role.DIRECTOR)
        self.finance = make_user(username="rx_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="rx_cou", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Receipt Present Course", course_code="RP")
        self.course.standard_fee = Decimal("18000.00")
        self.course.save(update_fields=["standard_fee", "updated_at"])

    def _admission(self, *, fee="15000.00", standard=None, name="RX Student", mobile="9876542001"):
        adm = make_admission(
            course=self.course,
            agreed_fee=fee,
            user=self.admin,
            student_name=name,
            mobile=mobile,
        )
        if standard is not None:
            adm.standard_fee_at_admission = standard
            adm.save(update_fields=["standard_fee_at_admission", "updated_at"])
        elif self.course.standard_fee is not None and adm.standard_fee_at_admission is None:
            adm.standard_fee_at_admission = self.course.standard_fee
            adm.save(update_fields=["standard_fee_at_admission", "updated_at"])
        return adm

    def _issue(self, admission, amount, *, key, mode=PaymentMode.CASH, ref=""):
        # With synthetic issuance enabled, record_payment creates the MOT receipt.
        payment = record_payment(
            admission=admission,
            amount=amount,
            mode=mode,
            user=self.admin,
            idempotency_key=key,
            external_reference=ref,
        )
        receipt = payment_official_receipt(payment)
        if receipt is None:
            receipt = create_official_receipt(payment=payment, user=self.admin)
        return receipt


@_enable_synthetic()
class ReceiptPresentationAcceptanceTests(ReceiptPresentationBase):
    def test_scenario_a_standard_receipt_html_and_pdf(self):
        adm = self._admission(standard=Decimal("18000.00"))
        self._issue(adm, "5000.00", key="rx-a1")
        r2 = self._issue(adm, "3000.00", key="rx-a2")
        rx = build_receipt_presentation(r2)
        self.assertEqual(rx["standard_fee_display"], format_inr("18000"))
        self.assertEqual(rx["agreed_fee_display"], format_inr("15000"))
        self.assertEqual(rx["previous_paid_display"], format_inr("5000"))
        self.assertEqual(rx["current_payment_display"], format_inr("3000"))
        self.assertEqual(rx["total_paid_display"], format_inr("8000"))
        self.assertEqual(rx["outstanding_display"], format_inr("7000"))
        self.assertEqual(rx["amount_in_words"], "Rupees Three Thousand Only")
        self.assertEqual(rx["company_name"], "Mythri Ojas Technologies Private Limited")
        self.assertIn("Ananthapur", rx["address_lines"][0])
        self.assertEqual(rx["phone"], "78991 83931")
        self.assertEqual(rx["email"], "info@mythriojas.com")
        self.assertEqual(rx["website"], "https://mythriojas.com")
        self.assertEqual(rx["copy_label"], "Student Copy")
        self.assertNotIn("GSTIN", str(rx.values()))
        pdf = render_receipt_pdf_bytes(r2)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertIn(b"MOT", pdf)
        self.assertEqual(pdf_page_size_points(), A5)
        # Financial strings appear in PDF content streams (may be compressed;
        # also assert via presentation equality already done).
        self.assertEqual(amount_in_words(r2.payment_amount_snapshot), rx["amount_in_words"])

    def test_scenario_b_initial_payment(self):
        adm = self._admission()
        receipt = self._issue(adm, "5000.00", key="rx-b1")
        rx = build_receipt_presentation(receipt)
        self.assertEqual(rx["previous_paid_display"], format_inr("0"))
        self.assertEqual(rx["current_payment_display"], format_inr("5000"))
        self.assertEqual(rx["total_paid_display"], format_inr("5000"))
        self.assertEqual(rx["outstanding_display"], format_inr("10000"))

    def test_scenario_c_fully_paid(self):
        adm = self._admission()
        self._issue(adm, "12000.00", key="rx-c1")
        receipt = self._issue(adm, "3000.00", key="rx-c2")
        rx = build_receipt_presentation(receipt)
        self.assertEqual(rx["total_paid_display"], format_inr("15000"))
        self.assertEqual(rx["outstanding_display"], format_inr("0"))

    def test_scenario_d_unknown_standard_fee(self):
        adm = self._admission()
        adm.standard_fee_at_admission = None
        adm.save(update_fields=["standard_fee_at_admission", "updated_at"])
        receipt = self._issue(adm, "1000.00", key="rx-d1")
        self.assertIsNone(receipt.standard_fee_snapshot)
        rx = build_receipt_presentation(receipt)
        self.assertEqual(rx["standard_fee_display"], "Not recorded")
        self.assertNotEqual(rx["standard_fee_display"], format_inr("0"))

    def test_scenario_e_decimal_payment(self):
        adm = self._admission()
        receipt = self._issue(adm, "1500.50", key="rx-e1")
        rx = build_receipt_presentation(receipt)
        self.assertEqual(rx["current_payment_display"], "₹1,500.50")
        self.assertEqual(
            rx["amount_in_words"],
            "Rupees One Thousand Five Hundred and Fifty Paise Only",
        )

    def test_scenario_f_repeated_pdf_download(self):
        adm = self._admission()
        receipt = self._issue(adm, "2000.00", key="rx-f1")
        before_seq = ReceiptSequence.objects.get(key="MOT").next_number
        before_count = Receipt.objects.count()
        self.client.force_login(self.admin)
        url = reverse("receipt_pdf", args=[receipt.pk])
        r1 = self.client.get(url)
        r2 = self.client.get(url)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r1["Content-Type"], "application/pdf")
        self.assertIn("no-store", r1["Cache-Control"])
        self.assertIn('filename="MOT', r1["Content-Disposition"])
        receipt.refresh_from_db()
        self.assertEqual(Receipt.objects.count(), before_count)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before_seq)
        self.assertEqual(receipt.payment_amount_snapshot, Decimal("2000.00"))

    def test_scenario_g_fee_change_preserves_snapshot(self):
        adm = self._admission()
        receipt = self._issue(adm, "8000.00", key="rx-g1")
        original_agreed = receipt.agreed_fee_snapshot
        original_outstanding = receipt.outstanding_snapshot
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee=Decimal("12000.00"),
            reason="Discount approved in test",
            user=self.counsellor,
        )
        approve_fee_change_request(request_obj=req, reviewer=self.director, review_remarks="")
        receipt.refresh_from_db()
        rx = build_receipt_presentation(receipt)
        self.assertEqual(receipt.agreed_fee_snapshot, original_agreed)
        self.assertEqual(receipt.outstanding_snapshot, original_outstanding)
        self.assertEqual(rx["agreed_fee_display"], format_inr(original_agreed))

    def test_scenario_h_batch_transfer_preserves_snapshot(self):
        adm = self._admission()
        batch_a_number = adm.batch.batch_number
        receipt = self._issue(adm, "2500.00", key="rx-h1")
        batch_b = make_batch_for_course(
            self.course,
            user=self.admin,
            mobile="9000222444",
            name="RX Transfer Faculty",
        )
        adm.batch = batch_b
        adm.save(update_fields=["batch", "updated_at"])
        receipt.refresh_from_db()
        rx = build_receipt_presentation(receipt)
        self.assertEqual(rx["batch_number"], batch_a_number)
        self.assertNotEqual(rx["batch_number"], batch_b.batch_number)

    def test_scenario_i_unauthorized_download(self):
        adm = self._admission()
        receipt = self._issue(adm, "1000.00", key="rx-i1")
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("receipt_pdf", args=[receipt.pk]))
        self.assertIn(response.status_code, (403, 302))
        if response.status_code == 200:
            self.fail("Counsellor must not download receipt PDF")
        # Body must not be a PDF payload
        self.assertFalse(response.content.startswith(b"%PDF"))

    def test_scenario_j_void_presentation(self):
        adm = self._admission()
        receipt = self._issue(adm, "1000.00", key="rx-j1")
        # Bypass application save freeze for synthetic VOID fixture via queryset update
        # (B19/P021 remaining risk — presentation-only verification).
        Receipt.objects.filter(pk=receipt.pk).update(
            status=ReceiptStatus.VOID,
            voided_at=timezone.now(),
            voided_by=self.director,
            void_reason="Synthetic void for presentation test",
        )
        receipt.refresh_from_db()
        rx = build_receipt_presentation(receipt)
        self.assertTrue(rx["is_void"])
        self.assertEqual(rx["status_label"], "VOID")
        self.assertEqual(rx["receipt_number"], receipt.receipt_number)
        self.assertIn("Synthetic void", rx["void_reason"])
        self.assertEqual(pdf_download_filename(receipt), f"{receipt.receipt_number}-VOID.pdf")
        pdf = render_receipt_pdf_bytes(receipt)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.client.force_login(self.admin)
        html = self.client.get(reverse("receipt_detail", args=[receipt.pk]))
        self.assertEqual(html.status_code, 200)
        self.assertContains(html, "VOID")
        self.assertContains(html, receipt.receipt_number)

    def test_scenario_k_pdf_failure_preserves_receipt(self):
        adm = self._admission()
        receipt = self._issue(adm, "1000.00", key="rx-k1")
        before_seq = ReceiptSequence.objects.get(key="MOT").next_number
        with mock.patch(
            "apps.finance.views.render_receipt_pdf_bytes",
            side_effect=ReceiptPdfError("safe failure"),
        ):
            self.client.force_login(self.admin)
            response = self.client.get(reverse("receipt_pdf", args=[receipt.pk]))
        self.assertEqual(response.status_code, 302)
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before_seq)

    def test_scenario_l_long_content(self):
        long_name = "A" * 80 + " Student"
        long_course = "Advanced " + ("CourseName" * 8)
        self.course.name = long_course
        self.course.save(update_fields=["name", "updated_at"])
        adm = self._admission(name=long_name, mobile="9876542012")
        receipt = self._issue(
            adm,
            "1100.00",
            key="rx-l1",
            mode=PaymentMode.UPI,
            ref="UPI-" + ("X" * 40),
        )
        # Refresh course name snapshot was taken at issuance from admission.course.name
        rx = build_receipt_presentation(receipt)
        self.assertEqual(rx["student_name"], long_name)
        pdf = render_receipt_pdf_bytes(receipt)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertGreater(len(pdf), 1000)

    def test_scenario_m_historical_payment_no_actions(self):
        adm = self._admission(mobile="9876542013")
        with override_settings(RECEIPT_ISSUANCE_ENABLED=False):
            payment = record_payment(
                admission=adm,
                amount="900.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="rx-m1",
            )
        self.assertIsNone(payment_official_receipt(payment))
        before = ReceiptSequence.objects.get(key="MOT").next_number
        self.client.force_login(self.admin)
        detail = self.client.get(reverse("admission_detail", args=[adm.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "No official receipt")
        self.assertNotContains(detail, "Download PDF")
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before)

    def test_view_permissions_and_escaping(self):
        adm = self._admission(
            name='Student <script>alert(1)</script>',
            mobile="9876542014",
        )
        receipt = self._issue(adm, "1000.00", key="rx-esc1")
        self.client.force_login(self.admin)
        response = self.client.get(reverse("receipt_detail", args=[receipt.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "FEE PAYMENT RECEIPT")
        self.assertContains(response, "Student Copy")
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;")

        self.client.force_login(self.counsellor)
        denied = self.client.get(reverse("receipt_print", args=[receipt.pk]))
        self.assertIn(denied.status_code, (403, 302))

    def test_print_and_detail_authorized_roles(self):
        adm = self._admission(mobile="9876542015")
        receipt = self._issue(adm, "1000.00", key="rx-role1")
        for user in (self.admin, self.director, self.finance):
            self.client.force_login(user)
            detail = self.client.get(reverse("receipt_detail", args=[receipt.pk]))
            printer = self.client.get(reverse("receipt_print", args=[receipt.pk]))
            self.assertEqual(detail.status_code, 200, user.username)
            self.assertEqual(printer.status_code, 200, user.username)

    def test_branding_omits_statutory_ids(self):
        adm = self._admission(mobile="9876542016")
        receipt = self._issue(adm, "1000.00", key="rx-brand1")
        self.client.force_login(self.admin)
        html = self.client.get(reverse("receipt_detail", args=[receipt.pk])).content.decode()
        article = html.split('class="ojas-receipt"', 1)[-1].split("</article>", 1)[0].lower()
        self.assertNotIn("gstin", article)
        self.assertNotIn("tax invoice", article)
        self.assertNotIn("signature", article)
        # Avoid matching HTML tags such as <span>; require labelled statutory tokens.
        self.assertNotRegex(article, r"\bcin\b")
        self.assertNotRegex(article, r"\bpan\b")
