"""P022-B1 browser: ~20 screens × 7 widths."""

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

from django.conf import settings
from django.urls import reverse

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8831
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _pwd(username: str) -> str:
    for line in Path(settings.UAT_CREDENTIALS_PATH).read_text(encoding="utf-8").splitlines():
        if line.startswith(f"{username}="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError(username)


def main() -> int:
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    if not Path(settings.DATABASES["default"]["NAME"]).exists():
        raise SystemExit("UAT DB missing")

    dir_pwd = _pwd("uat_director")
    cou_pwd = _pwd("uat_counsellor")
    adm_pwd = _pwd("uat_admin")
    mgr_pwd = _pwd("uat_manager")

    from apps.admissions.models import Admission
    from apps.enquiries.models import Enquiry

    admission = Admission.objects.filter(student_name__startswith="UAT ").first()
    enquiry = Enquiry.objects.filter(candidate_name__startswith="UAT ").first()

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
    try:
        from playwright.sync_api import sync_playwright

        screens = [
            ("01_login", reverse("login"), None, None),
            ("02_dashboard", reverse("dashboard"), "uat_director", dir_pwd),
            ("03_enquiry_list", reverse("enquiry_list"), "uat_counsellor", cou_pwd),
            ("04_enquiry_create", reverse("enquiry_create"), "uat_counsellor", cou_pwd),
            ("05_enquiry_followups", reverse("enquiry_followup_list"), "uat_counsellor", cou_pwd),
            ("06_course_list", reverse("course_list"), "uat_admin", adm_pwd),
            ("07_course_create", reverse("course_create"), "uat_admin", adm_pwd),
            ("08_faculty_list", reverse("faculty_list"), "uat_admin", adm_pwd),
            ("09_faculty_create", reverse("faculty_create"), "uat_admin", adm_pwd),
            ("10_batch_list", reverse("batch_list"), "uat_manager", mgr_pwd),
            ("11_batch_create", reverse("batch_create"), "uat_manager", mgr_pwd),
            ("12_admission_list", reverse("admission_list"), "uat_admin", adm_pwd),
            ("13_admission_create", reverse("admission_create"), "uat_admin", adm_pwd),
        ]
        if enquiry is not None:
            screens.append(
                (
                    "14_enquiry_edit",
                    reverse("enquiry_update", kwargs={"pk": enquiry.pk}),
                    "uat_counsellor",
                    cou_pwd,
                )
            )
            screens.append(
                (
                    "15_enquiry_convert",
                    f"{reverse('admission_create')}?enquiry={enquiry.pk}",
                    "uat_admin",
                    adm_pwd,
                )
            )
        if admission is not None:
            screens.append(
                (
                    "16_admission_detail",
                    reverse("admission_detail", kwargs={"pk": admission.pk}),
                    "uat_director",
                    dir_pwd,
                )
            )
        screens.extend(
            [
                ("17_centre_list", reverse("centre_list"), "uat_director", dir_pwd),
                ("18_centre_select", reverse("centre_select"), "uat_manager", mgr_pwd),
                ("19_dashboard_cou", reverse("dashboard"), "uat_counsellor", cou_pwd),
                ("20_enquiry_search", f"{reverse('enquiry_list')}?q=UAT", "uat_counsellor", cou_pwd),
            ]
        )

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for name, path, username, password in screens:
                for width in WIDTHS:
                    total += 1
                    context = browser.new_context(viewport={"width": width, "height": 900})
                    page = context.new_page()
                    errors = []
                    failed = []
                    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
                    page.on(
                        "response",
                        lambda resp: failed.append(resp.url)
                        if resp.status >= 400
                        and resp.request.resource_type in {"document", "xhr", "fetch"}
                        else None,
                    )
                    if username and password:
                        page.goto(f"http://127.0.0.1:{PORT}{reverse('login')}")
                        page.fill('input[name="username"]', username)
                        page.fill('input[name="password"]', password)
                        page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                        page.wait_for_load_state("networkidle")
                    page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("networkidle")
                    overflow = page.evaluate(
                        "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
                    )
                    if overflow:
                        overflows += 1
                    if errors:
                        console_errors += 1
                    if failed:
                        failed_requests += 1
                    page.screenshot(path=str(SHOTS / f"{name}_{width}.png"), full_page=False)
                    results.append(
                        {
                            "screen": name,
                            "width": width,
                            "overflow": bool(overflow),
                            "console_errors": len(errors),
                            "failed_requests": len(failed),
                        }
                    )
                    _log(f"{name}@{width}: overflow={overflow} console={len(errors)} failed={len(failed)}")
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
        "screens": len({r['screen'] for r in results}),
        "overflows": overflows,
        "console_error_screens": console_errors,
        "failed_request_screens": failed_requests,
        "results": results,
    }
    (HERE / "browser-results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _log(f"SUMMARY total={total} overflows={overflows} console={console_errors} failed={failed_requests}")
    return 1 if overflows or console_errors or failed_requests else 0


if __name__ == "__main__":
    raise SystemExit(main())
