"""P018-B1 browser verification: 8 screens x 7 widths = 56 combinations."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

DB = Path(__file__).resolve().parent / "_browser.sqlite3"
SHOTS = Path(__file__).resolve().parent / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)

if DB.exists():
    DB.unlink()

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
# Prevent .env Neon host if present
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client

from apps.accounts.models import User
from apps.finance.expense_categories import (
    create_expense_category,
    deactivate_expense_category,
)
from apps.finance.models import ExpenseCategory

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
UserModel = get_user_model()
print("USING_DB", settings.DATABASES["default"])


def seed():
    call_command("migrate", verbosity=0)
    UserModel.objects.filter(username="p018b1_browser_dir").delete()
    director = UserModel.objects.create_user(
        username="p018b1_browser_dir",
        password="browser-pass-123",
        role=User.Role.DIRECTOR,
        email="p018b1@example.com",
    )
    ExpenseCategory.objects.all().delete()
    active = create_expense_category(
        actor=director, name="Office Rent", code="RENT", description="Lease"
    )
    inactive = create_expense_category(actor=director, name="Legacy Misc", code="LEG")
    deactivate_expense_category(inactive, actor=director)
    return director, active


def main():
    from playwright.sync_api import sync_playwright

    director, active = seed()
    client = Client()
    ok = client.login(username="p018b1_browser_dir", password="browser-pass-123")
    assert ok, "login failed"
    sessionid = client.cookies["sessionid"].value

    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
    env["PYTHONPATH"] = str(ROOT)
    log_path = Path(__file__).resolve().parent / "_runserver.log"
    env["PYTHONUNBUFFERED"] = "1"
    log_fh = open(log_path, "w", encoding="utf-8", buffering=1)
    proc = subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "manage.py"),
            "runserver",
            "127.0.0.1:8791",
            "--noreload",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )
    ready = False
    for _ in range(60):
        time.sleep(0.25)
        log_fh.flush()
        text = log_path.read_text(encoding="utf-8", errors="replace")
        if "Starting development server" in text or "Quit the server with CTRL-BREAK" in text:
            ready = True
            break
        if proc.poll() is not None:
            break
    if not ready:
        log_fh.flush()
        raise RuntimeError(
            f"runserver failed poll={proc.poll()} root={ROOT} log=\n"
            f"{log_path.read_text(encoding='utf-8', errors='replace')}"
        )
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
            page.on(
                "pageerror",
                lambda exc: console_errors.append(str(exc)),
            )
            screens = [
                ("01_default", "/finance/expenses/categories/"),
                ("02_active", "/finance/expenses/categories/?status=active"),
                ("03_inactive", "/finance/expenses/categories/?status=inactive"),
                ("04_search", "/finance/expenses/categories/?q=Office"),
                ("05_add", "/finance/expenses/categories/"),
                ("06_edit", f"/finance/expenses/categories/{active.pk}/edit/"),
                (
                    "07_deactivate_confirm",
                    f"/finance/expenses/categories/{active.pk}/deactivate/",
                ),
                ("08_empty", "/finance/expenses/categories/?q=zzznomatch"),
            ]
            for screen_id, path in screens:
                for width in WIDTHS:
                    page.set_viewport_size({"width": width, "height": 900})
                    page.goto(f"http://127.0.0.1:8791{path}", wait_until="domcontentloaded")
                    page.wait_for_timeout(250)
                    if screen_id == "05_add":
                        btn = page.locator("#openNewExpenseCategoryBtn")
                        if btn.count():
                            btn.click()
                            page.wait_for_timeout(350)
                    metrics = page.evaluate(
                        """() => ({
                            scrollWidth: document.documentElement.scrollWidth,
                            clientWidth: document.documentElement.clientWidth,
                            title: document.title,
                        })"""
                    )
                    overflow = metrics["scrollWidth"] > metrics["clientWidth"] + 1
                    shot = SHOTS / f"{screen_id}_{width}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    results.append(
                        {
                            "screen": screen_id,
                            "width": width,
                            "scrollWidth": metrics["scrollWidth"],
                            "clientWidth": metrics["clientWidth"],
                            "overflow": overflow,
                            "title": metrics["title"],
                            "screenshot": str(shot.relative_to(Path(__file__).parent)),
                        }
                    )
                    print(screen_id, width, "OVERFLOW" if overflow else "ok", metrics["title"])
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
            proc.wait(timeout=5)
        try:
            log_fh.close()
        except Exception:
            pass
        time.sleep(0.5)

    out = Path(__file__).resolve().parent / "browser-results.json"
    payload = {
        "combinations": results,
        "console_errors": console_errors,
        "overflow_count": sum(1 for r in results if r["overflow"]),
        "total": len(results),
    }
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    overflows = payload["overflow_count"]
    print(
        f"TOTAL {len(results)} overflows={overflows} "
        f"console_errors={len(console_errors)}"
    )
    try:
        if DB.exists():
            DB.unlink()
    except OSError as exc:
        print(f"cleanup_db_skipped: {exc}")


if __name__ == "__main__":
    main()
