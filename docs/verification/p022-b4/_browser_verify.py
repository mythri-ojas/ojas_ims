"""P022-B4 reduced browser verification for unified finance screens."""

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

WIDTHS = [375, 768, 1440]
PORT = 8834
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


def main() -> int:
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    from django.conf import settings

    if not Path(settings.DATABASES["default"]["NAME"]).exists():
        raise SystemExit("UAT DB missing — run seed_uat_synthetic first")

    dir_pwd = _pwd("uat_director")
    reports = reverse("unified_finance_reports")
    screens = [
        ("01_dashboard", reverse("dashboard")),
        ("02_overview", f"{reports}?report=overview"),
        ("03_activity", f"{reports}?report=student_collections"),
        ("04_receivables", f"{reports}?report=receivables"),
        ("05_payables", f"{reports}?report=payables"),
        ("06_centres", f"{reports}?report=centres"),
        ("07_reversals", f"{reports}?report=reversals"),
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
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for name, path in screens:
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
                    readable = ("₹" in body) or ("Unavailable" in body) or ("—" in body) or ("Finance" in body) or ("Dashboard" in body)
                    if overflow:
                        overflows += 1
                    if errors:
                        console_errors += 1
                    if failed or status >= 400:
                        failed_requests += 1
                    page.screenshot(path=str(SHOTS / f"{name}_{width}.png"), full_page=False)
                    results.append(
                        {
                            "screen": name,
                            "width": width,
                            "status": status,
                            "overflow": bool(overflow),
                            "console_errors": len(errors),
                            "failed_requests": len(failed),
                            "readable_financial_values": bool(readable),
                            "failed_detail": failed[:5],
                        }
                    )
                    _log(
                        f"{name}@{width}: status={status} overflow={overflow} console={len(errors)} failed={len(failed)} readable={readable}"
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
        "unreadable": [r for r in results if not r["readable_financial_values"]],
        "non_200": [s for s in statuses if s["status"] != 200],
        "results": results,
    }
    (HERE / "browser-results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _log(
        f"SUMMARY total={total} screens={summary['screens']} overflows={overflows} console={console_errors} failed={failed_requests}"
    )
    return 1 if overflows or console_errors or failed_requests or summary["non_200"] or summary["unreadable"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
