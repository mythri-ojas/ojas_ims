"""P016-B4 automatic receipt VOID integrated with payment reversal."""

from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from reportlab.lib.pagesizes import A5

from apps.accounts.models import User
from apps.admissions.services import cancel_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.models import Payment, Receipt, ReceiptSequence
from apps.finance.receipt_pdf import pdf_page_size_points, render_receipt_pdf_bytes
from apps.finance.receipt_presentation import (
    build_receipt_presentation,
    pdf_download_filename,
)
from apps.finance.services import (
    admission_has_financial_history,
    approve_fee_change_request,
    create_fee_change_request,
    ensure_mot_receipt_sequence,
    net_paid,
    outstanding_balance,
    payment_official_receipt,
    payment_status_for,
    record_payment,
    reverse_payment,
    todays_gross_recorded_collections,
    todays_net_recorded_activity,
    todays_reversal_adjustments,
    void_official_receipt,
)
from apps.finance.tests.test_payment_core import make_admission
from common.choices import (
    AdmissionPaymentStatus,
    FeeChangeRequestStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)


def _enable_synthetic(**extra):
    opts = {
        "RECEIPT_ISSUANCE_ENABLED": True,
        "RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED": True,
        "RECEIPT_EXTERNAL_REGISTER_VERIFIED": False,
        "RECEIPT_VOID_INTEGRATION_READY": False,
    }
    opts.update(extra)
    return override_settings(**opts)


