"""P021-B3/B3A browser: 20 configs × 7 widths = 140 combinations."""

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
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8823
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="b3_br_dir", password="pass12345", role=User.Role.DIRECTOR, is_staff=True
    )
    UserModel.objects.create_user(
        username="b3_br_adm", password="pass12345", role=User.Role.ADMIN, is_staff=True
    )
    mgr = UserModel.objects.create_user(
        username="b3_br_mgr", password="pass12345", role=User.Role.MANAGER, is_staff=True
    )
    fin = UserModel.objects.create_user(
        username="b3_br_fin", password="pass12345", role=User.Role.FINANCE, is_staff=True
    )
    UserModel.objects.create_user(
        username="b3_br_cou", password="pass12345", role=User.Role.COUNSELLOR, is_staff=False
    )
    UserModel.objects.create_user(
        username="b3_br_nom", password="pass12345", role=User.Role.MANAGER, is_staff=True
    )
    centre_a = create_centre(actor=director, code="BR3A", name="Browser Centre A")
    centre_b = create_centre(actor=director, code="BR3B", name="Browser Centre B")
    assign_user_to_centre(actor=director, user=mgr, centre=centre_a, make_default=True)
    assign_user_to_centre(actor=director, user=fin, centre=centre_a, make_default=True)
    assign_user_to_centre(actor=director, user=fin, centre=centre_b, make_default=False)
    return centre_a, centre_b


def main():
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    centre_a, _centre_b = seed()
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
        select = reverse("centre_select")
        expenses = reverse("expense_list")
        recurring = reverse("recurring_expense_list")
        fc = reverse("faculty_compensation_entitlement_list")
        reports = reverse("unified_finance_reports")
        screens = [
            ("01_org_wide_dash", f"{dash}?uf_centre=all", "b3_br_dir", "pass12345"),
            ("02_centre_a_dash", f"{dash}?uf_centre={centre_a.pk}", "b3_br_mgr", "pass12345"),
            ("03_centre_b_denied_dash", f"{dash}?uf_centre=999999", "b3_br_mgr", "pass12345"),
            ("04_all_auth_dash", f"{dash}?uf_centre=all", "b3_br_fin", "pass12345"),
            ("05_nomem_dash", dash, "b3_br_nom", "pass12345"),
            ("06_centre_select", select, "b3_br_mgr", "pass12345"),
            ("07_select_denied", select, "b3_br_nom", "pass12345"),
            ("08_dir_select", select, "b3_br_dir", "pass12345"),
            ("09_cou_select_denied", select, "b3_br_cou", "pass12345"),
            ("10_expense_register", expenses, "b3_br_mgr", "pass12345"),
            ("11_recurring_register", recurring, "b3_br_fin", "pass12345"),
            ("12_faculty_register", fc, "b3_br_fin", "pass12345"),
            ("13_fin_reports", reports, "b3_br_dir", "pass12345"),
            ("14_centre_compare", f"{reports}?report=centre_comparison", "b3_br_dir", "pass12345"),
            ("15_restricted_domain", expenses, "b3_br_cou", "pass12345"),
            ("16_student_unavail", f"{dash}?uf_centre={centre_a.pk}", "b3_br_dir", "pass12345"),
            ("17_exact_drill", f"{reports}?report=expense_activity&centre={centre_a.pk}", "b3_br_dir", "pass12345"),
            ("18_mobile_nav_mgr", dash, "b3_br_mgr", "pass12345"),
            ("19_empty_fin", f"{dash}?uf_centre=all", "b3_br_adm", "pass12345"),
            ("20_search_expenses", f"{expenses}?q=none", "b3_br_fin", "pass12345"),
        ]
        assert len(screens) == 20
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
                    deny = "denied" in name or "restricted" in name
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
            "expected": 140,
        }
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(json.dumps(summary) + "\n", encoding="utf-8")
        (HERE / "browser-results.json").write_text(
            json.dumps({**summary, "combinations": results}, indent=2), encoding="utf-8"
        )
        if overflows or console_errors or total != 140:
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
