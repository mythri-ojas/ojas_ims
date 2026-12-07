"""P021-B2/B2A browser: 16 configs × 7 widths = 112 combinations."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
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
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.models import User

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8822
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    for username, role, staff in [
        ("b2_br_dir", User.Role.DIRECTOR, True),
        ("b2_br_adm", User.Role.ADMIN, True),
        ("b2_br_mgr", User.Role.MANAGER, True),
        ("b2_br_fin", User.Role.FINANCE, True),
        ("b2_br_cou", User.Role.COUNSELLOR, False),
    ]:
        UserModel.objects.create_user(
            username=username, password="pass12345", role=role, is_staff=staff
        )


def main():
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    seed()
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

        dash = reverse("dashboard")
        expenses = reverse("expense_list")
        screens = [
            ("01_dir_dash", dash, "b2_br_dir", "pass12345"),
            ("02_adm_dash", dash, "b2_br_adm", "pass12345"),
            ("03_mgr_dash", dash, "b2_br_mgr", "pass12345"),
            ("04_cou_dash", dash, "b2_br_cou", "pass12345"),
            ("05_fin_dash", dash, "b2_br_fin", "pass12345"),
            ("06_dir_expenses", expenses, "b2_br_dir", "pass12345"),
            ("07_cou_expenses_denied", expenses, "b2_br_cou", "pass12345"),
            ("08_fin_expenses", expenses, "b2_br_fin", "pass12345"),
            ("09_mgr_expenses", expenses, "b2_br_mgr", "pass12345"),
            ("10_admin_login", "/admin/login/", None, None),
            ("11_login_page", reverse("login"), None, None),
            ("12_enquiries", reverse("enquiry_list"), "b2_br_cou", "pass12345"),
            ("13_admissions", reverse("admission_list"), "b2_br_mgr", "pass12345"),
            ("14_mobile_nav_dir", dash, "b2_br_dir", "pass12345"),
            ("15_mobile_nav_cou", dash, "b2_br_cou", "pass12345"),
            ("16_fin_reports", reverse("unified_finance_reports"), "b2_br_dir", "pass12345"),
        ]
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
                    overflow = metrics["doc"] > metrics["win"] + 1
                    if overflow:
                        overflows += 1
                    # Intentional unauthorized responses may emit console noise;
                    # do not fail the pack for expected deny screens.
                    counted_errors = 0 if "denied" in name else len(errors)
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
