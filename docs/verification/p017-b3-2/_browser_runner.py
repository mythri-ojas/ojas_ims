"""Seven-width Playwright browser verification for P017-B3.2 (synthetic preview only)."""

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
PORT = int(os.environ.get("B32_PREVIEW_PORT", "8792"))
BASE = f"http://{HOST}:{PORT}"
WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PREVIEW_PASSWORD = "B32Preview!"


def _wait_ready(url: str, timeout: float = 45.0) -> None:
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
        name = f"b32-{slug}-{w}.png"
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

    create_pk = seed["admissions"]["create_target_pk"]
    fu_pk = seed["follow_up_pk"]
    console_errors: list[str] = []
    pages_out = []
    overflow_failures = 0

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
            for username, slug, path in [
                ("b32_cou", "fee-dues-list", "/finance/fee-dues/"),
                ("b32_cou", "create-counsellor", f"/finance/admissions/{create_pk}/fee-followup/create/"),
                ("b32_mgr", "create-manager", f"/finance/admissions/{create_pk}/fee-followup/create/"),
                ("b32_dir", "detail", f"/finance/fee-followups/{fu_pk}/"),
                ("b32_mgr", "update", f"/finance/fee-followups/{fu_pk}/update/"),
                ("b32_dir", "reassign-inactive", f"/finance/fee-followups/{fu_pk}/reassign/"),
            ]:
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
                    {
                        "slug": slug,
                        "path": path,
                        "actor": username,
                        "widths": shots,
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
        "verification": "P017-B3.2 seven-width browser",
        "date": "2026-12-04",
        "preview": {
            "settings": "docs/verification/p017-b3-2/preview_settings.py",
            "host": f"{HOST}:{PORT}",
            "database": seed.get("database"),
            "neon_or_production": False,
        },
        "widths": WIDTHS,
        "overflow_failures": overflow_failures,
        "pages": pages_out,
        "console_errors": console_errors,
        "playwright": True,
    }


def run_client_fallback(seed: dict) -> dict:
    """Django test client smoke when Playwright is unavailable."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "preview_settings")
    import django

    django.setup()
    from django.test import Client

    create_pk = seed["admissions"]["create_target_pk"]
    fu_pk = seed["follow_up_pk"]
    client = Client()
    checks = []

    def check(name: str, username: str, path: str, needle: str | None = None) -> None:
        client.logout()
        assert client.login(username=username, password=PREVIEW_PASSWORD)
        resp = client.get(path)
        ok = resp.status_code == 200
        if needle and ok:
            ok = needle in resp.content.decode()
        checks.append({"name": name, "path": path, "status": resp.status_code, "ok": ok})

    check("fee-dues-list", "b32_cou", "/finance/fee-dues/", "Create Fee Follow-up")
    check(
        "create-counsellor",
        "b32_cou",
        f"/finance/admissions/{create_pk}/fee-followup/create/",
        "assigned to you",
    )
    check(
        "create-manager",
        "b32_mgr",
        f"/finance/admissions/{create_pk}/fee-followup/create/",
        "id_followup_assigned_to",
    )
    check("detail", "b32_dir", f"/finance/fee-followups/{fu_pk}/", fu_pk and seed["follow_up_number"])
    check("update", "b32_mgr", f"/finance/fee-followups/{fu_pk}/update/", "Next follow-up date")
    check(
        "reassign-inactive",
        "b32_dir",
        f"/finance/fee-followups/{fu_pk}/reassign/",
        "inactive",
    )

    return {
        "verification": "P017-B3.2 client smoke (Playwright BLOCKED)",
        "date": "2026-12-04",
        "preview": {"database": seed.get("database"), "neon_or_production": False},
        "playwright": False,
        "client_checks": checks,
        "widths": [],
        "console_errors": [],
        "overflow_failures": None,
    }


def cleanup_db() -> None:
    from preview_settings import PREVIEW_DB

    try:
        if PREVIEW_DB.exists():
            PREVIEW_DB.unlink()
    except OSError:
        pass
    parent = PREVIEW_DB.parent
    if parent.name == "ojas_b32_preview" and parent.exists():
        try:
            parent.rmdir()
        except OSError:
            pass


def main() -> int:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "preview_settings")
    import django

    django.setup()
    from importlib import import_module

    seed_mod = import_module("_seed_b32_preview")
    seed = seed_mod.main()

    try:
        import playwright  # noqa: F401

        result = run_playwright(seed)
    except ImportError:
        result = run_client_fallback(seed)

    out_path = VER / "browser-results.json"
    out_path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(out_path)
    cleanup_db()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())