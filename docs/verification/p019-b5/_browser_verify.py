"""P019-B5 browser: 16 screens × 7 widths = 112 combinations."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import date, time as dt_time
from decimal import Decimal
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
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.batches.models import Batch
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
from common.choices import AdmissionStatus, BatchStatus, PaymentMode, PaymentStatus
from apps.finance.models import Payment

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8805
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="fcr_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="fcr_br_admin", password="pass", role=User.Role.ADMIN
    )
    finance = UserModel.objects.create_user(
        username="fcr_br_fin", password="pass", role=User.Role.FINANCE
    )
    manager = UserModel.objects.create_user(
        username="fcr_br_mgr", password="pass", role=User.Role.MANAGER
    )
    centre = create_centre(actor=director, code="P5R", name="Reports Browser Centre")
    empty_centre = create_centre(actor=director, code="P5E", name="Empty Outstanding Centre")
    assign_user_to_centre(actor=director, user=admin, centre=centre, make_default=True)
    assign_user_to_centre(actor=director, user=finance, centre=centre, make_default=True)
    assign_user_to_centre(actor=director, user=manager, centre=centre, make_default=True)
    course, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    if not course.course_code:
        course.course_code = "SE"
        course.save(update_fields=["course_code"])
    faculty = Faculty.objects.create(
        name="Reports Browser Faculty", mobile="9000223344", is_active=True
    )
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

    def make_approved(day, batch=None):
        d = create_entitlement_draft(
            actor=manager,
            agreement=agreement,
            period_start=date(2026, 2, day),
            period_end=date(2026, 2, day),
            batch=batch,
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
    batch = Batch.objects.create(
        batch_number="P5R-BATCH",
        course=course,
        faculty=faculty,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 6, 30),
        start_time=dt_time(10, 0),
        end_time=dt_time(12, 0),
        status=BatchStatus.SCHEDULED,
        created_by=director,
    )
    contrib_ent = make_approved(4, batch=batch)
    record_faculty_payout(
        actor=finance, entitlement=contrib_ent, amount="5000", mode="CASH",
        payment_date=business_today(),
    )
    admission = Admission(
        student_name="Browser Student",
        mobile="9876543210",
        course=course,
        batch=batch,
        admission_date=business_today(),
        agreed_fee=Decimal("50000.00"),
        status=AdmissionStatus.ACTIVE,
        created_by=director,
        updated_by=director,
    )
    admission = save_new_admission(admission)
    Payment.objects.create(
        payment_number="PAY-BR-P5-1",
        admission=admission,
        amount=Decimal("50000.00"),
        payment_date=business_today(),
        mode=PaymentMode.CASH,
        status=PaymentStatus.POSTED,
        batch_at_payment=batch,
        collected_by=finance,
    )
    rev_pay = record_faculty_payout(
        actor=finance, entitlement=make_approved(5), amount="2000", mode="CASH",
        payment_date=business_today(),
    )
    reverse_faculty_payout(actor=director, payout=rev_pay, reason="Browser reverse")
    rev_pay.refresh_from_db()
    return {
        "unpaid": unpaid,
        "batch": batch,
        "empty_centre": empty_centre,
        "centre": centre,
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

        reports = reverse("faculty_compensation_reports")
        outstanding = reverse("faculty_compensation_outstanding_list")
        entitlement = reverse("faculty_compensation_entitlement_list")
        batch_id = data["batch"].pk
        centre_q = f"centre={data['empty_centre'].pk}"
        screens = [
            ("register", entitlement, "fcr_br_admin"),
            ("filters", f"{reports}?centre={data['centre'].pk}&scheme=FIXED", "fcr_br_admin"),
            ("outstanding", outstanding, "fcr_br_admin"),
            ("empty_outstanding", f"{outstanding}?{centre_q}", "fcr_br_admin"),
            ("overview", f"{reports}?report=overview", "fcr_br_admin"),
            ("faculty", f"{reports}?report=faculty", "fcr_br_admin"),
            ("batch", f"{reports}?report=batch", "fcr_br_admin"),
            ("course", f"{reports}?report=course", "fcr_br_admin"),
            ("centre", f"{reports}?report=centre", "fcr_br_admin"),
            ("monthly", f"{reports}?report=monthly", "fcr_br_admin"),
            ("scheme", f"{reports}?report=scheme", "fcr_br_admin"),
            ("payment_mode", f"{reports}?report=payment_mode", "fcr_br_admin"),
            ("reversals", f"{reports}?report=reversals", "fcr_br_admin"),
            ("contribution", f"{reports}?report=contribution&batch_id={batch_id}", "fcr_br_admin"),
            (
                "custom_dates",
                f"{reports}?period=CUSTOM&date_from=2026-02-01&date_to=2026-02-28&report=overview",
                "fcr_br_admin",
            ),
            ("readonly_mgr", reports, "fcr_br_mgr"),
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