@_enable_synthetic()
class ReceiptVoidReversalTests(TestCase):
    def setUp(self):
        self.director = make_user(username="void_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="void_admin", role=User.Role.ADMIN)
        self.finance = make_user(username="void_fin", role=User.Role.FINANCE)
        self.manager = make_user(username="void_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="void_cou", role=User.Role.COUNSELLOR)
        self.course = make_course(name="Void Course", course_code="VC")

    def _admission(self, *, fee="15000.00", mobile="9876530001", name="Void Student"):
        return make_admission(
            course=self.course,
            agreed_fee=fee,
            user=self.admin,
            student_name=name,
            mobile=mobile,
        )

    def _pay(self, admission, amount, *, key, mode=PaymentMode.CASH):
        return record_payment(
            admission=admission,
            amount=amount,
            mode=mode,
            user=self.admin,
            idempotency_key=key,
            external_reference="" if mode == PaymentMode.CASH else f"REF-{key}",
        )

    def test_scenario_a_basic_receipt_bearing_reversal(self):
        adm = self._admission(mobile="9876530101")
        pay = self._pay(adm, "5000.00", key="void-a1")
        receipt = payment_official_receipt(pay)
        self.assertIsNotNone(receipt)
        self.assertEqual(receipt.receipt_number, "MOT20270")
        snap_amount = receipt.payment_amount_snapshot
        snap_total = receipt.total_valid_paid_snapshot

        reverse_payment(
            payment=pay,
            user=self.director,
            reason="Duplicate cash entry",
        )
        pay.refresh_from_db()
        receipt.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.REVERSED)
        self.assertEqual(pay.amount, Decimal("5000.00"))
        self.assertEqual(receipt.status, ReceiptStatus.VOID)
        self.assertEqual(receipt.receipt_number, "MOT20270")
        self.assertEqual(receipt.payment_amount_snapshot, snap_amount)
        self.assertEqual(receipt.total_valid_paid_snapshot, snap_total)
        self.assertEqual(receipt.voided_by_id, self.director.pk)
        self.assertEqual(receipt.void_reason, "Duplicate cash entry")
        self.assertEqual(pay.reversed_at, receipt.voided_at)
        self.assertEqual(net_paid(adm), Decimal("0.00"))
        self.assertEqual(outstanding_balance(adm), Decimal("15000.00"))
        self.assertEqual(payment_status_for(adm), AdmissionPaymentStatus.UNPAID)

    def test_scenario_b_multiple_installments(self):
        adm = self._admission(mobile="9876530102")
        pay_a = self._pay(adm, "5000.00", key="void-b1")
        pay_b = self._pay(adm, "3000.00", key="void-b2")
        r_a = payment_official_receipt(pay_a)
        r_b = payment_official_receipt(pay_b)
        b_prev = r_b.previous_valid_paid_snapshot
        b_total = r_b.total_valid_paid_snapshot
        b_out = r_b.outstanding_snapshot

        reverse_payment(payment=pay_a, user=self.director, reason="Wrong first installment")
        pay_a.refresh_from_db()
        pay_b.refresh_from_db()
        r_a.refresh_from_db()
        r_b.refresh_from_db()
        self.assertEqual(pay_a.status, PaymentStatus.REVERSED)
        self.assertEqual(r_a.status, ReceiptStatus.VOID)
        self.assertEqual(pay_b.status, PaymentStatus.POSTED)
        self.assertEqual(r_b.status, ReceiptStatus.ISSUED)
        self.assertEqual(r_b.previous_valid_paid_snapshot, b_prev)
        self.assertEqual(r_b.total_valid_paid_snapshot, b_total)
        self.assertEqual(r_b.outstanding_snapshot, b_out)
        self.assertEqual(net_paid(adm), Decimal("3000.00"))
        self.assertEqual(outstanding_balance(adm), Decimal("12000.00"))

    def test_scenario_c_fully_paid_partial_after_reverse(self):
        adm = self._admission(mobile="9876530103")
        self._pay(adm, "10000.00", key="void-c1")
        pay = self._pay(adm, "5000.00", key="void-c2")
        self.assertEqual(payment_status_for(adm), AdmissionPaymentStatus.FULLY_PAID)
        reverse_payment(payment=pay, user=self.director, reason="Overstated final installment")
        self.assertEqual(net_paid(adm), Decimal("10000.00"))
        self.assertEqual(outstanding_balance(adm), Decimal("5000.00"))
        self.assertEqual(payment_status_for(adm), AdmissionPaymentStatus.PARTIALLY_PAID)
        self.assertEqual(
            payment_official_receipt(pay).status,
            ReceiptStatus.VOID,
        )

    def test_scenario_d_historical_without_receipt(self):
        adm = self._admission(mobile="9876530104")
        with override_settings(RECEIPT_ISSUANCE_ENABLED=False):
            pay = self._pay(adm, "2000.00", key="void-d1")
        self.assertIsNone(payment_official_receipt(pay))
        before = ReceiptSequence.objects.get(key="MOT").next_number
        reverse_payment(payment=pay, user=self.director, reason="Legacy correction")
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.REVERSED)
        self.assertIsNone(payment_official_receipt(pay))
        self.assertEqual(Receipt.objects.filter(payment=pay).count(), 0)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before)

    def test_scenario_e_duplicate_reversal(self):
        adm = self._admission(mobile="9876530105")
        pay = self._pay(adm, "1500.00", key="void-e1")
        reverse_payment(payment=pay, user=self.director, reason="First reverse")
        pay.refresh_from_db()
        receipt = payment_official_receipt(pay)
        first_rev_at = pay.reversed_at
        first_void_at = receipt.voided_at
        first_reason = pay.reversal_reason
        with self.assertRaises(ValidationError):
            reverse_payment(payment=pay, user=self.director, reason="Second reverse")
        pay.refresh_from_db()
        receipt.refresh_from_db()
        self.assertEqual(pay.reversed_at, first_rev_at)
        self.assertEqual(receipt.voided_at, first_void_at)
        self.assertEqual(pay.reversal_reason, first_reason)
        self.assertEqual(receipt.void_reason, first_reason)
        self.assertEqual(net_paid(adm), Decimal("0.00"))

    def test_scenario_f_unauthorized_reversal(self):
        adm = self._admission(mobile="9876530106")
        pay = self._pay(adm, "1200.00", key="void-f1")
        for user in (self.admin, self.finance, self.manager, self.counsellor):
            with self.assertRaises(ValidationError):
                reverse_payment(payment=pay, user=user, reason="Should fail")
        pay.refresh_from_db()
        receipt = payment_official_receipt(pay)
        self.assertEqual(pay.status, PaymentStatus.POSTED)
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)
        self.assertEqual(net_paid(adm), Decimal("1200.00"))

        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse("reverse_payment", kwargs={"pk": pay.pk}),
            {
                "reversal_reason": "UI unauthorized",
                "confirm_erroneous_entry": "on",
            },
        )
        self.assertEqual(resp.status_code, 403)

    def test_scenario_g_missing_reason(self):
        adm = self._admission(mobile="9876530107")
        pay = self._pay(adm, "800.00", key="void-g1")
        with self.assertRaises(ValidationError):
            reverse_payment(payment=pay, user=self.director, reason="   ")
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.POSTED)
        self.assertEqual(payment_official_receipt(pay).status, ReceiptStatus.ISSUED)

        self.client.force_login(self.director)
        resp = self.client.post(
            reverse("reverse_payment", kwargs={"pk": pay.pk}),
            {"reversal_reason": "", "confirm_erroneous_entry": "on"},
        )
        self.assertEqual(resp.status_code, 400)
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.POSTED)

    def test_scenario_h_void_failure_rollback(self):
        adm = self._admission(mobile="9876530108")
        pay = self._pay(adm, "900.00", key="void-h1")
        with mock.patch(
            "apps.finance.services.void_official_receipt",
            side_effect=ValidationError("forced void failure"),
        ):
            with self.assertRaises(ValidationError):
                reverse_payment(payment=pay, user=self.director, reason="Will fail void")
        pay.refresh_from_db()
        receipt = payment_official_receipt(pay)
        self.assertEqual(pay.status, PaymentStatus.POSTED)
        self.assertIsNone(pay.reversed_at)
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)
        self.assertEqual(net_paid(adm), Decimal("900.00"))

    def test_scenario_i_audit_log_failure_rollback(self):
        adm = self._admission(mobile="9876530109")
        pay = self._pay(adm, "700.00", key="void-i1")
        with mock.patch(
            "apps.finance.services.logger.info",
            side_effect=RuntimeError("audit write failed"),
        ):
            with self.assertRaises(RuntimeError):
                reverse_payment(payment=pay, user=self.director, reason="Audit fail")
        pay.refresh_from_db()
        receipt = payment_official_receipt(pay)
        self.assertEqual(pay.status, PaymentStatus.POSTED)
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)

    def test_scenario_j_sequence_preservation(self):
        ensure_mot_receipt_sequence()
        adm = self._admission(mobile="9876530110")
        pay_a = self._pay(adm, "1000.00", key="void-j1")
        pay_b = self._pay(adm, "1000.00", key="void-j2")
        r_a = payment_official_receipt(pay_a)
        r_b = payment_official_receipt(pay_b)
        self.assertEqual(r_a.receipt_number, "MOT20270")
        self.assertEqual(r_b.receipt_number, "MOT20271")
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, 20272)

        reverse_payment(payment=pay_a, user=self.director, reason="Sequence check")
        r_a.refresh_from_db()
        r_b.refresh_from_db()
        self.assertEqual(r_a.status, ReceiptStatus.VOID)
        self.assertEqual(r_b.status, ReceiptStatus.ISSUED)
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, 20272)

        pay_c = self._pay(adm, "500.00", key="void-j3")
        r_c = payment_official_receipt(pay_c)
        self.assertEqual(r_c.receipt_number, "MOT20272")
        self.assertNotEqual(r_c.receipt_number, "MOT20270")
        self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, 20273)

    def test_scenario_k_fee_change_interaction(self):
        adm = self._admission(mobile="9876530111")
        pay = self._pay(adm, "5000.00", key="void-k1")
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee="14000.00",
            reason="Scholarship adjustment",
            user=self.counsellor,
        )
        approve_fee_change_request(
            request_obj=req,
            reviewer=self.director,
            review_remarks="Approved",
        )
        adm.refresh_from_db()
        self.assertEqual(adm.agreed_fee, Decimal("14000.00"))
        receipt = payment_official_receipt(pay)
        original_agreed_snap = receipt.agreed_fee_snapshot

        reverse_payment(payment=pay, user=self.director, reason="After fee change")
        adm.refresh_from_db()
        receipt.refresh_from_db()
        self.assertEqual(adm.agreed_fee, Decimal("14000.00"))
        self.assertEqual(receipt.agreed_fee_snapshot, original_agreed_snap)
        self.assertEqual(net_paid(adm), Decimal("0.00"))
        self.assertEqual(outstanding_balance(adm), Decimal("14000.00"))

    def test_scenario_l_pending_fee_change(self):
        adm = self._admission(mobile="9876530112")
        pay = self._pay(adm, "4000.00", key="void-l1")
        req = create_fee_change_request(
            admission=adm,
            proposed_agreed_fee="12000.00",
            reason="Pending review",
            user=self.counsellor,
        )
        reverse_payment(payment=pay, user=self.director, reason="While pending")
        req.refresh_from_db()
        self.assertEqual(req.status, FeeChangeRequestStatus.PENDING)
        # Future approval revalidates against current valid paid (now zero).
        approve_fee_change_request(
            request_obj=req,
            reviewer=self.director,
            review_remarks="Still ok",
        )
        adm.refresh_from_db()
        self.assertEqual(adm.agreed_fee, Decimal("12000.00"))
        self.assertEqual(net_paid(adm), Decimal("0.00"))

    def test_scenario_m_batch_transfer(self):
        adm = self._admission(mobile="9876530113")
        pay = self._pay(adm, "2500.00", key="void-m1")
        receipt = payment_official_receipt(pay)
        batch_a_id = pay.batch_at_payment_id
        batch_a_number = receipt.batch_number_snapshot
        batch_b = make_batch_for_course(
            self.course,
            user=self.manager,
            mobile="9000888777",
            name="Void Transfer Faculty",
        )
        adm.batch = batch_b
        adm.save(update_fields=["batch", "updated_at"])

        reverse_payment(payment=pay, user=self.director, reason="Batch attribution")
        pay.refresh_from_db()
        receipt.refresh_from_db()
        adm.refresh_from_db()
        self.assertEqual(pay.batch_at_payment_id, batch_a_id)
        self.assertEqual(receipt.batch_number_snapshot, batch_a_number)
        self.assertEqual(adm.batch_id, batch_b.pk)

    def test_scenario_n_cross_date_reporting(self):
        adm = self._admission(mobile="9876530114")
        pay_day1 = self._pay(adm, "5000.00", key="void-n1")
        pay_day2 = self._pay(adm, "8000.00", key="void-n2")
        Payment.objects.filter(pk=pay_day1.pk).update(
            payment_date=timezone.localdate() - timedelta(days=1)
        )
        reverse_payment(payment=pay_day1, user=self.director, reason="Cross-date reverse")
        gross = todays_gross_recorded_collections()
        adjustments = todays_reversal_adjustments()
        net = todays_net_recorded_activity()
        self.assertEqual(gross["total"], Decimal("8000.00"))
        self.assertEqual(adjustments["total"], Decimal("5000.00"))
        self.assertEqual(net["total"], Decimal("3000.00"))
        # Current valid collections are POSTED-only (day2 remains).
        self.assertEqual(net_paid(adm), Decimal("8000.00"))
        # Receipt VOID must not create a second financial adjustment.
        self.assertEqual(adjustments["total"], Decimal("5000.00"))

    def test_scenario_o_void_pdf(self):
        adm = self._admission(mobile="9876530115")
        pay = self._pay(adm, "3200.00", key="void-o1")
        receipt = payment_official_receipt(pay)
        reverse_payment(payment=pay, user=self.director, reason="PDF void evidence")
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, ReceiptStatus.VOID)
        pdf = render_receipt_pdf_bytes(receipt)
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertEqual(pdf_page_size_points(), A5)
        self.assertEqual(pdf_download_filename(receipt), f"{receipt.receipt_number}-VOID.pdf")
        ctx = build_receipt_presentation(receipt)
        self.assertTrue(ctx["is_void"])
        self.assertEqual(ctx["status_label"], "VOID")
        self.assertIn("PDF void evidence", ctx["void_reason"])
        self.assertEqual(ctx["current_payment_display"], "₹3,200.00")

        self.client.force_login(self.finance)
        resp = self.client.get(reverse("receipt_pdf", kwargs={"pk": receipt.pk}))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("VOID.pdf", resp["Content-Disposition"])
        self.assertEqual(resp["Cache-Control"], "private, no-store")

    def test_scenario_p_issuance_disabled_void_still_works(self):
        adm = self._admission(mobile="9876530116")
        pay = self._pay(adm, "1100.00", key="void-p1")
        receipt = payment_official_receipt(pay)
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)
        with override_settings(RECEIPT_ISSUANCE_ENABLED=False):
            reverse_payment(
                payment=pay,
                user=self.director,
                reason="Issuance disabled lifecycle",
            )
            before = ReceiptSequence.objects.get(key="MOT").next_number
            orphan = record_payment(
                admission=adm,
                amount="100.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key="void-p2",
            )
            self.assertIsNone(payment_official_receipt(orphan))
            self.assertEqual(ReceiptSequence.objects.get(key="MOT").next_number, before)
        pay.refresh_from_db()
        receipt.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.REVERSED)
        self.assertEqual(receipt.status, ReceiptStatus.VOID)

    def test_scenario_q_concurrent_style_duplicate(self):
        """Second attempt after first commit must fail; no double VOID/finance."""
        adm = self._admission(mobile="9876530117")
        pay = self._pay(adm, "1300.00", key="void-q1")
        reverse_payment(payment=pay, user=self.director, reason="First wins")
        with self.assertRaises(ValidationError):
            reverse_payment(payment=pay, user=self.director, reason="Second loses")
        self.assertEqual(
            Receipt.objects.filter(payment=pay, status=ReceiptStatus.VOID).count(),
            1,
        )
        self.assertEqual(net_paid(adm), Decimal("0.00"))

    def test_scenario_r_inconsistent_receipt_state(self):
        adm = self._admission(mobile="9876530118")
        pay = self._pay(adm, "1400.00", key="void-r1")
        receipt = payment_official_receipt(pay)
        # Simulate inconsistent POSTED + VOID without going through reverse_payment.
        Receipt.objects.filter(pk=receipt.pk).update(
            status=ReceiptStatus.VOID,
            voided_at=timezone.now(),
            voided_by=self.director,
            void_reason="Planted inconsistency",
        )
        with self.assertRaises(ValidationError) as ctx:
            reverse_payment(payment=pay, user=self.director, reason="Should block")
        self.assertIn("Inconsistent", str(ctx.exception))
        pay.refresh_from_db()
        self.assertEqual(pay.status, PaymentStatus.POSTED)
        self.assertEqual(net_paid(adm), Decimal("1400.00"))

    def test_scenario_s_all_payments_reversed(self):
        adm = self._admission(mobile="9876530119")
        pays = [
            self._pay(adm, "5000.00", key="void-s1"),
            self._pay(adm, "5000.00", key="void-s2"),
            self._pay(adm, "5000.00", key="void-s3"),
        ]
        for pay in pays:
            reverse_payment(
                payment=pay,
                user=self.director,
                reason=f"Reverse {pay.payment_number}",
            )
        self.assertEqual(net_paid(adm), Decimal("0.00"))
        self.assertEqual(outstanding_balance(adm), Decimal("15000.00"))
        self.assertEqual(Payment.objects.filter(admission=adm).count(), 3)
        self.assertEqual(
            Receipt.objects.filter(payment__admission=adm, status=ReceiptStatus.VOID).count(),
            3,
        )
        self.assertTrue(admission_has_financial_history(adm))
        with self.assertRaises(ValidationError):
            cancel_admission(adm, user=self.director)

    def test_void_service_not_public(self):
        adm = self._admission(mobile="9876530120")
        pay = self._pay(adm, "600.00", key="void-pub")
        receipt = payment_official_receipt(pay)
        with self.assertRaises(ValidationError) as ctx:
            void_official_receipt(
                receipt=receipt,
                payment=pay,
                user=self.director,
                reason="Direct call",
                authorized_reversal_context=False,
            )
        self.assertIn("authorized payment reversal", str(ctx.exception))
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)

    def test_ordinary_save_cannot_void(self):
        adm = self._admission(mobile="9876530121")
        pay = self._pay(adm, "500.00", key="void-imm")
        receipt = payment_official_receipt(pay)
        receipt.status = ReceiptStatus.VOID
        receipt.voided_by = self.director
        receipt.voided_at = timezone.now()
        receipt.void_reason = "Tamper"
        receipt.save()
        receipt.refresh_from_db()
        self.assertEqual(receipt.status, ReceiptStatus.ISSUED)
        self.assertIsNone(receipt.voided_by_id)

    def test_tampered_request_fields_ignored(self):
        adm = self._admission(mobile="9876530122")
        pay = self._pay(adm, "750.00", key="void-tamp")
        self.client.force_login(self.director)
        resp = self.client.post(
            reverse("reverse_payment", kwargs={"pk": pay.pk}),
            {
                "reversal_reason": "Legitimate reason",
                "confirm_erroneous_entry": "on",
                "amount": "1.00",
                "receipt_number": "MOT99999",
                "status": "VOID",
                "reversed_by": self.admin.pk,
            },
        )
        self.assertEqual(resp.status_code, 302)
        pay.refresh_from_db()
        receipt = payment_official_receipt(pay)
        self.assertEqual(pay.amount, Decimal("750.00"))
        self.assertEqual(pay.reversed_by_id, self.director.pk)
        self.assertEqual(receipt.receipt_number.startswith("MOT"), True)
        self.assertNotEqual(receipt.receipt_number, "MOT99999")
        self.assertEqual(receipt.voided_by_id, self.director.pk)

    def test_reverse_ui_shows_receipt_warning(self):
        adm = self._admission(mobile="9876530123")
        pay = self._pay(adm, "999.00", key="void-ui")
        receipt = payment_official_receipt(pay)
        self.client.force_login(self.director)
        resp = self.client.get(reverse("reverse_payment", kwargs={"pk": pay.pk}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, receipt.receipt_number)
        self.assertContains(resp, "automatically mark its official receipt")
        self.assertContains(resp, "automatically refund money")
        self.assertContains(resp, "Expected valid paid")

    def test_payment_history_shows_void_after_reverse(self):
        adm = self._admission(mobile="9876530124")
        pay = self._pay(adm, "880.00", key="void-hist")
        receipt = payment_official_receipt(pay)
        reverse_payment(payment=pay, user=self.director, reason="History label")
        self.client.force_login(self.director)
        resp = self.client.get(reverse("admission_detail", kwargs={"pk": adm.pk}))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, receipt.receipt_number)
        self.assertContains(resp, "VOID")
        self.assertContains(resp, "Reversed")
        self.assertNotContains(resp, f'href="/finance/payments/{pay.pk}/reverse/"')

    def test_receipt_html_after_reversal(self):
        adm = self._admission(mobile="9876530125")
        pay = self._pay(adm, "660.00", key="void-html")
        receipt = payment_official_receipt(pay)
        reverse_payment(payment=pay, user=self.director, reason="HTML void face")
        self.client.force_login(self.admin)
        detail = self.client.get(reverse("receipt_detail", kwargs={"pk": receipt.pk}))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "VOID")
        self.assertContains(detail, receipt.receipt_number)
        print_resp = self.client.get(reverse("receipt_print", kwargs={"pk": receipt.pk}))
        self.assertEqual(print_resp.status_code, 200)
        self.assertContains(print_resp, "VOID")

    def test_dashboard_no_double_count_void(self):
        adm = self._admission(mobile="9876530126")
        pay = self._pay(adm, "2100.00", key="void-dash")
        reverse_payment(payment=pay, user=self.director, reason="Dashboard void")
        context = build_dashboard_context(user=self.finance)
        self.assertEqual(context["finance_summary"]["total"], Decimal("0.00"))
        self.assertEqual(context["net_recorded"]["adjustments"]["total"], Decimal("2100.00"))
        self.assertEqual(context["net_recorded"]["total"], Decimal("0.00"))
