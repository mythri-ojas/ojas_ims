"""P019-B2 browser: 10 screens × 7 widths = 70 combinations."""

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
from apps.batches.services import save_new_batch
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.faculty.models import Faculty
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.models import Payment
from common.choices import AdmissionStatus, BatchStatus, PaymentMode, PaymentStatus

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8802
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="fce_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    finance = UserModel.objects.create_user(
        username="fce_br_fin", password="pass", role=User.Role.FINANCE
    )
    counsellor = UserModel.objects.create_user(
        username="fce_br_cou", password="pass", role=User.Role.COUNSELLOR
    )
    centre = create_centre(actor=director, code="FBR", name="FCE Browser Centre")
    assign_user_to_centre(actor=director, user=finance, centre=centre, make_default=True)
    course_se, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    course_py, _ = Course.objects.get_or_create(
        name="Python", defaults={"course_code": "PY", "is_active": True}
    )
    for course, code in ((course_se, "SE"), (course_py, "PY")):
        if not course.course_code:
            course.course_code = code
            course.save(update_fields=["course_code"])
    faculty = Faculty.objects.create(name="Browser Faculty", mobile="9000555001", is_active=True)
    faculty.courses.add(course_se, course_py)
    fixed = create_agreement(
        actor=director,
        faculty=faculty,
        centre=centre,
        course=course_se,
        scheme="FIXED",
        fixed_amount="10000",
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 12, 31),
    )
    fixed = activate_agreement(actor=director, agreement=fixed)
    percent = create_agreement(
        actor=director,
        faculty=faculty,
        centre=centre,
        course=course_py,
        scheme="PERCENT_COLLECTIONS",
        percent_rate="40",
        effective_from=date(2026, 1, 1),
    )
    percent = activate_agreement(actor=director, agreement=percent)
    batch = save_new_batch(
        Batch(
            course=course_py,
            faculty=faculty,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 6, 30),
            start_time=dt_time(10, 0),
            end_time=dt_time(12, 0),
            status=BatchStatus.ONGOING,
            max_capacity=20,
            created_by=director,
            updated_by=director,
        )
    )
    admission = save_new_admission(
        Admission(
            student_name="Browser Student",
            mobile="9876555001",
            course=course_py,
            batch=batch,
            admission_date=date(2026, 3, 1),
            agreed_fee=Decimal("40000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=director,
            updated_by=director,
        )
    )
    Payment.objects.create(
        payment_number="PAY-FCEBR-1",
        admission=admission,
        batch_at_payment=batch,
        amount=Decimal("10000.00"),
        payment_date=date(2026, 3, 10),
        mode=PaymentMode.CASH,
        status=PaymentStatus.POSTED,
        collected_by=finance,
    )
    draft = create_entitlement_draft(
        actor=director,
        agreement=fixed,
        period_start=date(2026, 2, 1),
        period_end=date(2026, 2, 28),
    )
    pending = create_entitlement_draft(
        actor=director,
        agreement=percent,
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
    )
    pending = submit_entitlement(actor=director, entitlement=pending)
    return {
        "director": director,
        "finance": finance,
        "counsellor": counsellor,
        "draft": draft,
        "pending": pending,
    }


def main():
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    data = seed()

    proc = subprocess.Popen(
        [
            sys.executable,
            "manage.py",
            "runserver",
            f"127.0.0.1:{PORT}",
            "--noreload",
        ],
        cwd=str(ROOT),
        env={**os.environ},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2)
    try:
        from playwright.sync_api import sync_playwright

        screens = [
            ("register", reverse("faculty_compensation_entitlement_list"), "fce_br_dir"),
            ("empty_filtered", reverse("faculty_compensation_entitlement_list") + "?q=zzz-none", "fce_br_dir"),
            ("search_filters", reverse("faculty_compensation_entitlement_list") + "?status=DRAFT", "fce_br_dir"),
            ("create", reverse("faculty_compensation_entitlement_create"), "fce_br_dir"),
            ("detail_draft", reverse("faculty_compensation_entitlement_detail", args=[data["draft"].pk]), "fce_br_dir"),
            ("revise", reverse("faculty_compensation_entitlement_revise", args=[data["draft"].pk]), "fce_br_dir"),
            ("detail_pending", reverse("faculty_compensation_entitlement_detail", args=[data["pending"].pk]), "fce_br_dir"),
            ("history", reverse("faculty_compensation_entitlement_detail", args=[data["pending"].pk]), "fce_br_dir"),
            ("configs_bridge", reverse("faculty_compensation_agreement_list"), "fce_br_dir"),
            ("readonly", reverse("faculty_compensation_entitlement_list"), "fce_br_fin"),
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
                        lambda msg: errors.append(msg.text)
                        if msg.type == "error"
                        else None,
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
                    shot = SHOTS / f"{name}_{width}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    _log(f"{name} {width} {'OVERFLOW' if overflow else 'ok'}")
                    context.close()
            browser.close()
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(
            f'{{"total":{total},"overflows":{overflows},"console_errors":{console_errors}}}\n',
            encoding="utf-8",
        )
        if overflows or console_errors or total != 70:
            raise SystemExit(1)
    finally:
        proc.terminate()
        proc.wait(timeout=10)


if __name__ == "__main__":
    main()
