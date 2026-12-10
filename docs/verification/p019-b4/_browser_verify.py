"""P019-B4 browser: 14 screens × 7 widths = 98 combinations."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import date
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
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.faculty.models import Faculty
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    business_today,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import (
    record_faculty_payout,
    reverse_faculty_payout,
)

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8804
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="fcp_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="fcp_br_admin", password="pass", role=User.Role.ADMIN
    )
    finance = UserModel.objects.create_user(
        username="fcp_br_fin", password="pass", role=User.Role.FINANCE
    )
    manager = UserModel.objects.create_user(
        username="fcp_br_mgr", password="pass", role=User.Role.MANAGER
    )
    centre = create_centre(actor=director, code="PBR", name="Payout Browser Centre")
    assign_user_to_centre(actor=director, user=admin, centre=centre, make_default=True)
    assign_user_to_centre(actor=director, user=finance, centre=centre, make_default=True)
    assign_user_to_centre(actor=director, user=manager, centre=centre, make_default=True)
    course, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    if not course.course_code:
        course.course_code = "SE"
        course.save(update_fields=["course_code"])
    faculty = Faculty.objects.create(name="Payout Browser Faculty", mobile="9000123456", is_active=True)
    faculty.courses.add(course)
    agreement = create_agreement(
        actor=director,
        faculty=faculty,
        centre=centre,
        course=course,
        scheme="FIXED",
        fixed_amount="10000",
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 12, 31),
    )
    agreement = activate_agreement(actor=director, agreement=agreement)

    def make_approved(day):
        d = create_entitlement_draft(
            actor=manager,
            agreement=agreement,
            period_start=date(2026, 2, day),
            period_end=date(2026, 2, day),
        )
        p = submit_entitlement(actor=manager, entitlement=d)
        return approve_entitlement(actor=admin, entitlement=p)

    unpaid = make_approved(1)
    partial = make_approved(2)
    record_faculty_payout(
        actor=finance, entitlement=partial, amount="4000", mode="CASH",
        payment_date=business_today(),
    )
    full = make_approved(3)
    record_faculty_payout(
        actor=finance, entitlement=full, amount="10000", mode="CASH",
        payment_date=business_today(),
    )
    pay = record_faculty_payout(
        actor=finance, entitlement=make_approved(4), amount="1500", mode="UPI",
        transaction_reference="UPI-BR", payment_date=business_today(),
    )
    reversed_pay = record_faculty_payout(
        actor=finance, entitlement=make_approved(5), amount="2000", mode="CASH",
        payment_date=business_today(),
    )
    reverse_faculty_payout(actor=director, payout=reversed_pay, reason="Browser reverse")
    reversed_pay.refresh_from_db()
    return {
        "unpaid": unpaid,
        "partial": partial,
        "full": full,
        "pay": pay,
        "reversed_pay": reversed_pay,
    }


def main():
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    data = seed()
    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env={**os.environ},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2)
    try:
        from playwright.sync_api import sync_playwright

        screens = [
            ("entitlement_register", reverse("faculty_compensation_entitlement_list"), "fcp_br_admin"),
            ("unpaid_detail", reverse("faculty_compensation_entitlement_detail", args=[data["unpaid"].pk]), "fcp_br_admin"),
            ("partial_detail", reverse("faculty_compensation_entitlement_detail", args=[data["partial"].pk]), "fcp_br_admin"),
            ("full_detail", reverse("faculty_compensation_entitlement_detail", args=[data["full"].pk]), "fcp_br_admin"),
            ("payout_form", reverse("faculty_compensation_payout_create", args=[data["unpaid"].pk]), "fcp_br_fin"),
            ("cash_form", reverse("faculty_compensation_payout_create", args=[data["unpaid"].pk]), "fcp_br_fin"),
            ("noncash_form", reverse("faculty_compensation_payout_create", args=[data["unpaid"].pk]), "fcp_br_fin"),
            ("validation", reverse("faculty_compensation_payout_create", args=[data["unpaid"].pk]), "fcp_br_fin"),
            ("backdate_form", reverse("faculty_compensation_payout_create", args=[data["unpaid"].pk]), "fcp_br_admin"),
            ("payout_register", reverse("faculty_compensation_payout_list"), "fcp_br_admin"),
            ("payout_detail", reverse("faculty_compensation_payout_detail", args=[data["pay"].pk]), "fcp_br_admin"),
            ("reverse_confirm", reverse("faculty_compensation_payout_reverse", args=[data["pay"].pk]), "fcp_br_dir"),
            ("reversed_history", reverse("faculty_compensation_payout_detail", args=[data["reversed_pay"].pk]), "fcp_br_dir"),
            ("readonly_mgr", reverse("faculty_compensation_payout_list"), "fcp_br_mgr"),
        ]
        overflows = 0
        console_errors = 0
        total = 0
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for name, path, username in screens:
                for width in WIDTHS:
                    total += 1
                    context = browser.new_context(viewport={"width": width, "height": 900})
                    page = context.new_page()
                    errors = []
                    page.on(
                        "console",
                        lambda msg: errors.append(msg.text) if msg.type == "error" else None,
                    )
                    page.goto(f"http://127.0.0.1:{PORT}/accounts/login/")
                    page.fill('input[name="username"]', username)
                    page.fill('input[name="password"]', "pass")
                    page.click("#loginSubmit")
                    page.wait_for_load_state("networkidle")
                    page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("domcontentloaded")
                    if name == "cash_form":
                        page.select_option("#id_fcpay_mode", "CASH")
                    if name == "noncash_form":
                        page.select_option("#id_fcpay_mode", "UPI")
                    if name == "validation":
                        page.fill('input[name="amount"]', "0")
                        page.click("#facultyCompensationPayoutForm button.btn-primary")
                        page.wait_for_load_state("domcontentloaded")
                    metrics = page.evaluate(
                        """() => ({
                            doc: document.documentElement.scrollWidth,
                            win: window.innerWidth
                        })"""
                    )
                    overflow = metrics["doc"] > metrics["win"] + 1
                    if overflow:
                        overflows += 1
                    if errors:
                        console_errors += len(errors)
                    page.screenshot(path=str(SHOTS / f"{name}_{width}.png"), full_page=True)
                    _log(f"{name} {width} {'OVERFLOW' if overflow else 'ok'}")
                    context.close()
            browser.close()
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(
            f'{{"total":{total},"overflows":{overflows},"console_errors":{console_errors}}}\n',
            encoding="utf-8",
        )
        if overflows or console_errors or total != 98:
            raise SystemExit(1)
    finally:
        proc.terminate()
        proc.wait(timeout=10)


if __name__ == "__main__":
    main()
