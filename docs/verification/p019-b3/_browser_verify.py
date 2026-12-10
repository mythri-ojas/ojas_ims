"""P019-B3 browser: 10 screens × 7 widths = 70 combinations."""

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
    create_agreement,
)
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    reject_entitlement,
    submit_entitlement,
)

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8803
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="fce3_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="fce3_br_admin", password="pass", role=User.Role.ADMIN
    )
    manager = UserModel.objects.create_user(
        username="fce3_br_mgr", password="pass", role=User.Role.MANAGER
    )
    centre = create_centre(actor=director, code="B3R", name="B3 Browser Centre")
    assign_user_to_centre(actor=director, user=admin, centre=centre, make_default=True)
    assign_user_to_centre(actor=director, user=manager, centre=centre, make_default=True)
    course, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    if not course.course_code:
        course.course_code = "SE"
        course.save(update_fields=["course_code"])
    faculty = Faculty.objects.create(name="B3 Browser Faculty", mobile="9000888001", is_active=True)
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

    pending = create_entitlement_draft(
        actor=manager,
        agreement=agreement,
        period_start=date(2026, 2, 1),
        period_end=date(2026, 2, 28),
    )
    pending = submit_entitlement(actor=manager, entitlement=pending)

    approved = create_entitlement_draft(
        actor=manager,
        agreement=agreement,
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
    )
    approved = submit_entitlement(actor=manager, entitlement=approved)
    approved = approve_entitlement(actor=admin, entitlement=approved)

    rejected = create_entitlement_draft(
        actor=manager,
        agreement=agreement,
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 30),
    )
    rejected = submit_entitlement(actor=manager, entitlement=rejected)
    rejected = reject_entitlement(actor=admin, entitlement=rejected, reason="Browser reject")

    return {
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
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
            ("register", reverse("faculty_compensation_entitlement_list"), "fce3_br_admin"),
            ("pending_filter", reverse("faculty_compensation_entitlement_list") + "?status=PENDING_APPROVAL", "fce3_br_admin"),
            ("approved_filter", reverse("faculty_compensation_entitlement_list") + "?status=APPROVED", "fce3_br_admin"),
            ("detail_pending", reverse("faculty_compensation_entitlement_detail", args=[data["pending"].pk]), "fce3_br_admin"),
            ("detail_approved", reverse("faculty_compensation_entitlement_detail", args=[data["approved"].pk]), "fce3_br_admin"),
            ("detail_rejected", reverse("faculty_compensation_entitlement_detail", args=[data["rejected"].pk]), "fce3_br_mgr"),
            ("self_blocked", reverse("faculty_compensation_entitlement_detail", args=[data["pending"].pk]), "fce3_br_mgr"),
            ("history", reverse("faculty_compensation_entitlement_detail", args=[data["approved"].pk]), "fce3_br_dir"),
            ("readonly_fin", reverse("faculty_compensation_entitlement_list"), "fce3_br_mgr"),
            ("empty_filtered", reverse("faculty_compensation_entitlement_list") + "?q=zzz-none", "fce3_br_admin"),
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
