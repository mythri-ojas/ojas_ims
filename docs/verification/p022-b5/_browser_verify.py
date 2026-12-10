"""P022-B5 representative browser verification."""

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
sys.path.insert(0, str(ROOT))

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.uat"
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / '.uat' / 'uat_db.sqlite3').as_posix()}"
os.environ["DJANGO_ALLOWED_HOSTS"] = "127.0.0.1,localhost,testserver"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.urls import reverse

from apps.admissions.models import Admission
from apps.finance.models import Expense

WIDTHS = [375, 768, 1440]
PORT = 8835
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _pwd(username: str) -> str:
    from django.conf import settings

    for line in Path(settings.UAT_CREDENTIALS_PATH).read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{username}="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError(username)


def _unlabeled(page) -> int:
    return page.evaluate(
        """() => {
            const fields = [...document.querySelectorAll('input, select, textarea')].filter((el) => {
                if (el.type === 'hidden' || el.type === 'submit' || el.type === 'button') return false;
                if (el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')) return false;
                if (el.id && document.querySelector(`label[for="${el.id}"]`)) return false;
                if (el.closest('label')) return false;
                return true;
            });
            return fields.length;
        }"""
    )


def main() -> int:
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    from django.conf import settings

    if not Path(settings.DATABASES["default"]["NAME"]).exists():
        raise SystemExit("UAT DB missing — run seed_uat_synthetic first")

    admission = Admission.objects.order_by("pk").first()
    expense = Expense.objects.order_by("pk").first()
    if admission is None or expense is None:
        raise SystemExit("Synthetic admission or expense missing")

    dir_pwd = _pwd("uat_director")
    screens = [
        ("01_login", reverse("login"), False),
        ("02_dashboard", reverse("dashboard"), True),
        ("03_enquiries", reverse("enquiry_list"), True),
        ("04_admission", reverse("admission_detail", kwargs={"pk": admission.pk}), True),
        ("05_payment", reverse("collect_payment", kwargs={"admission_pk": admission.pk}), True),
        ("06_dues", reverse("fee_dues_list"), True),
        ("07_expense", reverse("expense_detail", kwargs={"pk": expense.pk}), True),
        ("08_faculty", reverse("faculty_compensation_agreement_list"), True),
        ("09_reports", reverse("unified_finance_reports"), True),
    ]

    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env={**os.environ},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2.5)
    overflows = console_errors = failed_requests = total = 0
    results = []
    statuses = []
    sidebar = {}
    accessibility = []
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for name, path, needs_login in screens:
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
                        lambda resp: failed.append({"url": resp.url, "status": resp.status})
                        if resp.status >= 400
                        and resp.request.resource_type in {"document", "xhr", "fetch"}
                        else None,
                    )
                    if needs_login:
                        page.goto(f"http://127.0.0.1:{PORT}{reverse('login')}")
                        page.fill('input[name="username"]', "uat_director")
                        page.fill('input[name="password"]', dir_pwd)
                        page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                        page.wait_for_load_state("networkidle")
                    response = page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("networkidle")
                    status = response.status if response is not None else 0
                    statuses.append({"screen": name, "width": width, "status": status})
                    overflow = page.evaluate(
                        "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
                    )
                    body = page.inner_text("body")
                    readable = len(body.strip()) > 20
                    unlabeled = _unlabeled(page)
                    logo = page.locator("[data-ojas-brand-logo], img[alt*='Mythri']").count()
                    if overflow:
                        overflows += 1
                    if errors:
                        console_errors += 1
                    if failed or status >= 400:
                        failed_requests += 1
                    if name == "02_dashboard" and width == 375:
                        toggle = page.locator("#sidebarToggle")
                        opened = False
                        closed = False
                        if toggle.count():
                            toggle.click()
                            page.wait_for_timeout(400)
                            opened = page.locator("#appSidebar").evaluate(
                                "(el) => el.classList.contains('show') || getComputedStyle(el).visibility !== 'hidden'"
                            )
                            closer = page.locator(".app-sidebar-close")
                            if closer.count():
                                closer.click()
                                page.wait_for_timeout(400)
                                closed = not page.locator("#appSidebar").evaluate(
                                    "(el) => el.classList.contains('show')"
                                )
                        sidebar = {"opened": bool(opened), "closed": bool(closed)}
                    page.screenshot(path=str(SHOTS / f"{name}_{width}.png"), full_page=False)
                    results.append(
                        {
                            "screen": name,
                            "width": width,
                            "status": status,
                            "overflow": bool(overflow),
                            "console_errors": len(errors),
                            "failed_requests": len(failed),
                            "readable": bool(readable),
                            "unlabeled_fields": unlabeled,
                            "logo_count": logo,
                            "failed_detail": failed[:5],
                        }
                    )
                    accessibility.append(
                        {"screen": name, "width": width, "unlabeled_fields": unlabeled}
                    )
                    _log(
                        f"{name}@{width}: status={status} overflow={overflow} console={len(errors)} failed={len(failed)} unlabeled={unlabeled} logo={logo}"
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
        "screens": len({r["screen"] for r in results}),
        "overflows": overflows,
        "console_error_screens": console_errors,
        "failed_request_screens": failed_requests,
        "unreadable": [r for r in results if not r["readable"]],
        "non_200": [s for s in statuses if s["status"] != 200],
        "sidebar": sidebar,
        "unlabeled": [a for a in accessibility if a["unlabeled_fields"]],
        "results": results,
    }
    (HERE / "browser-results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _log(
        f"SUMMARY total={total} screens={summary['screens']} overflows={overflows} console={console_errors} failed={failed_requests} sidebar={sidebar}"
    )
    return 1 if overflows or console_errors or failed_requests or summary["non_200"] or summary["unreadable"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
