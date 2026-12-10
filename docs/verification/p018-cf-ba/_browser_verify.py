"""P018-CF-BA browser smoke: centre register across 7 widths."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
DB = Path(__file__).resolve().parent / "_browser.sqlite3"
SHOTS = Path(__file__).resolve().parent / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
if DB.exists():
    DB.unlink()

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client

from apps.accounts.models import User
from apps.core.centres import create_centre

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
UserModel = get_user_model()


def main():
    from playwright.sync_api import sync_playwright

    call_command("migrate", verbosity=0)
    UserModel.objects.filter(username="p018cf_browser_dir").delete()
    director = UserModel.objects.create_user(
        username="p018cf_browser_dir",
        password="browser-pass-123",
        role=User.Role.DIRECTOR,
        email="p018cf@example.com",
    )
    create_centre(actor=director, code="ATP", name="Anantapuramu Centre", city="Anantapuramu")
    client = Client()
    assert client.login(username="p018cf_browser_dir", password="browser-pass-123")
    sessionid = client.cookies["sessionid"].value
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
    env["PYTHONPATH"] = str(ROOT)
    env["PYTHONUNBUFFERED"] = "1"
    log_path = Path(__file__).resolve().parent / "_runserver.log"
    log_fh = open(log_path, "w", encoding="utf-8", buffering=1)
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "manage.py"), "runserver", "127.0.0.1:8792", "--noreload"],
        cwd=str(ROOT),
        env=env,
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )
    ready = False
    for _ in range(60):
        time.sleep(0.25)
        text = log_path.read_text(encoding="utf-8", errors="replace")
        if "Starting development server" in text:
            ready = True
            break
        if proc.poll() is not None:
            break
    if not ready:
        raise RuntimeError(log_path.read_text(encoding="utf-8", errors="replace"))
    results = []
    console_errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context()
            context.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": sessionid,
                        "domain": "127.0.0.1",
                        "path": "/",
                        "httpOnly": True,
                        "sameSite": "Lax",
                    }
                ]
            )
            page = context.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda exc: console_errors.append(str(exc)))
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 900})
                page.goto("http://127.0.0.1:8792/centres/", wait_until="domcontentloaded")
                page.wait_for_timeout(250)
                metrics = page.evaluate(
                    """() => ({
                        scrollWidth: document.documentElement.scrollWidth,
                        clientWidth: document.documentElement.clientWidth,
                        title: document.title,
                    })"""
                )
                overflow = metrics["scrollWidth"] > metrics["clientWidth"] + 1
                shot = SHOTS / f"centre_list_{width}.png"
                page.screenshot(path=str(shot), full_page=True)
                results.append(
                    {
                        "screen": "centre_list",
                        "width": width,
                        "scrollWidth": metrics["scrollWidth"],
                        "clientWidth": metrics["clientWidth"],
                        "overflow": overflow,
                        "title": metrics["title"],
                        "screenshot": str(shot.relative_to(Path(__file__).parent)),
                    }
                )
                print("centre_list", width, "OVERFLOW" if overflow else "ok")
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
        log_fh.close()
        time.sleep(0.5)
    out = {
        "combinations": results,
        "console_errors": console_errors,
        "overflow_count": sum(1 for r in results if r["overflow"]),
        "total": len(results),
    }
    (Path(__file__).parent / "browser-results.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8"
    )
    print(f"TOTAL {out['total']} overflows={out['overflow_count']} console={len(console_errors)}")
    try:
        if DB.exists():
            DB.unlink()
    except OSError as exc:
        print("cleanup_db_skipped", exc)


if __name__ == "__main__":
    print("USING_DB", settings.DATABASES["default"])
    main()
