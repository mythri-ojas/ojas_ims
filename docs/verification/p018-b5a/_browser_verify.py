"""P018-B5A browser smoke: recurring expense screens × 7 widths (98 combinations)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import date, timedelta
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
from django.core.management import call_command
from django.test import Client

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.finance.expense_categories import create_expense_category
from apps.finance.fee_followups import business_today
from apps.finance.models import RecurringExpense
from apps.finance.recurring_expenses import (
    create_recurring_expense,
    generate_expense_from_occurrence,
    list_eligible_virtual_occurrences,
)

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8796
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def main():
    from playwright.sync_api import sync_playwright

    RUN_LOG.write_text("", encoding="utf-8")
    _log(f"USING_DB {settings.DATABASES['default']}")

    call_command("migrate", verbosity=0)
    for u in ("p018b5_dir", "p018b5_mgr", "p018b5_fin"):
        UserModel.objects.filter(username=u).delete()
    director = UserModel.objects.create_user(
        username="p018b5_dir", password="browser-pass-123", role=User.Role.DIRECTOR
    )
    manager = UserModel.objects.create_user(
        username="p018b5_mgr", password="browser-pass-123", role=User.Role.MANAGER
    )
    finance = UserModel.objects.create_user(
        username="p018b5_fin", password="browser-pass-123", role=User.Role.FINANCE
    )
    centre = create_centre(actor=director, code="ATP", name="Anantapuramu Centre")
    assign_user_to_centre(actor=director, user=manager, centre=centre)
    assign_user_to_centre(actor=director, user=finance, centre=centre)
    category = create_expense_category(actor=director, name="Office Rent", code="RENT")
    today = business_today()
    anchor = date(today.year, today.month, min(5, 28))
    if today.day < 5:
        anchor = date(today.year, today.month, 1)

    fixed_recurring = create_recurring_expense(
        actor=director,
        centre=centre,
        category=category,
        title="Monthly office rent",
        description="Fixed rent template",
        vendor_name="Landlord Co",
        vendor_contact="",
        amount_type=RecurringExpense.AmountType.FIXED,
        expected_amount=Decimal("34300.00"),
        frequency=RecurringExpense.Frequency.MONTHLY,
        schedule_anchor_date=anchor,
        start_date=today - timedelta(days=120),
        end_date=None,
    )

    variable_recurring = create_recurring_expense(
        actor=director,
        centre=centre,
        category=category,
        title="Variable utilities",
        description="Variable amount planning",
        vendor_name="Utility Board",
        vendor_contact="",
        amount_type=RecurringExpense.AmountType.VARIABLE,
        expected_amount=Decimal("5000.00"),
        frequency=RecurringExpense.Frequency.MONTHLY,
        schedule_anchor_date=anchor,
        start_date=today - timedelta(days=30),
        end_date=None,
    )

    custom_recurring = create_recurring_expense(
        actor=director,
        centre=centre,
        category=category,
        title="Custom interval service",
        description="Every 45 days",
        vendor_name="Vendor X",
        vendor_contact="",
        amount_type=RecurringExpense.AmountType.FIXED,
        expected_amount=Decimal("2500.00"),
        frequency=RecurringExpense.Frequency.CUSTOM,
        custom_interval_days=45,
        schedule_anchor_date=today - timedelta(days=90),
        start_date=today - timedelta(days=90),
        end_date=None,
    )
    _ = custom_recurring  # seed reference for register variety

    eligible = list_eligible_virtual_occurrences(
        fixed_recurring, today=today, include_overdue=True
    )
    history_item = eligible[0] if eligible else None
    if history_item:
        generate_expense_from_occurrence(
            actor=manager,
            recurring=fixed_recurring,
            period_key=history_item.period_key,
            series_index=history_item.series_index,
        )

    skip_target = None
    for item in eligible[1:] if len(eligible) > 1 else eligible:
        skip_target = item
        break

    gen_target = None
    for item in list_eligible_virtual_occurrences(
        fixed_recurring, today=today, include_overdue=True
    ):
        if item.eligible:
            gen_target = item
            break

    client = Client()
    assert client.login(username="p018b5_dir", password="browser-pass-123")
    dir_sid = client.cookies["sessionid"].value
    client_mgr = Client()
    assert client_mgr.login(username="p018b5_mgr", password="browser-pass-123")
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
    create_url = f"{base}/finance/expenses/recurring/new/"
    detail_url = f"{base}/finance/expenses/recurring/{fixed_recurring.pk}/"
    pause_url = f"{base}/finance/expenses/recurring/{fixed_recurring.pk}/pause/"
    skip_url = ""
    if skip_target:
        skip_url = (
            f"{base}/finance/expenses/recurring/{fixed_recurring.pk}/skip/"
            f"?period_key={skip_target.period_key}&series_index={skip_target.series_index}"
        )
    else:
        skip_url = f"{base}/finance/expenses/recurring/{fixed_recurring.pk}/skip/"
    gen_url = create_url
    if gen_target:
        gen_url = (
            f"{base}/finance/expenses/recurring/{fixed_recurring.pk}/generate/"
            f"?period_key={gen_target.period_key}&series_index={gen_target.series_index}"
        )

    # screen, url, session, optional hook name
    screens = [
        ("recurring_register", f"{base}/finance/expenses/recurring/", dir_sid, None),
        (
            "empty_register",
            f"{base}/finance/expenses/recurring/?q=__browser_empty_xx__",
            dir_sid,
            None,
        ),
        ("create_form", create_url, dir_sid, None),
        ("fixed_amount_form", create_url, dir_sid, "fixed_amount"),
        ("variable_amount_form", create_url, dir_sid, "variable_amount"),
        ("custom_frequency_form", create_url, dir_sid, "custom_frequency"),
        ("validation_errors", create_url, dir_sid, "validation"),
        ("template_detail", detail_url, dir_sid, None),
        ("overdue_occurrence_view", detail_url, dir_sid, "overdue_section"),
        ("generation_form", gen_url, dir_sid, None),
        ("occurrence_history", detail_url, dir_sid, "history_section"),
        ("pause_resume_form", pause_url, dir_sid, None),
        ("skip_confirmation", skip_url, dir_sid, None),
        (
            "manager_readonly",
            f"{base}/finance/expenses/recurring/{variable_recurring.pk}/",
            mgr_sid,
            None,
        ),
    ]

    def apply_hook(page, hook: str | None) -> None:
        if not hook:
            return
        if hook == "fixed_amount":
            page.select_option('select[name="amount_type"]', "FIXED")
            page.select_option('select[name="frequency"]', "MONTHLY")
        elif hook == "variable_amount":
            page.select_option('select[name="amount_type"]', "VARIABLE")
        elif hook == "custom_frequency":
            page.select_option('select[name="frequency"]', "CUSTOM")
            days = page.locator('input[name="custom_interval_days"]')
            if days.count():
                days.first.fill("45")
        elif hook == "validation":
            try:
                page.locator('main button[type="submit"]').first.click(timeout=4000)
                page.wait_for_timeout(400)
            except Exception:
                pass
        elif hook == "overdue_section":
            try:
                page.locator("text=Outstanding ungenerated periods").first.scroll_into_view_if_needed(
                    timeout=3000
                )
            except Exception:
                pass
        elif hook == "history_section":
            try:
                page.locator("text=Occurrence history").first.scroll_into_view_if_needed(
                    timeout=3000
                )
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


if __name__ == "__main__":
    main()