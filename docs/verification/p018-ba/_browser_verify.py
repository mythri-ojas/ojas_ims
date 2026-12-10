"""P018-BA consolidated browser: 28 screens × 7 widths = 196 combinations."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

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

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["PYTHONPATH"] = str(ROOT)
os.environ["MEDIA_ROOT"] = str(MEDIA)

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, RecurringExpense
from apps.finance.recurring_expenses import create_recurring_expense

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8799
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _pdf(name="bill.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 ba", content_type="application/pdf")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="ba_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="ba_br_adm", password="pass", role=User.Role.ADMIN
    )
    manager = UserModel.objects.create_user(
        username="ba_br_mgr", password="pass", role=User.Role.MANAGER
    )
    finance = UserModel.objects.create_user(
        username="ba_br_fin", password="pass", role=User.Role.FINANCE
    )
    counsellor = UserModel.objects.create_user(
        username="ba_br_cou", password="pass", role=User.Role.COUNSELLOR
    )
    centre = create_centre(actor=director, code="BABR", name="BA Browser Centre")
    assign_user_to_centre(actor=director, user=admin, centre=centre)
    assign_user_to_centre(actor=director, user=manager, centre=centre)
    assign_user_to_centre(actor=director, user=finance, centre=centre)
    cat = create_expense_category(actor=director, name="BA Office", code="BAO")
    claim = create_expense_category(actor=director, name="BA Claims", code="BCL")

    def make_approved(title, amount, funding=Expense.FundingClassification.ORG_OBLIGATION, category=cat):
        exp = create_expense_draft(
            actor=manager,
            centre=centre,
            category=category,
            title=title,
            expense_date=business_today(),
            vendor_name="Vendor" if funding != Expense.FundingClassification.EMPLOYEE_FUNDED else "N/A",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=funding,
            is_capital=False,
            missing_document_reason="",
            incurred_by=manager if funding == Expense.FundingClassification.EMPLOYEE_FUNDED else None,
        )
        add_expense_attachment(
            actor=manager,
            expense=exp,
            upload=_pdf(),
            document_type=(
                ExpenseAttachment.DocumentType.PAYMENT_PROOF
                if funding == Expense.FundingClassification.ORG_ALREADY_PAID
                else ExpenseAttachment.DocumentType.INVOICE
            ),
        )
        submit_expense(actor=manager, expense=exp)
        approve_expense(actor=director, expense=exp)
        exp.refresh_from_db()
        return exp

    rent = make_approved("Office rent", "34300.00")
    reimb = make_approved(
        "Travel claim",
        "2500.00",
        funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
        category=claim,
    )
    retro = make_approved(
        "Prepaid license",
        "4000.00",
        funding=Expense.FundingClassification.ORG_ALREADY_PAID,
    )
    record_expense_payment(
        actor=finance,
        expense=rent,
        amount=Decimal("20000.00"),
        mode=ExpensePayment.Mode.BANK_TRANSFER,
        transaction_reference="BA-BR-R",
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
        amount=Decimal("4000.00"),
        mode=ExpensePayment.Mode.BANK_TRANSFER,
        transaction_reference="BA-BR-D",
        is_retrospective=True,
    )
    pending = create_expense_draft(
        actor=manager,
        centre=centre,
        category=cat,
        title="Pending approval item",
        expense_date=business_today(),
        vendor_name="Pending Vendor",
        amount=Decimal("1500.00"),
        documents_available=True,
        funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
        is_capital=False,
        missing_document_reason="",
    )
    add_expense_attachment(
        actor=manager,
        expense=pending,
        upload=_pdf("p.pdf"),
        document_type=ExpenseAttachment.DocumentType.INVOICE,
    )
    submit_expense(actor=manager, expense=pending)
    today = business_today()
    create_recurring_expense(
        actor=director,
        centre=centre,
        category=cat,
        title="Recurring rent",
        description="BA browser",
        vendor_name="Landlord",
        vendor_contact="",
        amount_type=RecurringExpense.AmountType.FIXED,
        expected_amount=Decimal("34300.00"),
        frequency=RecurringExpense.Frequency.MONTHLY,
        schedule_anchor_date=today.replace(day=min(today.day, 28)),
        start_date=today - timedelta(days=40),
        end_date=None,
    )
    return {
        "director": director.username,
        "admin": admin.username,
        "finance": finance.username,
        "counsellor": counsellor.username,
        "rent_id": rent.pk,
        "pending_id": pending.pk,
        "centre_id": centre.pk,
    }


def main():
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    data = seed()
    _log(f"USING_DB {DB}")
    sessions = {}
    for key in ("director", "admin", "finance", "counsellor"):
        client = Client()
        assert client.login(username=data[key], password="pass")
        sessions[key] = client.cookies["sessionid"].value

    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
    env["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
    env["MEDIA_ROOT"] = str(MEDIA)
    env["PYTHONPATH"] = str(ROOT)
    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2.5)
    try:
        from playwright.sync_api import sync_playwright

        rent = data["rent_id"]
        pending = data["pending_id"]
        screens = [
            ("centre_register", "director", reverse("centre_list")),
            ("centre_form", "director", reverse("centre_create")),
            ("membership_mgmt", "director", reverse("centre_detail", kwargs={"pk": data["centre_id"]})),
            ("expense_categories", "director", reverse("expense_category_list")),
            ("expense_register", "director", reverse("expense_list")),
            ("expense_create", "director", reverse("expense_create")),
            ("expense_validation", "director", reverse("expense_create")),
            ("attachment_mgmt", "director", reverse("expense_detail", kwargs={"pk": rent})),
            ("expense_detail", "director", reverse("expense_detail", kwargs={"pk": rent})),
            ("pending_approval", "director", reverse("expense_pending_list")),
            ("approval_review", "director", reverse("expense_detail", kwargs={"pk": pending})),
            ("rejection_workflow", "director", reverse("expense_detail", kwargs={"pk": pending})),
            ("payment_form", "director", reverse("expense_payment_create", kwargs={"pk": rent})),
            ("partial_payment_history", "director", reverse("expense_detail", kwargs={"pk": rent})),
            ("reversal_confirm", "director", reverse("expense_detail", kwargs={"pk": rent})),
            ("retrospective", "director", f"{reverse('expense_list')}?funding_classification=ORG_ALREADY_PAID"),
            ("reimbursement", "director", f"{reverse('expense_list')}?funding_classification=EMPLOYEE_FUNDED"),
            ("recurring_register", "director", reverse("recurring_expense_list")),
            ("recurring_create", "director", reverse("recurring_expense_create")),
            ("recurring_detail", "director", reverse("recurring_expense_list")),
            ("overdue_generation", "director", f"{reverse('recurring_expense_list')}?due=OVERDUE"),
            ("financial_overview", "director", f"{reverse('expense_reports')}?report=overview&period=THIS_MONTH"),
            ("category_centre_reports", "director", f"{reverse('expense_reports')}?report=category&period=THIS_MONTH"),
            ("outstanding_payables", "director", f"{reverse('expense_reports')}?report=payables&period=THIS_MONTH"),
            ("reversal_register", "director", f"{reverse('expense_reports')}?report=reversals&period=THIS_MONTH"),
            ("director_dashboard", "director", "/"),
            ("accountant_dashboard", "finance", "/"),
            ("restricted_dashboard", "counsellor", "/"),
        ]
        assert len(screens) == 28
        results = []
        console_errors = []
        overflow_count = 0
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for screen, user_key, path in screens:
                for width in WIDTHS:
                    page = browser.new_page(viewport={"width": width, "height": 900})
                    page.on(
                        "console",
                        lambda msg: console_errors.append(msg.text)
                        if msg.type == "error"
                        else None,
                    )
                    page.context.add_cookies(
                        [
                            {
                                "name": "sessionid",
                                "value": sessions[user_key],
                                "domain": "127.0.0.1",
                                "path": "/",
                            }
                        ]
                    )
                    page.goto(f"http://127.0.0.1:{PORT}{path}", wait_until="networkidle")
                    metrics = page.evaluate(
                        """() => ({
                            scrollWidth: document.documentElement.scrollWidth,
                            innerWidth: window.innerWidth,
                            title: document.title
                        })"""
                    )
                    overflow = metrics["scrollWidth"] > metrics["innerWidth"] + 1
                    if overflow:
                        overflow_count += 1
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
                    _log(f"{screen} {width} {'OVERFLOW' if overflow else 'ok'}")
                    page.close()
            browser.close()
        payload = {
            "combinations": results,
            "console_errors": console_errors,
            "overflow_count": overflow_count,
            "total": len(results),
        }
        (HERE / "browser-results.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )
        _log(f"TOTAL {len(results)} overflows={overflow_count} console={len(console_errors)}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        if MEDIA.exists():
            shutil.rmtree(MEDIA, ignore_errors=True)
            _log("cleanup_media_ok")
        if DB.exists():
            try:
                DB.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    main()
