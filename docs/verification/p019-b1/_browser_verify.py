"""P019-B1 browser: 12 screens × 7 widths = 84 combinations."""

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

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8801
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="fca_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    finance = UserModel.objects.create_user(
        username="fca_br_fin", password="pass", role=User.Role.FINANCE
    )
    counsellor = UserModel.objects.create_user(
        username="fca_br_cou", password="pass", role=User.Role.COUNSELLOR
    )
    centre = create_centre(actor=director, code="FBR", name="FCA Browser Centre")
    assign_user_to_centre(actor=director, user=finance, centre=centre, make_default=True)
    course, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    if not course.course_code:
        course.course_code = "SE"
        course.save(update_fields=["course_code"])
    course2, _ = Course.objects.get_or_create(
        name="Python", defaults={"course_code": "PY", "is_active": True}
    )
    faculty = Faculty.objects.create(name="Browser Faculty", mobile="9000333001", is_active=True)
    faculty.courses.add(course, course2)
    draft = create_agreement(
        actor=director,
        faculty=faculty,
        centre=centre,
        course=course,
        scheme="FIXED",
        fixed_amount="10000",
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 12, 31),
    )
    active = create_agreement(
        actor=director,
        faculty=faculty,
        centre=centre,
        course=course2,
        scheme="PERCENT_COLLECTIONS",
        percent_rate="40",
        effective_from=date(2026, 1, 1),
    )
    activate_agreement(actor=director, agreement=active)
    return {
        "director": director,
        "finance": finance,
        "counsellor": counsellor,
        "draft": draft,
        "active": active,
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
            ("register", reverse("faculty_compensation_agreement_list"), "fca_br_dir"),
            ("empty_filtered", reverse("faculty_compensation_agreement_list") + "?q=zzz-none", "fca_br_dir"),
            ("search_filters", reverse("faculty_compensation_agreement_list") + "?scheme=FIXED", "fca_br_dir"),
            ("create", reverse("faculty_compensation_agreement_create"), "fca_br_dir"),
            ("fixed_form", reverse("faculty_compensation_agreement_create"), "fca_br_dir"),
            ("percent_form", reverse("faculty_compensation_agreement_create"), "fca_br_dir"),
            ("validation", reverse("faculty_compensation_agreement_create"), "fca_br_dir"),
            ("detail", reverse("faculty_compensation_agreement_detail", args=[data["active"].pk]), "fca_br_dir"),
            ("revise", reverse("faculty_compensation_agreement_revise", args=[data["draft"].pk]), "fca_br_dir"),
            ("history", reverse("faculty_compensation_agreement_detail", args=[data["active"].pk]), "fca_br_dir"),
            ("lifecycle", reverse("faculty_compensation_agreement_detail", args=[data["draft"].pk]), "fca_br_dir"),
            ("readonly", reverse("faculty_compensation_agreement_list"), "fca_br_fin"),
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
                    if name == "fixed_form":
                        page.select_option("#id_fca_scheme", "FIXED")
                    if name == "percent_form":
                        page.select_option("#id_fca_scheme", "PERCENT_COLLECTIONS")
                    if name == "validation":
                        page.select_option("#id_fca_scheme", "FIXED")
                        page.fill("#id_fixed_amount", "0")
                        page.click("#facultyCompensationForm button.btn-primary")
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
        if overflows or console_errors or total != 84:
            raise SystemExit(1)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        if DB.exists():
            try:
                DB.unlink()
            except OSError:
                pass
        _log("cleanup_ok")


if __name__ == "__main__":
    main()
