"""P019-BA consolidated browser: 28 screens × 7 widths = 196 combinations."""

from __future__ import annotations

import json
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
PORT = 8807
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="p019ba_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="p019ba_br_adm", password="pass", role=User.Role.ADMIN
    )
    manager = UserModel.objects.create_user(
        username="p019ba_br_mgr", password="pass", role=User.Role.MANAGER
    )
    finance = UserModel.objects.create_user(
        username="p019ba_br_fin", password="pass", role=User.Role.FINANCE
    )
    counsellor = UserModel.objects.create_user(
        username="p019ba_br_cou", password="pass", role=User.Role.COUNSELLOR
    )
    centre = create_centre(actor=director, code="P9BR", name="P019BA Browser Centre")
    for u in (admin, manager, finance):
        assign_user_to_centre(actor=director, user=u, centre=centre, make_default=True)
    course, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    if not course.course_code:
        course.course_code = "SE"
        course.save(update_fields=["course_code"])
    faculty = Faculty.objects.create(
        name="P019BA Browser Faculty", mobile="9700000001", is_active=True
    )
    faculty.courses.add(course)
    ag = create_agreement(
        actor=director,
        faculty=faculty,
        centre=centre,
        course=course,
        scheme="FIXED",
        fixed_amount="10000",
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 12, 31),
    )
    ag = activate_agreement(actor=director, agreement=ag)

    def make_approved(day):
        d = create_entitlement_draft(
            actor=manager,
            agreement=ag,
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
    rev = record_faculty_payout(
        actor=finance, entitlement=make_approved(4), amount="2000", mode="CASH",
        payment_date=business_today(),
    )
    reverse_faculty_payout(actor=director, payout=rev, reason="BA browser reverse")
    pending = create_entitlement_draft(
        actor=manager,
        agreement=ag,
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 1),
    )
    pending = submit_entitlement(actor=manager, entitlement=pending)
    return {
        "agreement": ag,
        "unpaid": unpaid,
        "partial": partial,
        "full": full,
        "pending": pending,
        "rev": rev,
        "counsellor": counsellor,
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
    time.sleep(2.5)
    try:
        from playwright.sync_api import sync_playwright

        ag_id = data["agreement"].pk
        unpaid_id = data["unpaid"].pk
        partial_id = data["partial"].pk
        full_id = data["full"].pk
        pending_id = data["pending"].pk
        rev_id = data["rev"].pk
        screens = [
            ("agreement_list", reverse("faculty_compensation_agreement_list"), "p019ba_br_dir"),
            (
                "agreement_detail",
                reverse("faculty_compensation_agreement_detail", args=[ag_id]),
                "p019ba_br_dir",
            ),
            ("entitlement_list", reverse("faculty_compensation_entitlement_list"), "p019ba_br_mgr"),
            (
                "entitlement_detail_unpaid",
                reverse("faculty_compensation_entitlement_detail", args=[unpaid_id]),
                "p019ba_br_adm",
            ),
            (
                "entitlement_detail_partial",
                reverse("faculty_compensation_entitlement_detail", args=[partial_id]),
                "p019ba_br_adm",
            ),
            (
                "entitlement_detail_full",
                reverse("faculty_compensation_entitlement_detail", args=[full_id]),
                "p019ba_br_adm",
            ),
            (
                "entitlement_pending",
                reverse("faculty_compensation_entitlement_detail", args=[pending_id]),
                "p019ba_br_adm",
            ),
            ("payout_list", reverse("faculty_compensation_payout_list"), "p019ba_br_fin"),
            (
                "payout_detail_reversed",
                reverse("faculty_compensation_payout_detail", args=[rev_id]),
                "p019ba_br_dir",
            ),
            ("outstanding", reverse("faculty_compensation_outstanding_list"), "p019ba_br_mgr"),
            ("reports_overview", f"{reverse('faculty_compensation_reports')}?report=overview", "p019ba_br_dir"),
            ("reports_faculty", f"{reverse('faculty_compensation_reports')}?report=faculty", "p019ba_br_dir"),
            ("reports_batch", f"{reverse('faculty_compensation_reports')}?report=batch", "p019ba_br_dir"),
            ("reports_course", f"{reverse('faculty_compensation_reports')}?report=course", "p019ba_br_dir"),
            ("reports_centre", f"{reverse('faculty_compensation_reports')}?report=centre", "p019ba_br_dir"),
            ("reports_monthly", f"{reverse('faculty_compensation_reports')}?report=monthly", "p019ba_br_dir"),
            ("reports_scheme", f"{reverse('faculty_compensation_reports')}?report=scheme", "p019ba_br_dir"),
            ("reports_mode", f"{reverse('faculty_compensation_reports')}?report=payment_mode", "p019ba_br_dir"),
            ("reports_reversals", f"{reverse('faculty_compensation_reports')}?report=reversals", "p019ba_br_dir"),
            ("dashboard_director", reverse("dashboard"), "p019ba_br_dir"),
            ("dashboard_admin", reverse("dashboard"), "p019ba_br_adm"),
            ("dashboard_finance", reverse("dashboard"), "p019ba_br_fin"),
            ("dashboard_manager", reverse("dashboard"), "p019ba_br_mgr"),
            ("dashboard_counsellor", reverse("dashboard"), "p019ba_br_cou"),
            (
                "unpaid_filter",
                f"{reverse('faculty_compensation_entitlement_list')}?status=APPROVED&settlement_status=UNPAID",
                "p019ba_br_dir",
            ),
            (
                "partial_filter",
                f"{reverse('faculty_compensation_entitlement_list')}?status=APPROVED&settlement_status=PARTIALLY_PAID",
                "p019ba_br_dir",
            ),
            (
                "pending_filter",
                f"{reverse('faculty_compensation_entitlement_list')}?status=PENDING_APPROVAL",
                "p019ba_br_dir",
            ),
            ("agreement_create", reverse("faculty_compensation_agreement_create"), "p019ba_br_dir"),
        ]
        overflows = 0
        console_errors = 0
        total = 0
        results = []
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
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(
            json.dumps(
                {"total": total, "overflows": overflows, "console_errors": console_errors}
            )
            + "\n",
            encoding="utf-8",
        )
        (HERE / "browser-results.json").write_text(
            json.dumps(
                {
                    "total": total,
                    "overflows": overflows,
                    "console_errors": console_errors,
                    "combinations": results,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        if overflows or console_errors or total != 196:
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
