"""P021-BA browser: 34 configs × 7 widths = 238 combinations."""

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
PORT = 8827
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"
EXPECTED = 238


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    for username, role, staff in [
        ("ba_br_dir", User.Role.DIRECTOR, True),
        ("ba_br_adm", User.Role.ADMIN, True),
        ("ba_br_fin", User.Role.FINANCE, True),
        ("ba_br_mgr", User.Role.MANAGER, True),
        ("ba_br_cou", User.Role.COUNSELLOR, False),
    ]:
        UserModel.objects.create_user(
            username=username, password="pass12345", role=role, is_staff=staff
        )
    admin = UserModel.objects.get(username="ba_br_adm")
    course = make_course(name="BA Browser Course", course_code="BABR")
    admission = make_admission(
        course=course,
        agreed_fee="15000.00",
        user=admin,
        student_name="BA Browser Student",
        mobile="9876511201",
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
            ("03_dashboard", reverse("dashboard"), "ba_br_dir", "pass12345"),
            ("04_enquiry_list", reverse("enquiry_list"), "ba_br_cou", "pass12345"),
            ("05_enquiry_form", reverse("enquiry_create"), "ba_br_cou", "pass12345"),
            ("06_course_list", reverse("course_list"), "ba_br_adm", "pass12345"),
            ("07_faculty_list", reverse("faculty_list"), "ba_br_adm", "pass12345"),
            ("08_batch_list", reverse("batch_list"), "ba_br_mgr", "pass12345"),
            ("09_admission_list", reverse("admission_list"), "ba_br_adm", "pass12345"),
            ("10_admission_form", reverse("admission_create"), "ba_br_adm", "pass12345"),
            (
                "11_admission_detail",
                reverse("admission_detail", kwargs={"pk": admission.pk}),
                "ba_br_adm",
                "pass12345",
            ),
            (
                "12_payment_form",
                reverse("collect_payment", kwargs={"admission_pk": admission.pk}),
                "ba_br_adm",
                "pass12345",
            ),
            ("13_fee_dues", reverse("fee_dues_list"), "ba_br_dir", "pass12345"),
            ("14_expenses", reverse("expense_list"), "ba_br_dir", "pass12345"),
            ("15_expense_create", reverse("expense_create"), "ba_br_adm", "pass12345"),
            ("16_recurring", reverse("recurring_expense_list"), "ba_br_dir", "pass12345"),
            (
                "17_fc_entitlements",
                reverse("faculty_compensation_entitlement_list"),
                "ba_br_fin",
                "pass12345",
            ),
            (
                "18_fc_payouts",
                reverse("faculty_compensation_payout_list"),
                "ba_br_fin",
                "pass12345",
            ),
            ("19_fc_reports", reverse("faculty_compensation_reports"), "ba_br_dir", "pass12345"),
            ("20_uf_reports", reverse("unified_finance_reports"), "ba_br_dir", "pass12345"),
            (
                "21_uf_activity",
                f"{reverse('unified_finance_reports')}?report=financial_activity",
                "ba_br_dir",
                "pass12345",
            ),
            (
                "22_uf_receivables",
                f"{reverse('unified_finance_reports')}?report=receivables",
                "ba_br_dir",
                "pass12345",
            ),
            (
                "23_uf_payables",
                f"{reverse('unified_finance_reports')}?report=payables",
                "ba_br_dir",
                "pass12345",
            ),
            (
                "24_uf_reversals",
                f"{reverse('unified_finance_reports')}?report=reversal_adjustments",
                "ba_br_dir",
                "pass12345",
            ),
            ("25_centres", reverse("centre_list"), "ba_br_dir", "pass12345"),
            ("26_health", reverse("health_live"), None, None),
            ("27_cou_expense_denied", reverse("expense_list"), "ba_br_cou", "pass12345"),
            (
                "28_payment_denied",
                reverse("collect_payment", kwargs={"admission_pk": admission.pk}),
                "ba_br_cou",
                "pass12345",
            ),
            ("29_missing_404", "/this-ba-missing-page/", "ba_br_adm", "pass12345"),
            ("30_admin_login", "/admin/login/", "ba_br_dir", "pass12345"),
            ("31_login_again", reverse("login"), None, None),
            ("32_mobile_dash", reverse("dashboard"), "ba_br_adm", "pass12345"),
            (
                "33_uf_modes",
                f"{reverse('unified_finance_reports')}?report=payment_modes",
                "ba_br_dir",
                "pass12345",
            ),
            ("34_fc_agreements", reverse("faculty_compensation_agreement_list"), "ba_br_dir", "pass12345"),
        ]
        assert len(screens) == 34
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
                        page.fill('input[name="username"]', "no_such_user_ba")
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
                    deny = (
                        "denied" in name
                        or "404" in name
                        or "invalid" in name
                        or name == "26_health"
                    )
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
            "expected": EXPECTED,
        }
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(json.dumps(summary) + "\n", encoding="utf-8")
        (HERE / "browser-results.json").write_text(
            json.dumps({**summary, "combinations": results}, indent=2), encoding="utf-8"
        )
        if overflows or console_errors or total != EXPECTED:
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
