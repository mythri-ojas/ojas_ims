"""P022-BA compact isolated UAT smoke verification."""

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

import django

django.setup()

from django.urls import reverse

from apps.admissions.models import Admission

PORT = 8836


def _pwd(username: str) -> str:
    from django.conf import settings

    for line in Path(settings.UAT_CREDENTIALS_PATH).read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{username}="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError(username)


def main() -> int:
    from django.conf import settings

    if not Path(settings.DATABASES["default"]["NAME"]).exists():
        raise SystemExit("UAT DB missing")

    admission = Admission.objects.order_by("pk").first()
    screens = [
        ("dashboard", reverse("dashboard")),
        ("enquiries", reverse("enquiry_list")),
        ("admissions", reverse("admission_list")),
        ("payment", reverse("collect_payment", kwargs={"admission_pk": admission.pk})),
        ("dues", reverse("fee_dues_list")),
        ("expenses", reverse("expense_list")),
        ("faculty", reverse("faculty_compensation_agreement_list")),
        ("reports", reverse("unified_finance_reports")),
    ]
    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env={**os.environ},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2.5)
    results = []
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for width in (375, 1440):
                context = browser.new_context(viewport={"width": width, "height": 900})
                page = context.new_page()
                login = page.goto(f"http://127.0.0.1:{PORT}{reverse('login')}")
                results.append({"step": "startup_login_page", "width": width, "status": login.status if login else 0})
                page.fill('input[name="username"]', "uat_director")
                page.fill('input[name="password"]', _pwd("uat_director"))
                page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                page.wait_for_load_state("networkidle")
                results.append(
                    {
                        "step": "authorized_login",
                        "width": width,
                        "status": 200 if "/accounts/login/" not in page.url else 401,
                        "url": page.url,
                    }
                )
                for name, path in screens:
                    response = page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("networkidle")
                    overflow = page.evaluate(
                        "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
                    )
                    wrapped = page.evaluate(
                        """() => [...document.querySelectorAll('.ojas-kpi-value')].some((el) => {
                            const style = getComputedStyle(el);
                            return style.whiteSpace !== 'nowrap';
                        })"""
                    )
                    clipped = page.evaluate(
                        """() => [...document.querySelectorAll('.ojas-kpi-value')].some((el) => el.scrollWidth > el.clientWidth + 2)"""
                    )
                    status = response.status if response is not None else 0
                    results.append(
                        {
                            "step": name,
                            "width": width,
                            "status": status,
                            "overflow": bool(overflow),
                            "kpi_wrap_allowed": bool(wrapped),
                            "kpi_clipped": bool(clipped),
                        }
                    )
                    if name in {"dues", "reports", "dashboard"}:
                        page.screenshot(path=str(SHOTS / f"{name}_{width}.png"), full_page=False)
                page.locator("#userMenuButton").click()
                page.locator("form.app-logout-form button[type='submit']").click()
                page.wait_for_load_state("networkidle")
                results.append(
                    {
                        "step": "logout",
                        "width": width,
                        "status": 200 if "/accounts/login/" in page.url else page.url,
                    }
                )
                context.close()

            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{PORT}{reverse('login')}")
            page.fill('input[name="username"]', "uat_counsellor")
            page.fill('input[name="password"]', _pwd("uat_counsellor"))
            page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
            page.wait_for_load_state("networkidle")
            denied = page.goto(f"http://127.0.0.1:{PORT}{reverse('expense_list')}")
            results.append(
                {
                    "step": "unauthorized_expense_access",
                    "width": 1440,
                    "status": denied.status if denied is not None else 0,
                }
            )
            context.close()
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    failures = []
    for row in results:
        if row["step"] == "unauthorized_expense_access":
            if row["status"] not in {403, 404}:
                failures.append(row)
            continue
        if row["step"] == "logout":
            if row["status"] != 200:
                failures.append(row)
            continue
        if row.get("status") != 200 or row.get("overflow") or row.get("kpi_wrap_allowed") or row.get("kpi_clipped"):
            failures.append(row)
    summary = {"results": results, "failures": failures, "passed": not failures}
    (HERE / "smoke-results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"passed": summary["passed"], "count": len(results), "failures": failures}, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
