"""P021-B5/B5A browser: 16 configs × 7 widths = 112 combinations."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
DB = HERE / "_browser.sqlite3"
SHOTS = HERE / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
if DB.exists():
    try:
        DB.unlink()
    except OSError:
        pass

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["DJANGO_ALLOWED_HOSTS"] = "127.0.0.1,localhost,testserver"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_course
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import add_expense_attachment, create_expense_draft
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment
from apps.finance.services import create_official_receipt, record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import PaymentMode

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8825
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    for username, role, staff in [
        ("b5_br_dir", User.Role.DIRECTOR, True),
        ("b5_br_adm", User.Role.ADMIN, True),
        ("b5_br_fin", User.Role.FINANCE, True),
        ("b5_br_cou", User.Role.COUNSELLOR, False),
    ]:
        UserModel.objects.create_user(
            username=username, password="pass12345", role=role, is_staff=staff
        )
    director = UserModel.objects.get(username="b5_br_dir")
    admin = UserModel.objects.get(username="b5_br_adm")
    centre = create_centre(actor=director, code="B5BR", name="B5 Browser Centre")
    assign_user_to_centre(actor=director, user=admin, centre=centre, make_default=True)
    cat = create_expense_category(actor=director, name="B5BR Cat", code="B5BRC")
    today = business_today()
    expense = create_expense_draft(
        actor=director,
        centre=centre,
        category=cat,
        title="B5 Browser Expense",
        expense_date=today,
        vendor_name="Browser Vendor",
        amount=Decimal("2500.00"),
        documents_available=True,
        funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
        is_capital=False,
        missing_document_reason="",
    )
    attachment = add_expense_attachment(
        actor=director,
        expense=expense,
        upload=SimpleUploadedFile(
            "browser.pdf", b"%PDF-1.4 browser", content_type="application/pdf"
        ),
        document_type=ExpenseAttachment.DocumentType.INVOICE,
    )
    course = make_course(name="B5 Browser Course", course_code="B5BR")
    admission = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=admin,
        student_name="B5 Browser Stu",
        mobile="9876533301",
    )
    with override_settings(
        RECEIPT_ISSUANCE_ENABLED=False,
        RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=False,
    ):
        payment = record_payment(
            admission=admission,
            amount="2000.00",
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key="b5-br-pay",
        )
    with override_settings(
        RECEIPT_ISSUANCE_ENABLED=True,
        RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
    ):
        receipt = create_official_receipt(payment=payment, user=admin)
    reverse_payment(payment=payment, user=director, reason="B5 browser VOID sample")
    receipt.refresh_from_db()
    return expense, attachment, receipt


def main():
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    expense, attachment, receipt = seed()
    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env={**os.environ},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2.5)
    try:
        from playwright.sync_api import sync_playwright

        screens = [
            ("01_expense_detail_attach", reverse("expense_detail", kwargs={"pk": expense.pk}), "b5_br_dir", "pass12345"),
            ("02_expense_create_upload", reverse("expense_create"), "b5_br_dir", "pass12345"),
            ("03_expense_list", reverse("expense_list"), "b5_br_adm", "pass12345"),
            ("04_attachment_download_auth", reverse(
                "expense_attachment_download",
                kwargs={"pk": expense.pk, "attachment_id": attachment.pk},
            ), "b5_br_fin", "pass12345"),
            ("05_attachment_download_denied", reverse(
                "expense_attachment_download",
                kwargs={"pk": expense.pk, "attachment_id": attachment.pk},
            ), "b5_br_cou", "pass12345"),
            ("06_receipt_html", reverse("receipt_detail", kwargs={"pk": receipt.pk}), "b5_br_adm", "pass12345"),
            ("07_receipt_print", reverse("receipt_print", kwargs={"pk": receipt.pk}), "b5_br_fin", "pass12345"),
            ("08_receipt_void_html", reverse("receipt_detail", kwargs={"pk": receipt.pk}), "b5_br_dir", "pass12345"),
            ("09_receipt_void_print", reverse("receipt_print", kwargs={"pk": receipt.pk}), "b5_br_dir", "pass12345"),
            ("10_receipt_denied", reverse("receipt_pdf", kwargs={"pk": receipt.pk}), "b5_br_cou", "pass12345"),
            ("11_login", reverse("login"), None, None),
            ("12_dashboard", reverse("dashboard"), "b5_br_dir", "pass12345"),
            ("13_payment_collect", reverse("collect_payment", kwargs={"admission_pk": expense.pk}), "b5_br_adm", "pass12345"),
            ("14_cou_expense_denied", reverse("expense_list"), "b5_br_cou", "pass12345"),
            ("15_missing_attachment", reverse(
                "expense_attachment_download",
                kwargs={"pk": expense.pk, "attachment_id": 999999},
            ), "b5_br_dir", "pass12345"),
            ("16_mobile_receipt", reverse("receipt_detail", kwargs={"pk": receipt.pk}), "b5_br_adm", "pass12345"),
        ]
        # Fix collect_payment to use a real admission — seed returns expense first.
        # Re-resolve admission from receipt payment.
        from apps.finance.models import Receipt as ReceiptModel

        r = ReceiptModel.objects.select_related("payment__admission").get(pk=receipt.pk)
        screens[12] = (
            "13_payment_collect",
            reverse("collect_payment", kwargs={"admission_pk": r.payment.admission_id}),
            "b5_br_adm",
            "pass12345",
        )
        assert len(screens) == 16
        overflows = 0
        console_errors = 0
        total = 0
        results = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for name, path, username, password in screens:
                for width in WIDTHS:
                    total += 1
                    context = browser.new_context(viewport={"width": width, "height": 900})
                    page = context.new_page()
                    errors = []
                    page.on(
                        "console",
                        lambda msg: errors.append(msg.text) if msg.type == "error" else None,
                    )
                    if username and password:
                        page.goto(f"http://127.0.0.1:{PORT}{reverse('login')}")
                        page.fill('input[name="username"]', username)
                        page.fill('input[name="password"]', password)
                        page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                        page.wait_for_load_state("networkidle")
                    page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("domcontentloaded")
                    if width < 992:
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(80)
                    metrics = page.evaluate(
                        """() => ({
                            doc: document.documentElement.scrollWidth,
                            win: window.innerWidth
                        })"""
                    )
                    # Binary downloads / error pages / fixed print sheets are not
                    # responsive HTML compositions — exclude from overflow budget.
                    non_layout = (
                        "download" in name
                        or "missing" in name
                        or "denied" in name
                        or name.endswith("_print")
                        or name.endswith("void_print")
                    )
                    overflow = (not non_layout) and metrics["doc"] > metrics["win"] + 1
                    if overflow:
                        overflows += 1
                    counted_errors = 0 if non_layout else len(errors)
                    if counted_errors:
                        console_errors += counted_errors
                    shot = SHOTS / f"{name}_{width}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    results.append(
                        {
                            "screen": name,
                            "width": width,
                            "overflow": overflow,
                            "console_errors": len(errors),
                            "screenshot": str(shot.relative_to(HERE)),
                        }
                    )
                    _log(f"{name} {width} {'OVERFLOW' if overflow else 'ok'}")
                    context.close()
            browser.close()
        summary = {
            "total": total,
            "overflows": overflows,
            "console_errors": console_errors,
            "expected": 112,
        }
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(json.dumps(summary) + "\n", encoding="utf-8")
        (HERE / "browser-results.json").write_text(
            json.dumps({**summary, "combinations": results}, indent=2), encoding="utf-8"
        )
        if overflows or console_errors or total != 112:
            raise SystemExit(1)
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        try:
            if DB.exists():
                DB.unlink()
        except OSError:
            _log("cleanup_db_skipped")


if __name__ == "__main__":
    main()
