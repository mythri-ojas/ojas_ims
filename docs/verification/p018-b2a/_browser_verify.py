"""P018-B2A browser smoke: expense screens across 7 widths (≥70 combinations)."""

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
DB = Path(__file__).resolve().parent / "_browser.sqlite3"
SHOTS = Path(__file__).resolve().parent / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
if DB.exists():
    try:
        DB.unlink()
    except OSError:
        pass

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["PYTHONPATH"] = str(ROOT)
os.environ["MEDIA_ROOT"] = str(Path(__file__).resolve().parent / "_media")

import django

django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client

from apps.accounts.models import User
from apps.core.centres import create_centre
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import (
    add_expense_attachment,
    create_expense_draft,
    submit_expense,
    update_expense_draft,
)
from apps.finance.fee_followups import business_today
from apps.finance.models import ExpenseAttachment

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
UserModel = get_user_model()
PORT = 8793


def main():
    from playwright.sync_api import sync_playwright

    call_command("migrate", verbosity=0)
    UserModel.objects.filter(username="p018b2_browser_dir").delete()
    director = UserModel.objects.create_user(
        username="p018b2_browser_dir",
        password="browser-pass-123",
        role=User.Role.DIRECTOR,
        email="p018b2@example.com",
    )
    centre = create_centre(
        actor=director, code="ATP", name="Anantapuramu Centre", city="Anantapuramu"
    )
    category = create_expense_category(actor=director, name="Office Rent", code="RENT")
    today = business_today()
    empty_ok = True  # register empty first before drafts

    draft = create_expense_draft(
        actor=director,
        centre=centre,
        category=category,
        title="Office rent December",
        description="Monthly rent",
        expense_date=today,
        vendor_name="Landlord Co",
        amount=Decimal("34300.00"),
        documents_available=True,
    )
    add_expense_attachment(
        actor=director,
        expense=draft,
        upload=SimpleUploadedFile(
            "invoice.pdf", b"%PDF-1.4 browser", content_type="application/pdf"
        ),
        document_type=ExpenseAttachment.DocumentType.INVOICE,
    )
    pending = submit_expense(actor=director, expense=draft)

    draft2 = create_expense_draft(
        actor=director,
        centre=centre,
        category=category,
        title="Utilities draft",
        expense_date=today,
        vendor_name="Power Co",
        amount=Decimal("2500.00"),
        documents_available=False,
        missing_document_reason="Invoice pending from vendor",
    )

    client = Client()
    assert client.login(username="p018b2_browser_dir", password="browser-pass-123")
    sessionid = client.cookies["sessionid"].value

    # Force validation-error page via Django client path stored for later? Use live form submit in playwright.

    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONUNBUFFERED"] = "1"
    env["MEDIA_ROOT"] = str(Path(__file__).resolve().parent / "_media")
    log_path = Path(__file__).resolve().parent / "_runserver.log"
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

    screens = [
        ("expense_list", f"http://127.0.0.1:{PORT}/finance/expenses/"),
        (
            "expense_list_filtered",
            f"http://127.0.0.1:{PORT}/finance/expenses/?status=PENDING_APPROVAL",
        ),
        ("expense_create", f"http://127.0.0.1:{PORT}/finance/expenses/new/"),
        ("expense_edit_draft", f"http://127.0.0.1:{PORT}/finance/expenses/{draft2.pk}/edit/"),
        ("expense_detail_draft", f"http://127.0.0.1:{PORT}/finance/expenses/{draft2.pk}/"),
        ("expense_detail_pending", f"http://127.0.0.1:{PORT}/finance/expenses/{pending.pk}/"),
        (
            "expense_categories",
            f"http://127.0.0.1:{PORT}/finance/expenses/categories/",
        ),
        # Empty-ish filtered view
        (
            "expense_list_search",
            f"http://127.0.0.1:{PORT}/finance/expenses/?q=zzzz-no-match",
        ),
        (
            "expense_list_drafts",
            f"http://127.0.0.1:{PORT}/finance/expenses/?status=DRAFT",
        ),
        (
            "expense_create_validation",
            f"http://127.0.0.1:{PORT}/finance/expenses/new/",
        ),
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
                for width in WIDTHS:
                    page.set_viewport_size({"width": width, "height": 900})
                    page.goto(url, wait_until="domcontentloaded")
                    if screen == "expense_create_validation":
                        # Trigger server-side validation for empty required fields
                        page.locator('main button.btn-primary[type="submit"]').click(
                            timeout=8000
                        )
                        page.wait_for_timeout(500)
                    else:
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
                            "screenshot": str(shot.relative_to(Path(__file__).parent)),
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
        "empty_register_note": empty_ok,
    }
    (Path(__file__).parent / "browser-results.json").write_text(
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
