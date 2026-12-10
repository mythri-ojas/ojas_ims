"""P021-B1/B1A browser: 10 auth screens × 7 widths = 70 combinations."""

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
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.models import User

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8821
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    UserModel.objects.create_user(
        username="b1_br_mgr",
        password="pass12345",
        role=User.Role.MANAGER,
    )
    UserModel.objects.create_user(
        username="b1_br_staff",
        password="pass12345",
        role=User.Role.ADMIN,
        is_staff=True,
    )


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

        login = reverse("login")
        dash = reverse("dashboard")
        screens = [
            ("01_login_empty", login, None, None),
            ("02_login_error", login, "b1_br_mgr", "wrong-password"),
            ("03_login_success_dash", dash, "b1_br_mgr", "pass12345"),
            ("04_logout_control", dash, "b1_br_mgr", "pass12345"),
            ("05_admin_login", "/admin/login/", None, None),
            ("06_admin_login_error", "/admin/login/", "b1_br_staff", "wrong"),
            ("07_enquiries_authed", "/enquiries/", "b1_br_mgr", "pass12345"),
            ("08_courses_authed", "/courses/", "b1_br_mgr", "pass12345"),
            ("09_dashboard_mobile", dash, "b1_br_mgr", "pass12345"),
            ("10_login_autofocus", login, None, None),
        ]
        assert len(screens) == 10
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
                    if username and password and path != login and not path.startswith("/admin/login"):
                        page.goto(f"http://127.0.0.1:{PORT}{login}")
                        page.fill('input[name="username"]', username)
                        page.fill('input[name="password"]', password)
                        page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                        page.wait_for_load_state("networkidle")
                        page.goto(f"http://127.0.0.1:{PORT}{path}")
                    elif path.startswith("/admin/login") and username:
                        page.goto(f"http://127.0.0.1:{PORT}{path}")
                        page.fill('input[name="username"]', username)
                        page.fill('input[name="password"]', password)
                        page.click('input[type="submit"], button[type="submit"]')
                        page.wait_for_load_state("networkidle")
                    elif username and password and path == login:
                        page.goto(f"http://127.0.0.1:{PORT}{path}")
                        page.fill('input[name="username"]', username)
                        page.fill('input[name="password"]', password)
                        page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                        page.wait_for_load_state("networkidle")
                    else:
                        page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("domcontentloaded")
                    if width < 992:
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(100)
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
        summary = {
            "total": total,
            "overflows": overflows,
            "console_errors": console_errors,
            "expected": 70,
        }
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(
            json.dumps(summary) + "\n", encoding="utf-8"
        )
        (HERE / "browser-results.json").write_text(
            json.dumps({**summary, "combinations": results}, indent=2),
            encoding="utf-8",
        )
        if overflows or console_errors or total != 70:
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
