"""P019-B6 browser: 12 dashboard states × 7 widths = 84 combinations."""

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
PORT = 8806
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _approved(director, admin, manager, agreement, day):
    draft = create_entitlement_draft(
        actor=manager,
        agreement=agreement,
        period_start=date(2026, 2, day),
        period_end=date(2026, 2, day),
    )
    pending = submit_entitlement(actor=manager, entitlement=draft)
    return approve_entitlement(actor=admin, entitlement=pending)


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="fcd_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="fcd_br_admin", password="pass", role=User.Role.ADMIN
    )
    finance = UserModel.objects.create_user(
        username="fcd_br_fin", password="pass", role=User.Role.FINANCE
    )
    manager = UserModel.objects.create_user(
        username="fcd_br_mgr", password="pass", role=User.Role.MANAGER
    )
    counsellor = UserModel.objects.create_user(
        username="fcd_br_cou", password="pass", role=User.Role.COUNSELLOR
    )
    centre_a = create_centre(actor=director, code="P6A", name="Dash Centre A")
    centre_b = create_centre(actor=director, code="P6B", name="Dash Centre B")
    for u in (admin, finance, manager):
        assign_user_to_centre(actor=director, user=u, centre=centre_a, make_default=True)
    course, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    if not course.course_code:
        course.course_code = "SE"
        course.save(update_fields=["course_code"])

    def faculty(name, mobile):
        fac = Faculty.objects.create(name=name, mobile=mobile, is_active=True)
        fac.courses.add(course)
        return fac

    def agreement(fac, amount, centre=centre_a):
        ag = create_agreement(
            actor=director,
            faculty=fac,
            centre=centre,
            course=course,
            scheme="FIXED",
            fixed_amount=amount,
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        return activate_agreement(actor=director, agreement=ag)

    fa = faculty("Dash Fac A", "9400000001")
    fb = faculty("Dash Fac B", "9400000002")
    fc = faculty("Dash Fac C", "9400000003")
    fd = faculty("Dash Fac D", "9400000004")
    ag_a = agreement(fa, "10000")
    ag_b = agreement(fb, "15000")
    ag_c = agreement(fc, "8000")
    ag_d = agreement(fd, "12000")
    ea = _approved(director, admin, manager, ag_a, 1)
    eb = _approved(director, admin, manager, ag_b, 2)
    ec = _approved(director, admin, manager, ag_c, 3)
    _approved(director, admin, manager, ag_d, 4)
    record_faculty_payout(
        actor=finance, entitlement=ea, amount="6000", mode="CASH",
        payment_date=business_today(),
    )
    pb = record_faculty_payout(
        actor=finance, entitlement=eb, amount="15000", mode="CASH",
        payment_date=business_today(),
    )
    record_faculty_payout(
        actor=finance, entitlement=ec, amount="3000", mode="CASH",
        payment_date=business_today(),
    )
    reverse_faculty_payout(actor=director, payout=pb, reason="Browser reverse B")

    # Centre B obligation for multi-centre director view
    fb2 = faculty("Dash Fac CentreB", "9400000005")
    ag_b2 = agreement(fb2, "5000", centre=centre_b)
    draft_b = create_entitlement_draft(
        actor=director,
        agreement=ag_b2,
        period_start=date(2026, 2, 5),
        period_end=date(2026, 2, 5),
    )
    pending_b = submit_entitlement(actor=director, entitlement=draft_b)
    # Admin is org-wide; avoids FC10 self-approval block on director create/submit.
    approve_entitlement(actor=admin, entitlement=pending_b)

    # Empty director for empty state: separate login not needed — use counsellor for unauthorized;
    # empty authorized uses finance after we also create empty-centre-only user.
    empty_fin = UserModel.objects.create_user(
        username="fcd_br_empty", password="pass", role=User.Role.FINANCE
    )
    return {
        "centre_a": centre_a,
        "centre_b": centre_b,
        "empty_fin": empty_fin,
        "counsellor": counsellor,
    }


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
        ent = reverse("faculty_compensation_entitlement_list")
        outstanding = reverse("faculty_compensation_outstanding_list")
        reports = reverse("faculty_compensation_reports")
        screens = [
            ("director_populated", dash, "fcd_br_dir"),
            ("admin_scoped", dash, "fcd_br_admin"),
            ("finance_scoped", dash, "fcd_br_fin"),
            ("manager_readonly", dash, "fcd_br_mgr"),
            ("counsellor_hidden", dash, "fcd_br_cou"),
            ("empty_authorized", dash, "fcd_br_empty"),
            ("unpaid_drill", f"{ent}?status=APPROVED&settlement_status=UNPAID", "fcd_br_dir"),
            (
                "partial_drill",
                f"{ent}?status=APPROVED&settlement_status=PARTIALLY_PAID",
                "fcd_br_dir",
            ),
            (
                "fully_drill",
                f"{ent}?status=APPROVED&settlement_status=FULLY_PAID",
                "fcd_br_dir",
            ),
            ("reversal_report", f"{reports}?report=reversals&period=THIS_MONTH", "fcd_br_dir"),
            ("multi_centre_dir", dash, "fcd_br_dir"),
            ("outstanding_nav", outstanding, "fcd_br_dir"),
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
                            "scrollWidth": metrics["doc"],
                            "innerWidth": metrics["win"],
                            "overflow": overflow,
                            "console_errors": len(errors),
                            "screenshot": str(shot.relative_to(HERE)),
                        }
                    )
                    _log(f"{name} {width} {'OVERFLOW' if overflow else 'ok'}")
                    context.close()
            browser.close()
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        summary = {
            "total": total,
            "overflows": overflows,
            "console_errors": console_errors,
            "combinations": results,
        }
        (HERE / "browser-summary.json").write_text(
            json.dumps(
                {
                    "total": total,
                    "overflows": overflows,
                    "console_errors": console_errors,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (HERE / "browser-results.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        if overflows or console_errors or total != 84:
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
