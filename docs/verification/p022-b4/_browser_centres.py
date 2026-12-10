"""Centre comparison with an explicit authorized Centre selection."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.uat"
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / '.uat' / 'uat_db.sqlite3').as_posix()}"
os.environ["DJANGO_ALLOWED_HOSTS"] = "127.0.0.1,localhost,testserver"

import django

django.setup()

from django.urls import reverse

PORT = 8835


def _pwd() -> str:
    from django.conf import settings

    for line in Path(settings.UAT_CREDENTIALS_PATH).read_text(encoding="utf-8").splitlines():
        if line.startswith("uat_director="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("uat_director")


def main() -> int:
    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env={**os.environ},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2.5)
    result = {}
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            errors = []
            failed = []
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.on(
                "response",
                lambda resp: failed.append({"url": resp.url, "status": resp.status})
                if resp.status >= 400 and resp.request.resource_type in {"document", "xhr", "fetch"}
                else None,
            )
            page.goto(f"http://127.0.0.1:{PORT}{reverse('login')}")
            page.fill('input[name="username"]', "uat_director")
            page.fill('input[name="password"]', _pwd())
            page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
            page.wait_for_load_state("networkidle")
            url = f"http://127.0.0.1:{PORT}{reverse('unified_finance_reports')}?report=centres&centre=1"
            response = page.goto(url)
            page.wait_for_load_state("networkidle")
            body = page.inner_text("body")
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
            )
            page.screenshot(path=str(HERE / "screenshots" / "06_centres_selected_1440.png"), full_page=False)
            result = {
                "status": response.status if response else 0,
                "overflow": bool(overflow),
                "console_errors": len(errors),
                "failed_requests": len(failed),
                "mentions_centre": "UAT Centre A" in body or "Centre" in body,
                "prompt_only": "Select a Centre" in body and "UAT Centre A" not in body,
                "excerpt": body[body.find("Centre comparison") : body.find("Centre comparison") + 400]
                if "Centre comparison" in body
                else body[:400],
            }
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    (HERE / "browser-centres-selected.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result.get("status") == 200 and not result.get("overflow") and result.get("console_errors") == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
