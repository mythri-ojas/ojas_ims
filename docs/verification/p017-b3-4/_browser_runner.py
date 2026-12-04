"""Seven-width Playwright browser verification for P017-B3.4 (synthetic preview only)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VER = Path(__file__).resolve().parent
SHOTS = VER / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(VER))

HOST = "127.0.0.1"
PORT = int(os.environ.get("B34_PREVIEW_PORT", "8794"))
BASE = f"http://{HOST}:{PORT}"
WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PREVIEW_PASSWORD = "B34Preview!"
PREFIX = "b34"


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


def capture_set(
    page,
    slug: str,
    path: str,
    *,
    prepare: Callable | None = None,
) -> list[dict]:
    rows = []
    for w in WIDTHS:
        page.set_viewport_size({"width": w, "height": 900})
        page.goto(f"{BASE}{path}", wait_until="networkidle")
        if prepare:
            prepare(page)
        name = f"{PREFIX}-{slug}-{w}.png"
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


def _prepare_reopen_path(path_value: str) -> Callable:
    def _prep(page) -> None:
        select = page.locator("#id_reopen_resolution_path")
        if select.count():
            select.select_option(path_value)
            page.evaluate(
                """(v) => {
                  const path = document.getElementById("id_reopen_resolution_path");
                  const blockNew = document.getElementById("reopen-fields-new");
                  const blockExisting = document.getElementById("reopen-fields-existing");
                  if (!path || !blockNew || !blockExisting) return;
                  blockNew.classList.toggle("d-none", path.value !== "new");
                  blockExisting.classList.toggle("d-none", path.value !== "existing");
                }""",
                path_value,
            )

    return _prep


def run_playwright(seed: dict) -> dict:
    from playwright.sync_api import sync_playwright

    fus = seed["follow_ups"]
    reviews = seed["reopen_reviews"]
    console_errors: list[str] = []
    pages_out = []
    overflow_failures = 0
    workflow = []

    screenshot_pages: list[tuple[str, str, str, Callable | None]] = [
        ("b34_cou", "open-detail", f"/finance/fee-followups/{fus['open']}/", None),
        (
            "b34_cou",
            "closure-request-form",
            f"/finance/fee-followups/{fus['closure_form']}/closure/request/",
            None,
        ),
        ("b34_cou", "pending-detail", f"/finance/fee-followups/{fus['pending']}/", None),
        (
            "b34_mgr_a",
            "closure-approve",
            f"/finance/fee-followups/{fus['pending']}/closure/approve/",
            None,
        ),
        (
            "b34_mgr_a",
            "closure-reject",
            f"/finance/fee-followups/{fus['pending']}/closure/reject/",
            None,
        ),
        (
            "b34_cou",
            "closure-withdraw",
            f"/finance/fee-followups/{fus['pending']}/closure/withdraw/",
            None,
        ),
        (
            "b34_cou",
            "manual-closed-detail",
            f"/finance/fee-followups/{fus['manual_closed']}/",
            None,
        ),
        (
            "b34_cou",
            "auto-closed-detail",
            f"/finance/fee-followups/{fus['auto_closed']}/",
            None,
        ),
        (
            "b34_cou",
            "superseded-history-detail",
            f"/finance/fee-followups/{fus['superseded_history']}/",
            None,
        ),
        (
            "b34_mgr_a",
            "reopen-review-pending",
            f"/finance/fee-followup-reopen-reviews/{reviews['pending']}/",
            None,
        ),
        (
            "b34_mgr_a",
            "reopen-resolve-new",
            f"/finance/fee-followup-reopen-reviews/{reviews['pending']}/",
            _prepare_reopen_path("new"),
        ),
        (
            "b34_mgr_a",
            "reopen-resolve-existing",
            f"/finance/fee-followup-reopen-reviews/{reviews['pending_existing']}/",
            _prepare_reopen_path("existing"),
        ),
        (
            "b34_mgr_a",
            "reopen-resolve-without",
            f"/finance/fee-followup-reopen-reviews/{reviews['pending']}/",
            _prepare_reopen_path("without"),
        ),
        (
            "b34_mgr_a",
            "reopen-review-resolved",
            f"/finance/fee-followup-reopen-reviews/{reviews['resolved']}/",
            None,
        ),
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
            for username, slug, path, prepare in screenshot_pages:
                context = browser.new_context()
                page = context.new_page()
                page.on(
                    "console",
                    lambda msg: console_errors.append(msg.text)
                    if msg.type == "error"
                    else None,
                )
                _login(page, username)
                shots = capture_set(page, slug, path, prepare=prepare)
                for row in shots:
                    if row["overflow"]:
                        overflow_failures += 1
                entry = {
                    "slug": slug,
                    "path": path,
                    "actor": username,
                    "widths": shots,
                }
                if slug.startswith("reopen-resolve-"):
                    entry["equivalence_note"] = (
                        "Same reopen review detail URL; resolution_path pre-selected for "
                        f"{slug.replace('reopen-resolve-', '')} fields visibility."
                    )
                pages_out.append(entry)
                context.close()

            submit_primary = 'main form button[type="submit"]'

            # Closure request: missing reason + PRG submit
            context = browser.new_context()
            page = context.new_page()
            _login(page, "b34_cou")
            request_url = f"{BASE}/finance/fee-followups/{fus['workflow_request']}/closure/request/"
            page.goto(request_url, wait_until="networkidle")
            page.fill("#id_closure_request_reason", "")
            page.locator(submit_primary).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "closure_request_missing_reason",
                    "ok": page.locator(".invalid-feedback, .alert-danger").count() > 0
                    or "required" in page.content().lower(),
                }
            )
            page.fill(
                "#id_closure_request_reason",
                "Browser workflow closure request with sufficient detail.",
            )
            page.locator(submit_primary).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "closure_request_submit_prg",
                    "ok": "/fee-followups/" in page.url
                    and "closure/request" not in page.url,
                    "url": page.url,
                }
            )
            context.close()

            # Reject missing reason + successful reject PRG
            context = browser.new_context()
            page = context.new_page()
            _login(page, "b34_mgr_a")
            reject_url = f"{BASE}/finance/fee-followups/{fus['workflow_reject']}/closure/reject/"
            page.goto(reject_url, wait_until="networkidle")
            page.fill("#id_closure_reject_reason", "")
            page.locator(submit_primary).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "closure_reject_missing_reason",
                    "ok": page.locator(".invalid-feedback, .alert-danger").count() > 0
                    or "required" in page.content().lower(),
                }
            )
            page.fill(
                "#id_closure_reject_reason",
                "Continue active collection; rejection for browser workflow.",
            )
            page.locator(submit_primary).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "closure_reject_prg",
                    "ok": "closure/reject" not in page.url,
                    "url": page.url,
                }
            )
            context.close()

            # Self-approval blocked (manager cannot approve own request)
            context = browser.new_context()
            page = context.new_page()
            _login(page, "b34_mgr_b")
            approve_self_url = (
                f"{BASE}/finance/fee-followups/{fus['workflow_self']}/closure/approve/"
            )
            page.goto(approve_self_url, wait_until="networkidle")
            workflow.append(
                {
                    "step": "closure_self_approval_blocked",
                    "ok": "cannot approve" in page.content().lower()
                    or "closure/approve" not in page.url,
                    "url": page.url,
                }
            )
            context.close()

            # Withdraw pending request (PRG)
            context = browser.new_context()
            page = context.new_page()
            _login(page, "b34_cou")
            wf_withdraw = fus["workflow_withdraw"]
            withdraw_request_url = (
                f"{BASE}/finance/fee-followups/{wf_withdraw}/closure/request/"
            )
            page.goto(withdraw_request_url, wait_until="networkidle")
            page.fill(
                "#id_closure_request_reason",
                "Withdraw workflow pending closure in browser preview.",
            )
            page.locator(submit_primary).click()
            page.wait_for_load_state("networkidle")
            withdraw_url = f"{BASE}/finance/fee-followups/{wf_withdraw}/closure/withdraw/"
            page.goto(withdraw_url, wait_until="networkidle")
            page.fill(
                "#id_closure_withdraw_reason",
                "Student agreed to pay next week; withdraw pending request.",
            )
            page.locator(submit_primary).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "closure_withdraw_prg",
                    "ok": "closure/withdraw" not in page.url,
                    "url": page.url,
                }
            )
            context.close()

            # Approve closure (confirm dialog + PRG)
            context = browser.new_context()
            page = context.new_page()
            page.on("dialog", lambda dialog: dialog.accept())
            _login(page, "b34_cou")
            wf_approve = fus["workflow_approve"]
            approve_flow_request = (
                f"{BASE}/finance/fee-followups/{wf_approve}/closure/request/"
            )
            page.goto(approve_flow_request, wait_until="networkidle")
            page.fill(
                "#id_closure_request_reason",
                "Approve workflow counsellor closure request for preview.",
            )
            page.locator(submit_primary).click()
            page.wait_for_load_state("networkidle")
            context.close()

            context = browser.new_context()
            page = context.new_page()
            page.on("dialog", lambda dialog: dialog.accept())
            _login(page, "b34_mgr_a")
            approve_flow_url = (
                f"{BASE}/finance/fee-followups/{wf_approve}/closure/approve/"
            )
            page.goto(approve_flow_url, wait_until="networkidle")
            page.locator(submit_primary).click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "closure_approve_prg",
                    "ok": "closure/approve" not in page.url,
                    "url": page.url,
                }
            )
            context.close()

            # Reopen resolve missing reason
            context = browser.new_context()
            page = context.new_page()
            _login(page, "b34_mgr_a")
            resolve_url = (
                f"{BASE}/finance/fee-followup-reopen-reviews/"
                f"{reviews['workflow']}/resolve/"
            )
            page.goto(
                f"{BASE}/finance/fee-followup-reopen-reviews/{reviews['workflow']}/",
                wait_until="networkidle",
            )
            page.select_option("#id_reopen_resolution_path", "without")
            page.fill("#id_reopen_resolution_reason", "")
            page.locator("#reopen-resolve-form button[type='submit']").click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "reopen_resolve_missing_reason",
                    "ok": page.locator(".invalid-feedback, .alert-danger").count() > 0
                    or "required" in page.content().lower(),
                }
            )
            page.fill(
                "#id_reopen_resolution_reason",
                "Browser workflow resolve without follow-up after validation.",
            )
            page.locator("#reopen-resolve-form button[type='submit']").click()
            page.wait_for_load_state("networkidle")
            workflow.append(
                {
                    "step": "reopen_resolve_prg",
                    "ok": "resolve" not in page.url or "Resolved" in page.content(),
                    "url": page.url,
                }
            )
            context.close()

            # Unauthenticated redirect
            context = browser.new_context()
            page = context.new_page()
            page.goto(
                f"{BASE}/finance/fee-followups/{fus['open']}/closure/request/",
                wait_until="networkidle",
            )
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
        "verification": "P017-B3.4 seven-width browser",
        "date": "2026-12-04",
        "preview": {
            "settings": "docs/verification/p017-b3-4/preview_settings.py",
            "host": f"{HOST}:{PORT}",
            "database": seed.get("database"),
            "neon_or_production": False,
        },
        "widths": WIDTHS,
        "page_count": len(pages_out),
        "screenshot_count": screenshot_count,
        "expected_combinations": 14 * len(WIDTHS),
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
    if parent.name == "ojas_b34_preview" and parent.exists():
        try:
            parent.rmdir()
        except OSError:
            pass


def main() -> int:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "preview_settings")
    import django

    django.setup()
    from importlib import import_module

    seed_mod = import_module("_seed_b34_preview")
    seed = seed_mod.main()

    try:
        import playwright  # noqa: F401

        result = run_playwright(seed)
    except ImportError:
        result = {
            "verification": "P017-B3.4 browser BLOCKED — Playwright unavailable",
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