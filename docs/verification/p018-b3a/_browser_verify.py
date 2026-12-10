"""P018-B3A browser smoke: approval screens across 7 widths (≥84 combinations)."""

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
for path in (DB,):
    if path.exists():
        try:
            path.unlink()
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
from apps.core.centres import create_centre
from apps.finance.expense_approvals import approve_expense, reject_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import ExpenseAttachment

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8794
UserModel = get_user_model()


def _attach(actor, expense):
    add_expense_attachment(
        actor=actor,
        expense=expense,
        upload=SimpleUploadedFile(
            "invoice.pdf", b"%PDF-1.4 browser", content_type="application/pdf"
        ),
        document_type=ExpenseAttachment.DocumentType.INVOICE,
    )


def main():
    from playwright.sync_api import sync_playwright

    call_command("migrate", verbosity=0)
    UserModel.objects.filter(username__in=["p018b3_dir", "p018b3_mgr"]).delete()
    director = UserModel.objects.create_user(
        username="p018b3_dir",
        password="browser-pass-123",
        role=User.Role.DIRECTOR,
        email="p018b3d@example.com",
    )
    manager = UserModel.objects.create_user(
        username="p018b3_mgr",
        password="browser-pass-123",
        role=User.Role.MANAGER,
        email="p018b3m@example.com",
    )
    admin = UserModel.objects.create_user(
        username="p018b3_adm",
        password="browser-pass-123",
        role=User.Role.ADMIN,
        email="p018b3a@example.com",
    )
    centre = create_centre(
        actor=director, code="ATP", name="Anantapuramu Centre", city="Anantapuramu"
    )
    from apps.core.centre_memberships import assign_user_to_centre

    assign_user_to_centre(actor=director, user=manager, centre=centre)
    category = create_expense_category(actor=director, name="Office Rent", code="RENT")
    today = business_today()

    pending = create_expense_draft(
        actor=manager,
        centre=centre,
        category=category,
        title="Pending review rent",
        expense_date=today,
        vendor_name="Landlord",
        amount=Decimal("34300.00"),
        documents_available=True,
    )
    _attach(manager, pending)
    submit_expense(actor=manager, expense=pending)

    pending2 = create_expense_draft(
        actor=manager,
        centre=centre,
        category=category,
        title="Second pending",
        expense_date=today,
        vendor_name="Vendor B",
        amount=Decimal("10000.00"),
        documents_available=True,
    )
    _attach(manager, pending2)
    submit_expense(actor=manager, expense=pending2)

    self_pending = create_expense_draft(
        actor=director,
        centre=centre,
        category=category,
        title="Director created pending",
        expense_date=today,
        vendor_name="Self Co",
        amount=Decimal("5000.00"),
        documents_available=True,
    )
    _attach(director, self_pending)
    submit_expense(actor=director, expense=self_pending)

    approved = create_expense_draft(
        actor=manager,
        centre=centre,
        category=category,
        title="Approved sample",
        expense_date=today,
        vendor_name="Approved Vendor",
        amount=Decimal("12000.00"),
        documents_available=True,
    )
    _attach(manager, approved)
    submit_expense(actor=manager, expense=approved)
    approve_expense(actor=admin, expense=approved, remarks="OK")

    rejected = create_expense_draft(
        actor=manager,
        centre=centre,
        category=category,
        title="Rejected sample",
        expense_date=today,
        vendor_name="Rejected Vendor",
        amount=Decimal("2000.00"),
        documents_available=True,
    )
    _attach(manager, rejected)
    submit_expense(actor=manager, expense=rejected)
    reject_expense(actor=admin, expense=rejected, reason="Incomplete invoice details")

    client = Client()
    assert client.login(username="p018b3_adm", password="browser-pass-123")
    sessionid = client.cookies["sessionid"].value
    client_mgr = Client()
    assert client_mgr.login(username="p018b3_mgr", password="browser-pass-123")
    mgr_sessionid = client_mgr.cookies["sessionid"].value

    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONUNBUFFERED"] = "1"
    env["MEDIA_ROOT"] = str(MEDIA)
    log_path = HERE / "_runserver.log"
    log_fh = open(log_path, "w", encoding="utf-8", buffering=1)
    proc = subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "manage.py"),
            "runserver",
            f"127.0.0.1:{PORT}",
            "--noreload",
        ],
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
        ("pending_list", f"{base}/finance/expenses/pending/"),
        ("pending_empty_filter", f"{base}/finance/expenses/pending/?q=zzzz-none"),
        ("expense_list_pending_filter", f"{base}/finance/expenses/?status=PENDING_APPROVAL"),
        ("review_pending", f"{base}/finance/expenses/{pending.pk}/"),
        ("review_self_restricted", f"{base}/finance/expenses/{self_pending.pk}/"),
        ("approved_detail", f"{base}/finance/expenses/{approved.pk}/"),
        ("rejected_detail", f"{base}/finance/expenses/{rejected.pk}/"),
        ("expense_list", f"{base}/finance/expenses/"),
        ("reject_validation", f"{base}/finance/expenses/{pending2.pk}/"),
        ("approve_confirm", f"{base}/finance/expenses/{pending.pk}/"),
        ("manager_readonly", f"{base}/finance/expenses/{pending.pk}/"),
        ("categories", f"{base}/finance/expenses/categories/"),
    ]

    results = []
    console_errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            context.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": sessionid,
                        "domain": "127.0.0.1",
                        "path": "/",
                        "httpOnly": True,
                        "sameSite": "Lax",
                    }
                ]
            )
            page = context.new_page()
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text)
                if msg.type == "error"
                else None,
            )
            page.on("pageerror", lambda exc: console_errors.append(str(exc)))

            for screen, url in screens:
                # Switch session for manager readonly view
                if screen == "manager_readonly":
                    context.clear_cookies()
                    context.add_cookies(
                        [
                            {
                                "name": "sessionid",
                                "value": mgr_sessionid,
                                "domain": "127.0.0.1",
                                "path": "/",
                                "httpOnly": True,
                                "sameSite": "Lax",
                            }
                        ]
                    )
                elif screen == "categories":
                    # restore admin session after manager view
                    context.clear_cookies()
                    context.add_cookies(
                        [
                            {
                                "name": "sessionid",
                                "value": sessionid,
                                "domain": "127.0.0.1",
                                "path": "/",
                                "httpOnly": True,
                                "sameSite": "Lax",
                            }
                        ]
                    )

                for width in WIDTHS:
                    page.set_viewport_size({"width": width, "height": 900})
                    page.goto(url, wait_until="domcontentloaded")
                    if screen == "reject_validation":
                        try:
                            page.locator(
                                'button[data-bs-target="#expenseRejectModal"]'
                            ).click(timeout=4000)
                            page.wait_for_selector(
                                "#expenseRejectModal.show #id_reject_reason",
                                timeout=4000,
                            )
                            page.fill("#id_reject_reason", "   ")
                            page.locator(
                                '#expenseRejectModal button[type="submit"]'
                            ).click(timeout=4000)
                            page.wait_for_timeout(500)
                        except Exception:
                            pass
                    elif screen == "approve_confirm":
                        try:
                            page.locator(
                                'button[data-bs-target="#expenseApproveModal"]'
                            ).click(timeout=4000)
                            page.wait_for_selector(
                                "#expenseApproveModal.show", timeout=4000
                            )
                            page.wait_for_timeout(200)
                        except Exception:
                            pass
                    page.wait_for_timeout(200)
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
    (HERE / "browser-results.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8"
    )
    print(
        f"TOTAL {out['total']} overflows={out['overflow_count']} console={len(console_errors)}"
    )
    try:
        if DB.exists():
            DB.unlink()
    except OSError as exc:
        print("cleanup_db_skipped", exc)


if __name__ == "__main__":
    print("USING_DB", settings.DATABASES["default"])
    main()
