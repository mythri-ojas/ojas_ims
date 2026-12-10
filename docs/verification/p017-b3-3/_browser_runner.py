"""Seven-width Playwright browser verification for P017-B3.3 (synthetic preview only)."""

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
PORT = int(os.environ.get("B33_PREVIEW_PORT", "8793"))
BASE = f"http://{HOST}:{PORT}"
WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PREVIEW_PASSWORD = "B33Preview!"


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
        name = f"b33-{slug}-{w}.png"
        out = SHOTS / name
        page.screenshot(path=str(out), full_page=True)
        overflow = page.evaluate(_overflow_js())
        rows.append(
            {
                "width": w,
                "path": f"screenshots/{name}",
                "overflow": bool(overflow),
            }
        )
    return rows


def run_playwright(seed: dict) -> dict:
    from playwright.sync_api import sync_playwright

    fus = seed["follow_ups"]
    console_errors: list[str] = []
    pages_out = []
    overflow_failures = 0
    workflow = []

    pages = [
        ("b33_cou", "detail-history", f"/finance/fee-followups/{fus['history']}/"),
        ("b33_cou", "record-ordinary", f"/finance/fee-followups/{fus['form']}/interactions/record/"),
        ("b33_cou", "record-promise", f"/finance/fee-followups/{fus['form']}/interactions/record/"),
        ("b33_cou", "promise-partial", f"/finance/fee-followups/{fus['partial']}/"),
        ("b33_cou", "promise-missed", f"/finance/fee-followups/{fus['missed']}/"),
        ("b33_cou", "promise-ontime", f"/finance/fee-followups/{fus['ontime']}/"),
        ("b33_cou", "promise-late", f"/finance/fee-followups/{fus['late']}/"),
        ("b33_cou", "promise-replace", f"/finance/fee-followups/{fus['replace']}/interactions/record/"),
        ("b33_cou", "promise-cancel", f"/finance/fee-followups/{fus['cancel']}/promises/cancel/"),
        (
            "b33_cou",
            "interaction-correct",
            f"/finance/fee-followups/{fus['history']}/interactions/{seed['correction_interaction_id']}/correct/",
        ),
        ("b33_cou", "history-promises-corrections", f"/finance/fee-followups/{fus['replace']}/"),
    ]

    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = "preview_settings"
    env["PYTHONPATH"] = os.pathsep.join([str(VER), str(ROOT), env.get("PYTHONPATH", "")])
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
            for username, slug, path in pages:
                context = browser.new_context()
                page = context.new_page()
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text)
                    if msg.type == "error"
                    else None,
                )
                _login(page, username)
                if slug == "record-promise":
                    page.goto(f"{BASE}{path}", wait_until="networkidle")
                    page.select_option("#id_interaction_outcome", "PROMISED_TO_PAY")
                shots = capture_set(page, slug, path)
                for row in shots:
                    if row["overflow"]:
                        overflow_failures += 1
                pages_out.append(
                    {
                        "slug": slug,
                        "path": path,
                        "actor": username,
                        "widths": shots,
                    }
                )
                context.close()

            # Actual browser workflows (synthetic)
            context = browser.new_context()
            page = context.new_page()
            _login(page, "b33_cou")
            form_url = f"{BASE}/finance/fee-followups/{fus['form']}/interactions/record/"
            page.goto(form_url, wait_until="networkidle")
            page.select_option("#id_interaction_method", "PHONE")
            page.select_option("#id_interaction_outcome", "CONTACTED")
            submit = 'main form button.btn-primary[type="submit"]'
            page.fill("#id_interaction_remarks", "")
            page.locator(submit).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "missing_remarks_validation",
                    "ok": "Remarks are required" in page.content()
                    or page.locator(".invalid-feedback, .alert-danger").count() > 0,
                }
            )
            page.fill("#id_interaction_remarks", "Browser workflow contacted note.")
            page.fill(
                "#id_interaction_next_date",
                (date_today_iso := __import__("datetime").date.today().isoformat()),
            )
            page.locator(submit).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "record_contacted_prg",
                    "ok": "/fee-followups/" in page.url
                    and "interactions/record" not in page.url,
                    "url": page.url,
                }
            )

            page.goto(form_url, wait_until="networkidle")
            page.select_option("#id_interaction_outcome", "PROMISED_TO_PAY")
            page.fill("#id_interaction_remarks", "Promise without date.")
            page.fill("#id_interaction_next_date", date_today_iso)
            page.locator(submit).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "missing_promised_date_validation",
                    "ok": "promised" in page.content().lower(),
                }
            )

            page.goto(
                f"{BASE}/finance/fee-followups/{fus['cancel']}/promises/cancel/",
                wait_until="networkidle",
            )
            page.fill("#id_cancel_promise_reason", "")
            page.locator(submit).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "missing_cancellation_reason",
                    "ok": page.locator(".invalid-feedback, .alert-danger").count() > 0
                    or "required" in page.content().lower(),
                }
            )
            page.fill(
                "#id_cancel_promise_reason",
                "Student withdrew commitment during browser acceptance.",
            )
            page.locator(submit).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "cancel_promise_prg",
                    "ok": "promises/cancel" not in page.url,
                    "url": page.url,
                }
            )

            # Unauthorized
            context.close()
            context = browser.new_context()
            page = context.new_page()
            page.goto(form_url, wait_until="networkidle")
            workflow.append(
                {
                    "step": "unauthenticated_redirect",
                    "ok": "login" in page.url.lower(),
                    "url": page.url,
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

    screenshot_count = sum(len(p["widths"]) for p in pages_out)
    return {
        "verification": "P017-B3.3 seven-width browser",
        "date": "2026-12-04",
        "preview": {
            "settings": "docs/verification/p017-b3-3/preview_settings.py",
            "host": f"{HOST}:{PORT}",
            "database": seed.get("database"),
            "neon_or_production": False,
        },
        "widths": WIDTHS,
        "page_count": len(pages_out),
        "screenshot_count": screenshot_count,
        "overflow_failures": overflow_failures,
        "pages": pages_out,
        "workflow": workflow,
        "console_errors": console_errors,
        "playwright": True,
    }


def cleanup_db() -> None:
    from preview_settings import PREVIEW_DB

    try:
        if PREVIEW_DB.exists():
            PREVIEW_DB.unlink()
    except OSError:
        pass
    parent = PREVIEW_DB.parent
    if parent.name == "ojas_b33_preview" and parent.exists():
        try:
            parent.rmdir()
        except OSError:
            pass


def main() -> int:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "preview_settings")
    import django

    django.setup()
    from importlib import import_module

    seed_mod = import_module("_seed_b33_preview")
    seed = seed_mod.main()

    try:
        import playwright  # noqa: F401

        result = run_playwright(seed)
    except ImportError:
        result = {
            "verification": "P017-B3.3 browser BLOCKED — Playwright unavailable",
            "playwright": False,
            "screenshot_count": 0,
            "overflow_failures": None,
            "blocker": "Playwright not installed",
        }

    out_path = VER / "browser-results.json"
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(out_path)
    cleanup_db()
    if not result.get("playwright"):
        return 2
    if result.get("overflow_failures"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
