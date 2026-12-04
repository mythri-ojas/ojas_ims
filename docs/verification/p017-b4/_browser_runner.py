"""Seven-width Playwright browser verification for P017-B4 dashboard (synthetic)."""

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
PORT = int(os.environ.get("B4_PREVIEW_PORT", "8796"))
BASE = f"http://{HOST}:{PORT}"
WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PREVIEW_PASSWORD = "B4Preview!"
PREFIX = "b4"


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


def capture_set(page, slug: str, path: str = "/") -> list[dict]:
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


def _start_server(env: dict) -> subprocess.Popen:
    return subprocess.Popen(
        [
            sys.executable,
            "manage.py",
            "runserver",
            f"{HOST}:{PORT}",
            "--noreload",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _stop_server(server: subprocess.Popen) -> None:
    server.terminate()
    try:
        server.wait(timeout=10)
    except subprocess.TimeoutExpired:
        server.kill()


def run_playwright() -> dict:
    from playwright.sync_api import sync_playwright
    from django.core.management import call_command
    from django.db import connections
    from apps.accounts.models import User
    import importlib

    console_errors: list[str] = []
    pages_out = []
    overflow_failures = 0
    workflow = []
    navigation = []

    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = "preview_settings"
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT), str(VER), env.get("PYTHONPATH", "")]
    )

    db_path = Path(connections["default"].settings_dict["NAME"])

    def reset_db():
        connections.close_all()
        if db_path.exists():
            db_path.unlink()
        call_command("migrate", verbosity=0, interactive=False)

    # --- State 7: empty institute ---
    reset_db()
    User.objects.create_user(
        username="b4_empty", password=PREVIEW_PASSWORD, role=User.Role.ADMIN
    )
    server = _start_server(env)
    try:
        _wait_ready(f"{BASE}/accounts/login/")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            _login(page, "b4_empty")
            rows = capture_set(page, "empty-institute", "/")
            for row in rows:
                if row["overflow"]:
                    overflow_failures += 1
            pages_out.append(
                {"user": "b4_empty", "slug": "empty-institute", "captures": rows}
            )
            context.close()
            browser.close()
    finally:
        _stop_server(server)

    # --- Populated states ---
    reset_db()
    seed_mod = importlib.import_module("_seed_b4_preview")
    importlib.reload(seed_mod)
    seed = seed_mod.main()

    screenshot_pages = [
        ("b4_admin", "populated", "/"),
        ("b4_admin", "zero-outstanding-card", "/"),
        ("b4_admin", "review-required", "/"),
        ("b4_admin", "followups-active-missed", "/"),
        ("b4_admin", "closure-reopened", "/"),
        ("b4_rec", "restricted-receptionist", "/"),
        ("b4_admin", "long-labels", "/"),
    ]

    server = _start_server(env)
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
                rows = capture_set(page, slug, path)
                for row in rows:
                    if row["overflow"]:
                        overflow_failures += 1
                pages_out.append({"user": username, "slug": slug, "captures": rows})
                context.close()

            context = browser.new_context()
            page = context.new_page()
            _login(page, "b4_admin")
            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(f"{BASE}/", wait_until="networkidle")
            workflow.append(
                {
                    "step": "dashboard-load",
                    "ok": page.locator("#fee-dues-overview-heading").count() > 0,
                }
            )
            page.locator("a.ojas-kpi-card", has_text="Dues Follow-ups").first.click()
            page.wait_for_load_state("networkidle")
            navigation.append(
                {
                    "from": "dues-follow-ups-kpi",
                    "url": page.url,
                    "ok": "fu_class=action_due" in page.url
                    and "tab=followups" in page.url,
                }
            )
            page.go_back()
            page.wait_for_load_state("networkidle")
            page.locator(
                "a.ojas-kpi-card", has_text="Missed Payment Promises"
            ).first.click()
            page.wait_for_load_state("networkidle")
            navigation.append(
                {
                    "from": "missed-promises",
                    "url": page.url,
                    "ok": "missed_promises" in page.url,
                }
            )
            page.go_back()
            page.wait_for_load_state("networkidle")
            page.locator(
                "a.ojas-kpi-card", has_text="Total Outstanding Fees"
            ).first.click()
            page.wait_for_load_state("networkidle")
            navigation.append(
                {
                    "from": "total-outstanding",
                    "url": page.url,
                    "ok": "tab=outstanding" in page.url,
                }
            )
            page.set_viewport_size({"width": 375, "height": 812})
            page.goto(f"{BASE}/", wait_until="networkidle")
            workflow.append(
                {
                    "step": "mobile-dashboard",
                    "ok": page.locator("#fee-dues-overview-heading").count() > 0,
                    "overflow": page.evaluate(_overflow_js()),
                }
            )
            context.close()
            browser.close()
    finally:
        _stop_server(server)

    unique_slugs = sorted({p["slug"] for p in pages_out})
    return {
        "widths": WIDTHS,
        "screen_states": len(unique_slugs),
        "combinations": len(pages_out) * len(WIDTHS),
        "overflow_failures": overflow_failures,
        "console_errors": console_errors,
        "pages": pages_out,
        "workflow": workflow,
        "navigation": navigation,
        "seed_users": seed["users"],
        "playwright": True,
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
    import django

    django.setup()

    try:
        import playwright  # noqa: F401
    except ImportError:
        result = {
            "playwright": False,
            "overflow_failures": None,
            "combinations": 0,
            "blocker": "playwright not installed",
        }
    else:
        result = run_playwright()
    result["settings"] = "docs/verification/p017-b4/preview_settings.py"
    out = VER / "browser-results.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "wrote": str(out),
                "overflow_failures": result.get("overflow_failures"),
                "combinations": result.get("combinations"),
                "playwright": result.get("playwright"),
                "screen_states": result.get("screen_states"),
            },
            indent=2,
        )
    )
    try:
        if PREVIEW_DB.exists():
            PREVIEW_DB.unlink()
    except OSError:
        pass


if __name__ == "__main__":
    main()
