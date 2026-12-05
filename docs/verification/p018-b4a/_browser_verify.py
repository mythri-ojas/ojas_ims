"""P018-B4A browser smoke: payment screens × 7 widths (≥112 combinations)."""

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

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import ExpenseAttachment, ExpensePayment

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8795
UserModel = get_user_model()


def _pdf(actor, expense):
    add_expense_attachment(
        actor=actor,
        expense=expense,
        upload=SimpleUploadedFile("inv.pdf", b"%PDF-1.4 b4", content_type="application/pdf"),
        document_type=ExpenseAttachment.DocumentType.INVOICE,
    )


def main():
    from playwright.sync_api import sync_playwright

    call_command("migrate", verbosity=0)
    for u in ("p018b4_dir", "p018b4_mgr", "p018b4_fin", "p018b4_adm"):
        UserModel.objects.filter(username=u).delete()
    director = UserModel.objects.create_user(
        username="p018b4_dir", password="browser-pass-123", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="p018b4_adm", password="browser-pass-123", role=User.Role.ADMIN
    )
    manager = UserModel.objects.create_user(
        username="p018b4_mgr", password="browser-pass-123", role=User.Role.MANAGER
    )
    finance = UserModel.objects.create_user(
        username="p018b4_fin", password="browser-pass-123", role=User.Role.FINANCE
    )
    centre = create_centre(actor=director, code="ATP", name="Anantapuramu Centre")
    assign_user_to_centre(actor=director, user=manager, centre=centre)
    assign_user_to_centre(actor=director, user=finance, centre=centre)
    category = create_expense_category(actor=director, name="Office Rent", code="RENT")
    today = business_today()

    def make_approved(title, amount, actor=manager):
        e = create_expense_draft(
            actor=actor,
            centre=centre,
            category=category,
            title=title,
            expense_date=today,
            vendor_name="Vendor",
            amount=Decimal(amount),
            documents_available=True,
        )
        _pdf(actor, e)
        submit_expense(actor=actor, expense=e)
        approve_expense(actor=admin, expense=e, remarks="ok")
        e.refresh_from_db()
        return e

    unpaid = make_approved("Unpaid approved", "34300.00")
    partial = make_approved("Partial paid", "34300.00")
    p1 = record_expense_payment(
        actor=finance,
        expense=partial,
        amount=Decimal("20000.00"),
        payment_date=today,
        mode=ExpensePayment.Mode.CASH,
    )
    full = make_approved("Fully paid", "10000.00")
    p_full = record_expense_payment(
        actor=finance,
        expense=full,
        amount=Decimal("10000.00"),
        payment_date=today,
        mode=ExpensePayment.Mode.UPI,
        transaction_reference="UPI123456",
    )
    reversed_host = make_approved("Reversal host", "15000.00")
    p_rev = record_expense_payment(
        actor=finance,
        expense=reversed_host,
        amount=Decimal("5000.00"),
        payment_date=today,
        mode=ExpensePayment.Mode.CASH,
    )
    reverse_expense_payment(
        actor=director, payment=p_rev, reason="Incorrect duplicate entry"
    )

    client = Client()
    assert client.login(username="p018b4_fin", password="browser-pass-123")
    fin_sid = client.cookies["sessionid"].value
    client_dir = Client()
    assert client_dir.login(username="p018b4_dir", password="browser-pass-123")
    dir_sid = client_dir.cookies["sessionid"].value
    client_mgr = Client()
    assert client_mgr.login(username="p018b4_mgr", password="browser-pass-123")
    mgr_sid = client_mgr.cookies["sessionid"].value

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
        ("register", f"{base}/finance/expenses/", fin_sid),
        ("unpaid_detail", f"{base}/finance/expenses/{unpaid.pk}/", fin_sid),
        ("partial_detail", f"{base}/finance/expenses/{partial.pk}/", fin_sid),
        ("full_detail", f"{base}/finance/expenses/{full.pk}/", fin_sid),
        ("record_form", f"{base}/finance/expenses/{unpaid.pk}/payments/record/", fin_sid),
        ("record_form_partial", f"{base}/finance/expenses/{partial.pk}/payments/record/", fin_sid),
        ("reversed_detail", f"{base}/finance/expenses/{reversed_host.pk}/", dir_sid),
        ("manager_readonly", f"{base}/finance/expenses/{unpaid.pk}/", mgr_sid),
        ("filter_unpaid", f"{base}/finance/expenses/?payment_status=UNPAID", fin_sid),
        ("filter_partial", f"{base}/finance/expenses/?payment_status=PARTIALLY_PAID", fin_sid),
        ("filter_full", f"{base}/finance/expenses/?payment_status=FULLY_PAID", fin_sid),
        ("pending_list", f"{base}/finance/expenses/pending/", dir_sid),
        ("categories", f"{base}/finance/expenses/categories/", fin_sid),
        ("validation_form", f"{base}/finance/expenses/{unpaid.pk}/payments/record/", fin_sid),
        ("full_no_pay", f"{base}/finance/expenses/{full.pk}/payments/record/", fin_sid),
        ("director_reverse_view", f"{base}/finance/expenses/{reversed_host.pk}/", dir_sid),
    ]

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
            for screen, url, sid in screens:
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
                    if screen == "validation_form":
                        try:
                            amt = page.locator('input[name="amount"]')
                            if amt.count():
                                amt.first.fill("0")
                                page.locator('main button[type="submit"]').first.click(
                                    timeout=4000
                                )
                                page.wait_for_timeout(400)
                        except Exception:
                            pass
                    page.wait_for_timeout(180)
                    metrics = page.evaluate(
                        """() => ({
                            scrollWidth: document.documentElement.scrollWidth,
                            clientWidth: document.documentElement.clientWidth,
                            title: document.title,
                        })"""
                    )
                    overflow = metrics["scrollWidth"] > metrics["clientWidth"] + 1
                    shot = SHOTS / f"{screen}_{width}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    results.append(
                        {
                            "screen": screen,
                            "width": width,
                            "scrollWidth": metrics["scrollWidth"],
                            "clientWidth": metrics["clientWidth"],
                            "overflow": overflow,
                            "title": metrics["title"],
                            "screenshot": str(shot.relative_to(HERE)),
                        }
                    )
                    print(screen, width, "OVERFLOW" if overflow else "ok")
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
        log_fh.close()
        time.sleep(0.5)

    out = {
        "combinations": results,
        "console_errors": console_errors,
        "overflow_count": sum(1 for r in results if r["overflow"]),
        "total": len(results),
    }
    (HERE / "browser-results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"TOTAL {out['total']} overflows={out['overflow_count']} console={len(console_errors)}")
    try:
        if DB.exists():
            DB.unlink()
    except OSError as exc:
        print("cleanup_db_skipped", exc)


if __name__ == "__main__":
    print("USING_DB", settings.DATABASES["default"])
    main()
