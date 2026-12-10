"""Complete outstanding P022-B2/B2A evidence gates on isolated test SQLite.

Uses config.settings.test in-memory database only. Does not access Neon.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import django

django.setup()

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test.utils import setup_test_environment
from django.test.runner import DiscoverRunner
from django.test.utils import override_settings
from django.utils import timezone

setup_test_environment()
runner = DiscoverRunner(verbosity=0, interactive=False)
old_config = runner.setup_databases()

import pypdfium2 as pdfium

from apps.accounts.models import User
from apps.core.dashboard_fee_dues import build_fee_dues_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followup_interactions import (
    calculate_promise_fulfillment,
    get_current_payment_promise,
    record_fee_followup_interaction,
)
from apps.finance.fee_followup_lifecycle import (
    approve_fee_followup_closure,
    request_fee_followup_closure,
)
from apps.finance.fee_followups import create_fee_followup
from apps.finance.fee_installments import aggregate_portfolio_due_summary, business_today
from apps.finance.fee_schedules import (
    create_draft_fee_schedule,
    execute_schedule_activation_transaction,
)
from apps.finance.models import Payment, Receipt, ReceiptSequence
from apps.finance.receipt_pdf import pdf_page_size_points, render_receipt_pdf_bytes
from apps.finance.services import (
    approve_fee_change_request,
    create_fee_change_request,
    ensure_mot_receipt_sequence,
    net_paid,
    outstanding_balance,
    payment_official_receipt,
    record_payment,
    reverse_payment,
)
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_reporting import PERIOD_CUSTOM, evaluate_metric
from common.choices import (
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPriority,
    FeeFollowUpStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)

M = Decimal
ZERO = Decimal("0.00")
AS_OF = date(2026, 12, 8)
IST = ZoneInfo("Asia/Kolkata")
EVIDENCE = HERE
PDF_DIR = HERE / "pdf-pages"
PDF_DIR.mkdir(parents=True, exist_ok=True)


def D(value) -> str:
    return str(Decimal(value).quantize(Decimal("0.01")))


def raster(pdf_bytes: bytes, stem: str) -> dict:
    pdf_path = PDF_DIR / f"{stem}.pdf"
    pdf_path.write_bytes(pdf_bytes)
    doc = pdfium.PdfDocument(str(pdf_path))
    pages = []
    texts = []
    for i, page in enumerate(doc):
        w, h = page.get_size()
        text = page.get_textpage().get_text_bounded()
        texts.append(text)
        img = page.render(scale=2).to_pil()
        png = PDF_DIR / f"{stem}_p{i + 1}.png"
        img.save(png)
        pages.append(
            {
                "page": i + 1,
                "width_pt": round(w, 2),
                "height_pt": round(h, 2),
                "png": str(png.relative_to(ROOT)).replace("\\", "/"),
                "png_size": list(img.size),
            }
        )
    return {
        "pdf": str(pdf_path.relative_to(ROOT)).replace("\\", "/"),
        "bytes": len(pdf_bytes),
        "signature": pdf_bytes[:8].decode("latin1"),
        "page_count": len(doc),
        "pages": pages,
        "text": "\n".join(texts),
    }


def pay(admission, amount, *, key, user, mode=PaymentMode.CASH, ref=""):
    return record_payment(
        admission=admission,
        amount=M(amount),
        mode=mode,
        user=user,
        external_reference=ref,
        idempotency_key=key,
    )


def main() -> int:
    ensure_mot_receipt_sequence()
    director = make_user(username="b2a_dir", role=User.Role.DIRECTOR, is_staff=True)
    admin = make_user(username="b2a_adm", role=User.Role.ADMIN, is_staff=True)
    manager = make_user(username="b2a_mgr", role=User.Role.MANAGER, is_staff=True)
    finance = make_user(username="b2a_fin", role=User.Role.FINANCE, is_staff=True)
    counsellor = make_user(username="b2a_cou", role=User.Role.COUNSELLOR)
    course = make_course(name="B2A Visual Course", course_code="BV")
    course.standard_fee = M("18000.00")
    course.save(update_fields=["standard_fee", "updated_at"])

    result: dict = {"engine": "sqlite", "settings": "config.settings.test"}

    # --- PDF visual samples ---
    with override_settings(
        RECEIPT_ISSUANCE_ENABLED=True,
        RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
        RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
        RECEIPT_VOID_INTEGRATION_READY=True,
    ):
        adm = make_admission(
            course=course,
            agreed_fee="15000.00",
            user=manager,
            student_name="B2A Snapshot Student",
            mobile="9877003001",
        )
        pay(adm, "5000.00", key="b2a-vis-prev", user=finance)
        current = pay(adm, "4000.00", key="b2a-vis-cur", user=finance)
        receipt = payment_official_receipt(current)
        issued_pdf = render_receipt_pdf_bytes(receipt)
        issued_info = raster(issued_pdf, "b2_issued_snapshot")
        issued_info["mot"] = receipt.receipt_number
        issued_info["status"] = receipt.status
        issued_info["snapshots"] = {
            "standard": D(receipt.standard_fee_snapshot),
            "agreed": D(receipt.agreed_fee_snapshot),
            "previous": D(receipt.previous_valid_paid_snapshot),
            "current": D(receipt.payment_amount_snapshot),
            "total": D(receipt.total_valid_paid_snapshot),
            "outstanding": D(receipt.outstanding_snapshot),
        }
        reverse_payment(payment=current, user=director, reason="B2A visual VOID")
        receipt.refresh_from_db()
        void_pdf = render_receipt_pdf_bytes(receipt)
        void_info = raster(void_pdf, "b2_void_snapshot")
        void_info["mot"] = receipt.receipt_number
        void_info["status"] = receipt.status
        void_info["snapshots_after_void"] = {
            "total": D(receipt.total_valid_paid_snapshot),
            "outstanding": D(receipt.outstanding_snapshot),
        }
        void_info["live_paid"] = D(net_paid(adm))
        void_info["live_outstanding"] = D(outstanding_balance(adm))

        long_course = make_course(
            name="Advanced " + ("CourseName" * 8),
            course_code="BL",
        )
        long_course.standard_fee = M("18000.00")
        long_course.save(update_fields=["standard_fee", "updated_at"])
        long_adm = make_admission(
            course=long_course,
            agreed_fee="15000.00",
            user=manager,
            student_name=("A" * 80) + " Student",
            mobile="9877003002",
        )
        long_pay = pay(
            long_adm,
            "1100.00",
            key="b2a-vis-long",
            user=finance,
            mode=PaymentMode.UPI,
            ref="UPI-" + ("X" * 40),
        )
        long_receipt = payment_official_receipt(long_pay)
        long_info = raster(render_receipt_pdf_bytes(long_receipt), "b2_long_content")

        large_course = make_course(name="B2A Large Amount Course", course_code="BG")
        large_course.standard_fee = M("250000.00")
        large_course.save(update_fields=["standard_fee", "updated_at"])
        large_adm = make_admission(
            course=large_course,
            agreed_fee="198765.43",
            user=manager,
            student_name="B2A Large Amount Student",
            mobile="9877003003",
        )
        large_pay = pay(large_adm, "123456.78", key="b2a-vis-large", user=finance)
        large_receipt = payment_official_receipt(large_pay)
        large_info = raster(render_receipt_pdf_bytes(large_receipt), "b2_large_amount")
        large_info["amount_snapshot"] = D(large_receipt.payment_amount_snapshot)

    a5 = pdf_page_size_points()
    result["pdf_visual"] = {
        "a5_points": [round(float(a5[0]), 2), round(float(a5[1]), 2)],
        "issued": {k: v for k, v in issued_info.items() if k != "text"} | {"text": issued_info["text"]},
        "void": {k: v for k, v in void_info.items() if k != "text"} | {"text": void_info["text"]},
        "long": {k: v for k, v in long_info.items() if k != "text"} | {"text": long_info["text"]},
        "large": {k: v for k, v in large_info.items() if k != "text"} | {"text": large_info["text"]},
    }

    # --- Rollback ---
    rollback = []
    roll_adm = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=manager,
        student_name="B2A Rollback Student",
        mobile="9877003004",
    )
    before_pay = Payment.objects.filter(admission=roll_adm).count()
    with mock.patch(
        "apps.finance.services.allocate_payment_number",
        side_effect=IntegrityError("forced"),
    ):
        try:
            pay(roll_adm, "100.00", key="b2a-roll-pay", user=finance)
            raised = None
        except Exception as exc:  # noqa: BLE001
            raised = type(exc).__name__
    after_pay = Payment.objects.filter(admission=roll_adm).count()
    rollback.append(
        {
            "case": "payment number allocation failure",
            "raised": raised,
            "payments_before": before_pay,
            "payments_after": after_pay,
            "paid_after": D(net_paid(roll_adm)),
            "pass": after_pay == before_pay and net_paid(roll_adm) == ZERO,
        }
    )

    posted = pay(roll_adm, "1000.00", key="b2a-roll-rev", user=finance)
    with mock.patch("apps.finance.models.Payment.save", side_effect=RuntimeError("boom")):
        try:
            reverse_payment(payment=posted, user=director, reason="Will fail")
            raised = None
        except Exception as exc:  # noqa: BLE001
            raised = type(exc).__name__
    posted.refresh_from_db()
    rollback.append(
        {
            "case": "reversal save failure",
            "raised": raised,
            "status_after": posted.status,
            "reversed_at": posted.reversed_at,
            "paid_after": D(net_paid(roll_adm)),
            "pass": posted.status == PaymentStatus.POSTED and posted.reversed_at is None,
        }
    )

    req = create_fee_change_request(
        admission=roll_adm,
        proposed_agreed_fee=M("14000.00"),
        reason="B2A rollback approval",
        user=counsellor,
    )
    with mock.patch(
        "apps.finance.services.apply_agreed_fee_from_approval",
        side_effect=RuntimeError("boom"),
    ):
        try:
            approve_fee_change_request(request_obj=req, reviewer=director)
            raised = None
        except Exception as exc:  # noqa: BLE001
            raised = type(exc).__name__
    req.refresh_from_db()
    roll_adm.refresh_from_db()
    rollback.append(
        {
            "case": "fee change approval failure",
            "raised": raised,
            "request_status": req.status,
            "agreed_fee": D(roll_adm.agreed_fee),
            "pass": roll_adm.agreed_fee == M("15000.00"),
        }
    )

    with override_settings(
        RECEIPT_ISSUANCE_ENABLED=True,
        RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
        RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
        RECEIPT_VOID_INTEGRATION_READY=True,
    ):
        seq_before = ReceiptSequence.objects.get(key="MOT").next_number
        rec_before = Receipt.objects.count()
        issue_adm = make_admission(
            course=course,
            agreed_fee="15000.00",
            user=manager,
            student_name="B2A Receipt Rollback",
            mobile="9877003005",
        )
        with mock.patch("apps.finance.models.Receipt.save", side_effect=RuntimeError("boom")):
            try:
                pay(issue_adm, "500.00", key="b2a-roll-rct", user=finance)
                raised = None
            except Exception as exc:  # noqa: BLE001
                raised = type(exc).__name__
        seq_after = ReceiptSequence.objects.get(key="MOT").next_number
        rollback.append(
            {
                "case": "receipt save failure",
                "raised": raised,
                "receipts_before": rec_before,
                "receipts_after": Receipt.objects.count(),
                "sequence_before": seq_before,
                "sequence_after": seq_after,
                "payments_for_key": Payment.objects.filter(idempotency_key="b2a-roll-rct").count(),
                "pass": Receipt.objects.count() == rec_before
                and seq_after == seq_before
                and Payment.objects.filter(idempotency_key="b2a-roll-rct").count() == 0,
            }
        )

        void_adm = make_admission(
            course=course,
            agreed_fee="15000.00",
            user=manager,
            student_name="B2A Void Rollback",
            mobile="9877003006",
        )
        void_pay = pay(void_adm, "900.00", key="b2a-roll-void", user=finance)
        void_receipt = payment_official_receipt(void_pay)
        with mock.patch(
            "apps.finance.services.void_official_receipt",
            side_effect=ValidationError("forced void failure"),
        ):
            try:
                reverse_payment(payment=void_pay, user=director, reason="Will fail void")
                raised = None
            except Exception as exc:  # noqa: BLE001
                raised = type(exc).__name__
        void_pay.refresh_from_db()
        void_receipt.refresh_from_db()
        rollback.append(
            {
                "case": "VOID failure during reversal",
                "raised": raised,
                "payment_status": void_pay.status,
                "receipt_status": void_receipt.status,
                "paid_after": D(net_paid(void_adm)),
                "pass": void_pay.status == PaymentStatus.POSTED
                and void_receipt.status == ReceiptStatus.ISSUED
                and net_paid(void_adm) == M("900.00"),
            }
        )

        alloc_adm = make_admission(
            course=course,
            agreed_fee="15000.00",
            user=manager,
            student_name="B2A Allocation Rollback",
            mobile="9877003007",
        )
        pay(alloc_adm, "3000.00", key="b2a-roll-base", user=finance)
        draft = create_draft_fee_schedule(
            admission=alloc_adm,
            user=counsellor,
            installments=[
                {"amount": M("4000.00"), "due_date": AS_OF + timedelta(days=7)},
                {"amount": M("4000.00"), "due_date": AS_OF + timedelta(days=14)},
                {"amount": M("4000.00"), "due_date": AS_OF + timedelta(days=21)},
            ],
            expected_outstanding=M("12000.00"),
        )
        execute_schedule_activation_transaction(
            schedule=draft, user=director, allow_synthetic_verification=True
        )
        seq_before = ReceiptSequence.objects.get(key="MOT").next_number
        pay_before = Payment.objects.filter(admission=alloc_adm).count()
        with mock.patch(
            "apps.finance.fee_allocation.PaymentAllocation.save",
            side_effect=RuntimeError("alloc boom"),
        ):
            try:
                pay(alloc_adm, "1000.00", key="b2a-roll-alloc", user=finance)
                raised = None
            except Exception as exc:  # noqa: BLE001
                raised = type(exc).__name__
        seq_after = ReceiptSequence.objects.get(key="MOT").next_number
        rollback.append(
            {
                "case": "allocation failure",
                "raised": raised,
                "payments_before": pay_before,
                "payments_after": Payment.objects.filter(admission=alloc_adm).count(),
                "sequence_before": seq_before,
                "sequence_after": seq_after,
                "paid_after": D(net_paid(alloc_adm)),
                "pass": Payment.objects.filter(admission=alloc_adm).count() == pay_before
                and seq_after == seq_before
                and net_paid(alloc_adm) == M("3000.00"),
            }
        )

    result["rollback"] = rollback
    result["rollback_all_pass"] = all(row["pass"] for row in rollback)

    # Idempotency already recorded; reconfirm one retry count.
    idem_adm = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=manager,
        student_name="B2A Idempotency",
        mobile="9877003008",
    )
    first = pay(idem_adm, "3000.00", key="b2a-idem", user=finance)
    second = pay(idem_adm, "3000.00", key="b2a-idem", user=finance)
    result["idempotency"] = {
        "same_pk": first.pk == second.pk,
        "posted_count": Payment.objects.filter(admission=idem_adm, status=PaymentStatus.POSTED).count(),
        "paid": D(net_paid(idem_adm)),
        "pass": first.pk == second.pk
        and Payment.objects.filter(admission=idem_adm).count() == 1
        and net_paid(idem_adm) == M("3000.00"),
    }

    # --- Cross-period reversal of ₹4,000 ---
    xp_adm = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=manager,
        student_name="B2A Cross Period",
        mobile="9877003009",
    )
    xp = pay(xp_adm, "4000.00", key="b2a-xperiod", user=finance)
    period_a = date(2026, 11, 15)
    period_b = date(2026, 12, 15)
    Payment.objects.filter(pk=xp.pk).update(payment_date=period_a)
    reverse_payment(payment=xp, user=director, reason="B2A cross-period reverse")
    Payment.objects.filter(pk=xp.pk).update(
        reversed_at=timezone.make_aware(datetime.combine(period_b, time(12, 0)), IST)
    )
    nov = dict(preset=PERIOD_CUSTOM, start=date(2026, 11, 1), end=date(2026, 11, 30))
    dec = dict(preset=PERIOD_CUSTOM, start=date(2026, 12, 1), end=date(2026, 12, 31))
    cross = {
        "payment_amount": "4000.00",
        "period_a": {
            "gross": D(evaluate_metric(director, "UF-STU-GROSS", **nov).amount),
            "valid": D(evaluate_metric(director, "UF-STU-VALID", **nov).amount),
            "rev": D(evaluate_metric(director, "UF-STU-REV", **nov).amount),
            "net": D(evaluate_metric(director, "UF-STU-NET", **nov).amount),
        },
        "period_b": {
            "gross": D(evaluate_metric(director, "UF-STU-GROSS", **dec).amount),
            "valid": D(evaluate_metric(director, "UF-STU-VALID", **dec).amount),
            "rev": D(evaluate_metric(director, "UF-STU-REV", **dec).amount),
            "net": D(evaluate_metric(director, "UF-STU-NET", **dec).amount),
        },
    }
    # Other November/December student payments in this isolated DB can affect period totals.
    # Isolate the event contribution by comparing against the same metrics is not enough
    # if other payments exist. Record both totals and the payment row facts.
    xp.refresh_from_db()
    cross["payment_status"] = xp.status
    cross["payment_date"] = str(xp.payment_date)
    cross["reversed_at"] = timezone.localtime(xp.reversed_at, IST).isoformat()
    cross["expected_event"] = {
        "period_a_gross": "4000.00",
        "period_a_valid_after_reversal": "0.00",
        "period_b_reversal_adjustment": "4000.00",
        "period_b_net": "-4000.00",
    }
    result["cross_period"] = cross

    # --- Manual closure ---
    man_adm = make_admission(
        course=course,
        agreed_fee="12000.00",
        user=manager,
        student_name="B2A Manual Close",
        mobile="9877003010",
    )
    pay(man_adm, "2000.00", key="b2a-man-pay", user=finance)
    fu = create_fee_followup(
        admission=man_adm,
        actor=manager,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=business_today() + timedelta(days=2),
    )
    outstanding_before = outstanding_balance(man_adm)
    closure_req = request_fee_followup_closure(
        follow_up=fu, actor=counsellor, reason="Student hardship pause"
    )
    closed = approve_fee_followup_closure(closure_request=closure_req, actor=manager)
    result["manual_closure"] = {
        "status": closed.status,
        "outstanding_before": D(outstanding_before),
        "outstanding_after": D(outstanding_balance(man_adm)),
        "outstanding_at_closure": D(closed.outstanding_at_closure),
        "paid_unchanged": D(net_paid(man_adm)),
        "pass": closed.status == FeeFollowUpStatus.CLOSED
        and outstanding_balance(man_adm) == outstanding_before
        and outstanding_before == M("10000.00")
        and net_paid(man_adm) == M("2000.00"),
    }

    # --- Promise fulfillment ---
    pr_adm = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=manager,
        student_name="B2A Promise",
        mobile="9877003011",
    )
    pay(pr_adm, "3000.00", key="b2a-pr-base", user=finance)
    pr_fu = create_fee_followup(
        admission=pr_adm,
        actor=manager,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=business_today() + timedelta(days=2),
    )
    record_fee_followup_interaction(
        follow_up=pr_fu,
        actor=counsellor,
        contact_method=FeeFollowUpContactMethod.PHONE,
        outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY,
        remarks="B2A promise fulfillment",
        next_follow_up_date=business_today() + timedelta(days=5),
        promised_payment_date=business_today() + timedelta(days=5),
        promised_payment_amount=M("4000.00"),
    )
    promise = get_current_payment_promise(pr_fu)
    baseline = calculate_promise_fulfillment(promise)
    pay(pr_adm, "1500.00", key="b2a-pr-partial", user=finance)
    partial = calculate_promise_fulfillment(promise)
    pay(pr_adm, "2500.00", key="b2a-pr-rest", user=finance)
    fulfilled = calculate_promise_fulfillment(promise)
    last = Payment.objects.get(idempotency_key="b2a-pr-rest")
    reverse_payment(payment=last, user=director, reason="B2A promise reverse")
    after_reverse = calculate_promise_fulfillment(promise)
    result["promise_fulfillment"] = {
        "baseline_eligible": D(baseline["eligible_valid_paid"]),
        "baseline_remaining": D(baseline["remaining_promised_amount"]),
        "partial_eligible": D(partial["eligible_valid_paid"]),
        "partial_remaining": D(partial["remaining_promised_amount"]),
        "partial_status": partial["status_label"],
        "fulfilled_eligible": D(fulfilled["eligible_valid_paid"]),
        "fulfilled": fulfilled["is_fulfilled"],
        "fulfilled_status": fulfilled["status_label"],
        "after_reverse_eligible": D(after_reverse["eligible_valid_paid"]),
        "after_reverse_remaining": D(after_reverse["remaining_promised_amount"]),
        "after_reverse_fulfilled": after_reverse["is_fulfilled"],
        "pass": baseline["eligible_valid_paid"] == ZERO
        and partial["eligible_valid_paid"] == M("1500.00")
        and partial["remaining_promised_amount"] == M("2500.00")
        and fulfilled["is_fulfilled"] is True
        and after_reverse["eligible_valid_paid"] == M("1500.00")
        and after_reverse["is_fulfilled"] is False,
    }

    # --- Outstanding distribution ---
    dist_ids = []

    def scheduled(name, mobile, outstanding_target, installments, agreed="15000.00", prepaid=None):
        prepaid = prepaid if prepaid is not None else D(M(agreed) - M(outstanding_target))
        adm_i = make_admission(
            course=course,
            agreed_fee=agreed,
            user=manager,
            student_name=name,
            mobile=mobile,
        )
        if M(prepaid) > ZERO:
            pay(adm_i, prepaid, key=f"b2a-dist-{mobile}", user=finance)
        draft_i = create_draft_fee_schedule(
            admission=adm_i,
            user=counsellor,
            installments=installments,
            expected_outstanding=outstanding_balance(adm_i),
        )
        execute_schedule_activation_transaction(
            schedule=draft_i, user=director, allow_synthetic_verification=True
        )
        dist_ids.append(adm_i.pk)
        return adm_i

    today = business_today()
    scheduled(
        "B2A Overdue",
        "9877003012",
        "7000.00",
        [
            {
                "amount": M("7000.00"),
                "due_date": today - timedelta(days=3),
                "past_due_date_reason": "Prior commitment",
            }
        ],
    )
    scheduled(
        "B2A Due Today",
        "9877003013",
        "3000.00",
        [{"amount": M("3000.00"), "due_date": today}],
    )
    scheduled(
        "B2A Upcoming",
        "9877003014",
        "10000.00",
        [{"amount": M("10000.00"), "due_date": today + timedelta(days=10)}],
    )
    uns = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=manager,
        student_name="B2A Unscheduled",
        mobile="9877003015",
    )
    pay(uns, "10000.00", key="b2a-dist-uns", user=finance)
    dist_ids.append(uns.pk)

    rev_adm = make_admission(
        course=course,
        agreed_fee="5000.00",
        user=manager,
        student_name="B2A Review",
        mobile="9877003016",
    )
    pay(rev_adm, "3000.00", key="b2a-dist-rev-base", user=finance)
    rev_draft = create_draft_fee_schedule(
        admission=rev_adm,
        user=counsellor,
        installments=[{"amount": M("2000.00"), "due_date": today + timedelta(days=4)}],
        expected_outstanding=M("2000.00"),
    )
    execute_schedule_activation_transaction(
        schedule=rev_draft, user=director, allow_synthetic_verification=True
    )
    settle = pay(rev_adm, "2000.00", key="b2a-dist-rev-settle", user=finance)
    reverse_payment(payment=settle, user=director, reason="B2A review outstanding")
    dist_ids.append(rev_adm.pk)

    from apps.admissions.models import Admission
    from apps.finance.fee_dues import pending_fee_base_queryset

    population = list(pending_fee_base_queryset())
    summary = aggregate_portfolio_due_summary(population, business_date=today)
    dash = build_fee_dues_dashboard_context(director)
    cards = {c["key"]: c for c in dash.get("fee_dues_financial_cards") or []}
    dist = dash.get("fee_dues_distribution") or {}
    category_sum = (
        summary.confirmed_overdue
        + summary.due_today
        + summary.upcoming_scheduled
        + summary.unscheduled_outstanding
        + summary.review_required_outstanding
    )
    result["distribution"] = {
        "confirmed_overdue": D(summary.confirmed_overdue),
        "due_today": D(summary.due_today),
        "upcoming": D(summary.upcoming_scheduled),
        "unscheduled": D(summary.unscheduled_outstanding),
        "review_required": D(summary.review_required_outstanding),
        "category_sum": D(category_sum),
        "total_outstanding": D(summary.total_outstanding)
        if hasattr(summary, "total_outstanding")
        else None,
        "dashboard_cards": {k: D(v["amount"]) for k, v in cards.items() if "amount" in v},
        "dashboard_distribution_keys": sorted(dist.keys()),
        "pending_count": len(population),
        "target": {
            "confirmed_overdue": "7000.00",
            "due_today": "3000.00",
            "upcoming": "10000.00",
            "unscheduled": "5000.00",
            "review_required": "2000.00",
            "total": "27000.00",
        },
    }
    # Variance of constructed categories versus target, plus category-sum versus outstanding.
    result["distribution"]["variance_vs_target"] = D(
        abs(summary.confirmed_overdue - M("7000.00"))
        + abs(summary.due_today - M("3000.00"))
        + abs(summary.upcoming_scheduled - M("10000.00"))
        + abs(summary.unscheduled_outstanding - M("5000.00"))
        + abs(summary.review_required_outstanding - M("2000.00"))
    )

    # Daily collections by mode for payments created today in this isolated DB.
    today_payments = Payment.objects.filter(payment_date=timezone.localdate())
    modes = {}
    for mode, _label in PaymentMode.choices:
        posted = sum(
            (p.amount for p in today_payments if p.mode == mode and p.status == PaymentStatus.POSTED),
            ZERO,
        )
        modes[str(mode)] = D(posted)
    result["daily_collections"] = {
        "payment_date": str(timezone.localdate()),
        "posted_by_mode": modes,
        "posted_total": D(
            sum((p.amount for p in today_payments if p.status == PaymentStatus.POSTED), ZERO)
        ),
        "reversed_count": today_payments.filter(status=PaymentStatus.REVERSED).count(),
    }

    out = EVIDENCE / "b2a-gap-results.json"
    out.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: result[k] for k in result if k != "pdf_visual"}, indent=2, default=str))
    print("pdf pages written", PDF_DIR)
    print("rollback_all_pass", result["rollback_all_pass"])
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        runner.teardown_databases(old_config)
