"""Seven-width Playwright browser verification for P017-B3.5 workspace (synthetic)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VER = Path(__file__).resolve().parent
SHOTS = VER / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(VER))

HOST = "127.0.0.1"
PORT = int(os.environ.get("B35_PREVIEW_PORT", "8795"))
BASE = f"http://{HOST}:{PORT}"
WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PREVIEW_PASSWORD = "B35Preview!"
PREFIX = "b35"


def _wait_ready(url: str, timeout: float = 60.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.4)
    raise RuntimeError(f"Preview server not ready: {url}")


def _overflow_js() -> str:
    return """
    () => {
      const el = document.documentElement;
      return el.scrollWidth > el.clientWidth + 1;
    }
    """


def _login(page, username: str) -> None:
    page.goto(f"{BASE}/accounts/login/", wait_until="networkidle")
    page.fill('input[name="username"]', username)
    page.fill('input[name="password"]', PREVIEW_PASSWORD)
    page.click('button[type="submit"]')
    page.wait_for_load_state("networkidle")


def capture_set(page, slug: str, path: str) -> list[dict]:
    rows = []
    for w in WIDTHS:
        page.set_viewport_size({"width": w, "height": 900})
        page.goto(f"{BASE}{path}", wait_until="networkidle")
        name = f"{PREFIX}-{slug}-{w}.png"
        out = SHOTS / name
        page.screenshot(path=str(out), full_page=True)
        page_width = page.evaluate("() => document.documentElement.clientWidth")
        overflow = page.evaluate(_overflow_js())
        rows.append(
            {
                "width": w,
                "page_width": page_width,
                "path": f"screenshots/{name}",
                "overflow": bool(overflow),
            }
        )
    return rows


def run_playwright(seed: dict) -> dict:
    from playwright.sync_api import sync_playwright

    fus = seed["follow_ups"]
    reviews = seed["reopen_reviews"]
    console_errors: list[str] = []
    pages_out = []
    overflow_failures = 0
    workflow = []

    screenshot_pages = [
        ("b35_admin", "outstanding", "/finance/fee-dues/?tab=outstanding"),
        ("b35_admin", "installments-all", "/finance/fee-dues/?tab=installments"),
        (
            "b35_admin",
            "installments-review",
            "/finance/fee-dues/?tab=installments&due_category=review",
        ),
        ("b35_admin", "followups-active", "/finance/fee-dues/?tab=followups&fu_class=active"),
        (
            "b35_admin",
            "followups-overdue",
            "/finance/fee-dues/?tab=followups&fu_class=overdue",
        ),
        (
            "b35_admin",
            "followups-due-today",
            "/finance/fee-dues/?tab=followups&fu_class=due_today",
        ),
        (
            "b35_admin",
            "followups-upcoming",
            "/finance/fee-dues/?tab=followups&fu_class=upcoming",
        ),
        (
            "b35_admin",
            "followups-missed",
            "/finance/fee-dues/?tab=followups&fu_class=missed_promises",
        ),
        (
            "b35_admin",
            "followups-closed",
            "/finance/fee-dues/?tab=followups&fu_class=closed",
        ),
        (
            "b35_cou",
            "followups-my",
            "/finance/fee-dues/?tab=followups&my_followups=1",
        ),
        (
            "b35_admin",
            "closure-pending",
            "/finance/fee-dues/?tab=closure_requests&closure_status=PENDING",
        ),
        (
            "b35_admin",
            "closure-historical",
            "/finance/fee-dues/?tab=closure_requests&closure_status=WITHDRAWN",
        ),
        (
            "b35_admin",
            "reopened-pending",
            "/finance/fee-dues/?tab=reopened_reviews&reopen_status=PENDING",
        ),
        (
            "b35_admin",
            "reopened-resolved",
            "/finance/fee-dues/?tab=reopened_reviews&reopen_status=RESOLVED",
        ),
        (
            "b35_admin",
            "empty-filtered",
            "/finance/fee-dues/?tab=followups&q=ZZZ-NO-MATCH-B35",
        ),
        (
            "b35_admin",
            "followup-detail",
            f"/finance/fee-followups/{fus['overdue']}/",
        ),
    ]

    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = "preview_settings"
    env["PYTHONPATH"] = os.pathsep.join(
        [str(VER), str(ROOT), env.get("PYTHONPATH", "")]
    )
    server = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"{HOST}:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_ready(f"{BASE}/accounts/login/")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for username, slug, path in screenshot_pages:
                context = browser.new_context()
                page = context.new_page()
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text)
                    if msg.type == "error"
                    else None,
                )
                _login(page, username)
                shots = capture_set(page, slug, path)
                for row in shots:
                    if row["overflow"]:
                        overflow_failures += 1
                pages_out.append(
                    {"slug": slug, "path": path, "actor": username, "widths": shots}
                )
                context.close()

            # Narrow-width interaction scenario F
            context = browser.new_context()
            page = context.new_page()
            page.set_viewport_size({"width": 375, "height": 812})
            _login(page, "b35_cou")
            for tab_path in (
                "/finance/fee-dues/?tab=outstanding",
                "/finance/fee-dues/?tab=installments",
                "/finance/fee-dues/?tab=followups",
                "/finance/fee-dues/?tab=closure_requests",
                "/finance/fee-dues/?tab=reopened_reviews",
            ):
                page.goto(f"{BASE}{tab_path}", wait_until="networkidle")
                workflow.append(
                    {
                        "step": f"nav-{tab_path.split('tab=')[-1]}",
                        "ok": page.locator(".ojas-workspace-tablist .active").count()
                        > 0,
                        "overflow": page.evaluate(_overflow_js()),
                    }
                )
            page.goto(
                f"{BASE}/finance/fee-dues/?tab=followups&fu_class=overdue",
                wait_until="networkidle",
            )
            detail_link = page.locator(
                f'a[href*="/finance/fee-followups/{fus["overdue"]}/"]'
            ).first
            detail_ok = False
            if detail_link.count():
                detail_link.click()
                page.wait_for_load_state("networkidle")
                detail_ok = f"/fee-followups/{fus['overdue']}/" in page.url
            workflow.append({"step": "open-followup-detail", "ok": detail_ok})
            page.goto(
                f"{BASE}/finance/fee-followups/{fus['overdue']}/interactions/record/",
                wait_until="networkidle",
            )
            workflow.append(
                {
                    "step": "interaction-form",
                    "ok": page.locator("form").count() > 0,
                }
            )
            page.goto(
                f"{BASE}/finance/fee-dues/?tab=closure_requests",
                wait_until="networkidle",
            )
            workflow.append(
                {
                    "step": "closure-tab-mobile",
                    "ok": "Closure" in page.content(),
                    "overflow": page.evaluate(_overflow_js()),
                }
            )
            if reviews.get("pending"):
                page.goto(
                    f"{BASE}/finance/fee-followup-reopen-reviews/{reviews['pending']}/",
                    wait_until="networkidle",
                )
                workflow.append(
                    {
                        "step": "reopen-detail",
                        "ok": page.locator("h1, h2, .ojas-page-title").count() > 0,
                    }
                )
            context.close()
            browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()

    return {
        "widths": WIDTHS,
        "screen_states": len(screenshot_pages),
        "combinations": len(screenshot_pages) * len(WIDTHS),
        "overflow_failures": overflow_failures,
        "console_errors": console_errors,
        "pages": pages_out,
        "workflow": workflow,
        "follow_up_detail_pk": fus["overdue"],
    }


def main() -> None:
    from preview_settings import PREVIEW_DB

    if PREVIEW_DB.exists():
        try:
            PREVIEW_DB.unlink()
        except OSError:
            pass
    PREVIEW_DB.parent.mkdir(parents=True, exist_ok=True)

    os.environ["DJANGO_SETTINGS_MODULE"] = "preview_settings"
    # Fresh import path for seed under preview settings.
    import importlib

    seed_mod = importlib.import_module("_seed_b35_preview")
    importlib.reload(seed_mod)
    seed = seed_mod.main()
    results = run_playwright(seed)
    results["seed_users"] = seed["users"]
    results["settings"] = "docs/verification/p017-b3-5/preview_settings.py"
    out = VER / "browser-results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps({"wrote": str(out), "overflow_failures": results["overflow_failures"], "combinations": results["combinations"]}, indent=2))

    # Cleanup preview DB after capture
    try:
        if PREVIEW_DB.exists():
            PREVIEW_DB.unlink()
    except OSError:
        pass


if __name__ == "__main__":
    main()
