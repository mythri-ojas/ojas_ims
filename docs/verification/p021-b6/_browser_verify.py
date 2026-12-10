"""P021-B6/B6A browser: 18 configs × 7 widths = 126 combinations."""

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
from apps.enquiries.tests.factories import make_course
from apps.finance.tests.test_payment_core import make_admission

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8826
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    for username, role, staff in [
        ("b6_br_dir", User.Role.DIRECTOR, True),
        ("b6_br_adm", User.Role.ADMIN, True),
        ("b6_br_fin", User.Role.FINANCE, True),
        ("b6_br_cou", User.Role.COUNSELLOR, False),
    ]:
        UserModel.objects.create_user(
            username=username, password="pass12345", role=role, is_staff=staff
        )
    admin = UserModel.objects.get(username="b6_br_adm")
    course = make_course(name="B6 Browser Course", course_code="B6BR")
    admission = make_admission(
        course=course,
        agreed_fee="12000.00",
        user=admin,
        student_name="B6 Browser Stu",
        mobile="9876511101",
    )
    return admission


def main():
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    admission = seed()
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
            ("01_login", reverse("login"), None, None),
            ("02_invalid_login", reverse("login"), None, None),
            ("03_dashboard", reverse("dashboard"), "b6_br_dir", "pass12345"),
            ("04_health", reverse("health_live"), None, None),
            ("05_payment_form", reverse("collect_payment", kwargs={"admission_pk": admission.pk}), "b6_br_adm", "pass12345"),
            ("06_fee_dues", reverse("fee_dues_list"), "b6_br_dir", "pass12345"),
            ("07_expenses", reverse("expense_list"), "b6_br_dir", "pass12345"),
            ("08_expense_create", reverse("expense_create"), "b6_br_adm", "pass12345"),
            ("09_faculty_pay", reverse("faculty_compensation_payout_list"), "b6_br_fin", "pass12345"),
            ("10_reports", reverse("unified_finance_reports"), "b6_br_dir", "pass12345"),
            ("11_cou_expense_denied", reverse("expense_list"), "b6_br_cou", "pass12345"),
            ("12_missing_404", "/this-b6-missing-page/", "b6_br_adm", "pass12345"),
            ("13_admin_login", "/admin/login/", "b6_br_dir", "pass12345"),
            ("14_mobile_dash", reverse("dashboard"), "b6_br_adm", "pass12345"),
            ("15_centres", reverse("centre_list"), "b6_br_dir", "pass12345"),
            ("16_login_again", reverse("login"), None, None),
            ("17_payment_denied", reverse("collect_payment", kwargs={"admission_pk": admission.pk}), "b6_br_cou", "pass12345"),
            ("18_fin_reports_modes", f"{reverse('unified_finance_reports')}?report=payment_modes", "b6_br_dir", "pass12345"),
        ]
        assert len(screens) == 18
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
                    if name == "02_invalid_login":
                        page.goto(f"http://127.0.0.1:{PORT}{reverse('login')}")
                        page.fill('input[name="username"]', "no_such_user_b6")
                        page.fill('input[name="password"]', "wrong-password")
                        page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                        page.wait_for_load_state("domcontentloaded")
                    else:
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
                    deny = "denied" in name or "404" in name or "invalid" in name or name == "04_health"
                    overflow = (not deny) and metrics["doc"] > metrics["win"] + 1
                    if overflow:
                        overflows += 1
                    counted_errors = 0 if deny else len(errors)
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
            "expected": 126,
        }
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(json.dumps(summary) + "\n", encoding="utf-8")
        (HERE / "browser-results.json").write_text(
            json.dumps({**summary, "combinations": results}, indent=2), encoding="utf-8"
        )
        if overflows or console_errors or total != 126:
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
