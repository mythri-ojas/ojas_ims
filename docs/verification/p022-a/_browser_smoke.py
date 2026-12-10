"""P022-A representative browser smoke: 7 screens × 7 widths = 49 combinations."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
os.chdir(ROOT)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.uat"
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / '.uat' / 'uat_db.sqlite3').as_posix()}"
os.environ["DJANGO_ALLOWED_HOSTS"] = "127.0.0.1,localhost,testserver"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.conf import settings
from django.urls import reverse

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8830
RUN_LOG = HERE / "browser-run.txt"
EXPECTED = 49


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _load_password(username: str) -> str:
    path = Path(settings.UAT_CREDENTIALS_PATH)
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{username}="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError(f"Password for {username} not found in credentials file")


def main() -> int:
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    if not Path(settings.DATABASES["default"]["NAME"]).exists():
        raise SystemExit("UAT database missing; migrate and seed first.")

    director_pwd = _load_password("uat_director")
    counsellor_pwd = _load_password("uat_counsellor")
    finance_pwd = _load_password("uat_finance")

    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env={**os.environ},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2.5)
    overflows = 0
    console_errors = 0
    failed_requests = 0
    total = 0
    results = []
    try:
        from playwright.sync_api import sync_playwright

        screens = [
            ("01_login", reverse("login"), None, None),
            ("02_director_dashboard", reverse("dashboard"), "uat_director", director_pwd),
            ("03_counsellor_enquiries", reverse("enquiry_list"), "uat_counsellor", counsellor_pwd),
            ("04_admission_list", reverse("admission_list"), "uat_director", director_pwd),
            ("05_expense_list", reverse("expense_list"), "uat_finance", finance_pwd),
            (
                "06_faculty_compensation",
                reverse("faculty_compensation_entitlement_list"),
                "uat_finance",
                finance_pwd,
            ),
            (
                "07_unified_finance",
                reverse("unified_finance_reports"),
                "uat_director",
                director_pwd,
            ),
        ]
        assert len(screens) == 7
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for name, path, username, password in screens:
                for width in WIDTHS:
                    total += 1
                    context = browser.new_context(viewport={"width": width, "height": 900})
                    page = context.new_page()
                    errors = []
                    failed = []
                    page.on(
                        "console",
                        lambda msg: errors.append(msg.text) if msg.type == "error" else None,
                    )
                    page.on(
                        "response",
                        lambda resp: failed.append(resp.url)
                        if resp.status >= 400 and resp.request.resource_type in {"document", "xhr", "fetch"}
                        else None,
                    )
                    if username and password:
                        page.goto(f"http://127.0.0.1:{PORT}{reverse('login')}")
                        page.fill('input[name="username"]', username)
                        page.fill('input[name="password"]', password)
                        page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                        page.wait_for_load_state("networkidle")
                    page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("networkidle")
                    overflow = page.evaluate(
                        """() => {
                          const doc = document.documentElement;
                          return doc.scrollWidth > doc.clientWidth + 1;
                        }"""
                    )
                    if overflow:
                        overflows += 1
                    if errors:
                        console_errors += 1
                    if failed:
                        failed_requests += 1
                    shot = SHOTS / f"{name}_{width}.png"
                    page.screenshot(path=str(shot), full_page=False)
                    row = {
                        "screen": name,
                        "width": width,
                        "overflow": bool(overflow),
                        "console_errors": len(errors),
                        "failed_requests": len(failed),
                    }
                    results.append(row)
                    _log(
                        f"{name}@{width}: overflow={overflow} console={len(errors)} failed={len(failed)}"
                    )
                    context.close()
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    summary = {
        "total": total,
        "expected": EXPECTED,
        "overflows": overflows,
        "console_error_screens": console_errors,
        "failed_request_screens": failed_requests,
        "results": results,
    }
    (HERE / "browser-results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _log(
        f"SUMMARY total={total}/{EXPECTED} overflows={overflows} "
        f"console={console_errors} failed={failed_requests}"
    )
    if total != EXPECTED or overflows or console_errors or failed_requests:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
