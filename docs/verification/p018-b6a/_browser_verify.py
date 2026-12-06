"""P018-B6A browser smoke: advanced register + expense reports × 7 widths (112 combinations)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
DB = HERE / "_browser.sqlite3"
SHOTS = HERE / "screenshots"
MEDIA = HERE / "_media"
SHOTS.mkdir(parents=True, exist_ok=True)
MEDIA.mkdir(parents=True, exist_ok=True)
if DB.exists():
    try:
        DB.unlink()
    except OSError:
        pass

_ENV_KEYS = ("DJANGO_SETTINGS_MODULE", "DATABASE_URL", "PYTHONPATH", "MEDIA_ROOT")
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["PYTHONPATH"] = str(ROOT)
os.environ["MEDIA_ROOT"] = str(MEDIA)

import django

django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connections
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, RecurringExpense
from apps.finance.recurring_expenses import create_recurring_expense

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8797
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _pdf(name: str = "bill.pdf") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, b"%PDF-1.4 b6a", content_type="application/pdf")


def _attach_invoice(actor, expense) -> None:
    add_expense_attachment(
        actor=actor,
        expense=expense,
        upload=_pdf("inv.pdf"),
        document_type=ExpenseAttachment.DocumentType.INVOICE,
    )


def _attach_payment_proof(actor, expense) -> None:
    add_expense_attachment(
        actor=actor,
        expense=expense,
        upload=_pdf("proof.pdf"),
        document_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF,
    )


def _create_approved(
    *,
    actor,
    approver,
    centre,
    category,
    title: str,
    amount: str,
    funding=Expense.FundingClassification.ORG_OBLIGATION,
    expense_date=None,
    incurred_by=None,
    vendor_name: str = "Vendor Co",
):
    today = business_today()
    exp = create_expense_draft(
        actor=actor,
        centre=centre,
        category=category,
        title=title,
        expense_date=expense_date or today,
        vendor_name=vendor_name,
        amount=Decimal(amount),
        documents_available=True,
        funding_classification=funding,
        is_capital=False,
        missing_document_reason="",
        incurred_by=incurred_by,
    )
    if funding == Expense.FundingClassification.ORG_ALREADY_PAID:
        _attach_payment_proof(actor, exp)
    _attach_invoice(actor, exp)
    submit_expense(actor=actor, expense=exp)
    approve_expense(actor=approver, expense=exp)
    exp.refresh_from_db()
    return exp


def _clear_runtime_env() -> None:
    for key in _ENV_KEYS:
        os.environ.pop(key, None)


def main():
    from playwright.sync_api import sync_playwright

    RUN_LOG.write_text("", encoding="utf-8")
    _log(f"USING_DB {settings.DATABASES['default']}")

    call_command("migrate", verbosity=0)
    for u in ("p018b6_dir", "p018b6_mgr", "p018b6_fin", "p018b6_adm"):
        UserModel.objects.filter(username=u).delete()

    director = UserModel.objects.create_user(
        username="p018b6_dir", password="browser-pass-123", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="p018b6_adm", password="browser-pass-123", role=User.Role.ADMIN
    )
    manager = UserModel.objects.create_user(
        username="p018b6_mgr", password="browser-pass-123", role=User.Role.MANAGER
    )
    finance = UserModel.objects.create_user(
        username="p018b6_fin", password="browser-pass-123", role=User.Role.FINANCE
    )

    centre_a = create_centre(actor=director, code="ATP", name="Anantapuramu Centre")
    centre_b = create_centre(actor=director, code="HYD", name="Hyderabad Centre")
    assign_user_to_centre(actor=director, user=manager, centre=centre_a)
    assign_user_to_centre(actor=director, user=finance, centre=centre_a)

    cat_rent = create_expense_category(actor=director, name="Office Rent", code="RENT")
    cat_util = create_expense_category(actor=director, name="Utilities", code="UTL")
    cat_claim = create_expense_category(actor=director, name="Staff claims", code="CLM")

    today = business_today()
    month_start = date(today.year, today.month, 1)

    rent = _create_approved(
        actor=manager,
        approver=director,
        centre=centre_a,
        category=cat_rent,
        title="Office rent",
        amount="34300.00",
        vendor_name="Landlord Co",
    )
    elec = _create_approved(
        actor=manager,
        approver=director,
        centre=centre_a,
        category=cat_util,
        title="Electricity",
        amount="6500.00",
        vendor_name="Utility Board",
    )
    reimb = _create_approved(
        actor=manager,
        approver=director,
        centre=centre_a,
        category=cat_claim,
        title="Travel claim",
        amount="2500.00",
        funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
        incurred_by=manager,
        vendor_name="N/A",
    )
    retro = _create_approved(
        actor=finance,
        approver=director,
        centre=centre_a,
        category=cat_util,
        title="Prepaid license fee",
        amount="12000.00",
        funding=Expense.FundingClassification.ORG_ALREADY_PAID,
        vendor_name="Software Vendor",
    )
    _ = _create_approved(
        actor=director,
        approver=admin,
        centre=centre_b,
        category=cat_rent,
        title="Hyderabad supplies",
        amount="4500.00",
        vendor_name="Vendor B",
    )

    record_expense_payment(
        actor=finance,
        expense=rent,
        amount=Decimal("20000.00"),
        mode=ExpensePayment.Mode.BANK_TRANSFER,
        transaction_reference="NEFT-R",
    )
    elec_pay = record_expense_payment(
        actor=finance,
        expense=elec,
        amount=Decimal("6500.00"),
        mode=ExpensePayment.Mode.UPI,
        transaction_reference="UPI-E",
    )
    record_expense_payment(
        actor=finance,
        expense=reimb,
        amount=Decimal("1000.00"),
        mode=ExpensePayment.Mode.CASH,
    )
    record_expense_payment(
        actor=finance,
        expense=retro,
        amount=Decimal("12000.00"),
        mode=ExpensePayment.Mode.BANK_TRANSFER,
        transaction_reference="RETRO-1",
        payment_date=today - timedelta(days=2),
        backdate_reason="Organization paid before expense recognition",
    )

    reverse_expense_payment(
        actor=director, payment=elec_pay, reason="Wrong electricity posting"
    )

    anchor = date(today.year, today.month, min(5, 28))
    if today.day < 5:
        anchor = month_start
    create_recurring_expense(
        actor=director,
        centre=centre_a,
        category=cat_rent,
        title="Monthly office rent template",
        description="Recurring planning row",
        vendor_name="Landlord Co",
        vendor_contact="",
        amount_type=RecurringExpense.AmountType.FIXED,
        expected_amount=Decimal("34300.00"),
        frequency=RecurringExpense.Frequency.MONTHLY,
        schedule_anchor_date=anchor,
        start_date=today - timedelta(days=120),
        end_date=None,
    )

    client = Client()
    assert client.login(username="p018b6_dir", password="browser-pass-123")
    dir_sid = client.cookies["sessionid"].value
    client_mgr = Client()
    assert client_mgr.login(username="p018b6_mgr", password="browser-pass-123")
    mgr_sid = client_mgr.cookies["sessionid"].value

    custom_from = (month_start - timedelta(days=90)).isoformat()
    custom_to = today.isoformat()
    register_filter_qs = urlencode(
        {
            "status": "APPROVED",
            "payment_status": "UNPAID",
            "centre": str(centre_a.pk),
            "category": str(cat_rent.pk),
            "origin": "NON_RECURRING",
        }
    )
    reports_base = reverse("expense_reports")
    list_base = reverse("expense_list")

    env = os.environ.copy()
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{DB.as_posix()}",
            "DJANGO_SETTINGS_MODULE": "config.settings.local",
            "PYTHONPATH": str(ROOT),
            "PYTHONUNBUFFERED": "1",
            "MEDIA_ROOT": str(MEDIA),
        }
    )
    log_path = HERE / "_runserver.log"
    log_fh = open(log_path, "w", encoding="utf-8", buffering=1)
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "manage.py"), "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env=env,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )
    ready = False
    for _ in range(80):
        time.sleep(0.25)
        text = log_path.read_text(encoding="utf-8", errors="replace")
        if "Starting development server" in text:
            ready = True
            break
        if proc.poll() is not None:
            break
    if not ready:
        raise RuntimeError(log_path.read_text(encoding="utf-8", errors="replace"))

    base = f"http://127.0.0.1:{PORT}"
    screens = [
        ("advanced_register", f"{base}{list_base}", dir_sid, None),
        (
            "empty_register",
            f"{base}{list_base}?q=__browser_empty_xx__",
            dir_sid,
            None,
        ),
        ("register_filters", f"{base}{list_base}?{register_filter_qs}", dir_sid, None),
        (
            "financial_overview",
            f"{base}{reports_base}?report=overview&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "custom_date_filter",
            f"{base}{reports_base}?report=overview&period=CUSTOM&date_from={custom_from}&date_to={custom_to}",
            dir_sid,
            "custom_period",
        ),
        (
            "category",
            f"{base}{reports_base}?report=category&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "centre",
            f"{base}{reports_base}?report=centre&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "monthly",
            f"{base}{reports_base}?report=monthly&period=FINANCIAL_YEAR",
            dir_sid,
            None,
        ),
        (
            "vendor",
            f"{base}{reports_base}?report=vendor&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "outstanding_payables",
            f"{base}{reports_base}?report=payables&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "payment_mode",
            f"{base}{reports_base}?report=payment_mode&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "reversal_register",
            f"{base}{reports_base}?report=reversals&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "reimbursement",
            f"{base}{reports_base}?report=reimbursement&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "retrospective",
            f"{base}{reports_base}?report=retrospective&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "recurring_report",
            f"{base}{reports_base}?report=recurring&period=THIS_MONTH",
            dir_sid,
            None,
        ),
        (
            "manager_readonly",
            f"{base}{reports_base}?report=overview&period=THIS_MONTH",
            mgr_sid,
            None,
        ),
    ]

    def apply_hook(page, hook: str | None) -> None:
        if hook == "custom_period":
            try:
                page.locator('select[name="period"]').select_option("CUSTOM", timeout=3000)
                page.wait_for_timeout(120)
            except Exception:
                pass

    results = []
    console_errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            page = context.new_page()
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
            )
            page.on("pageerror", lambda exc: console_errors.append(str(exc)))

            current_sid = None
            for screen, url, sid, hook in screens:
                if sid != current_sid:
                    context.clear_cookies()
                    context.add_cookies(
                        [
                            {
                                "name": "sessionid",
                                "value": sid,
                                "domain": "127.0.0.1",
                                "path": "/",
                                "httpOnly": True,
                                "sameSite": "Lax",
                            }
                        ]
                    )
                    current_sid = sid
                for width in WIDTHS:
                    page.set_viewport_size({"width": width, "height": 900})
                    page.goto(url, wait_until="domcontentloaded")
                    apply_hook(page, hook)
                    page.wait_for_timeout(180)
                    metrics = page.evaluate(
                        """() => ({
                            scrollWidth: document.documentElement.scrollWidth,
                            innerWidth: window.innerWidth,
                            title: document.title,
                        })"""
                    )
                    overflow = metrics["scrollWidth"] > metrics["innerWidth"] + 1
                    shot = SHOTS / f"{screen}_{width}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    results.append(
                        {
                            "screen": screen,
                            "width": width,
                            "scrollWidth": metrics["scrollWidth"],
                            "innerWidth": metrics["innerWidth"],
                            "overflow": overflow,
                            "title": metrics["title"],
                            "screenshot": str(shot.relative_to(HERE)),
                        }
                    )
                    status = "OVERFLOW" if overflow else "ok"
                    _log(f"{screen} {width} {status}")
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
        log_fh.close()
        connections.close_all()
        time.sleep(0.5)

    out = {
        "combinations": results,
        "console_errors": console_errors,
        "overflow_count": sum(1 for r in results if r["overflow"]),
        "total": len(results),
    }
    (HERE / "browser-results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    _log(
        f"TOTAL {out['total']} overflows={out['overflow_count']} console={len(console_errors)}"
    )

    try:
        if DB.exists():
            DB.unlink()
    except OSError as exc:
        _log(f"cleanup_db_skipped {exc}")

    if MEDIA.exists():
        try:
            shutil.rmtree(MEDIA)
            _log("cleanup_media_ok")
        except OSError as exc:
            _log(f"cleanup_media_skipped {exc}")

    _clear_runtime_env()


if __name__ == "__main__":
    main()