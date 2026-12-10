"""P022-B3 browser: expense and faculty screens × 7 widths."""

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

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8833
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
    fin_pwd = _pwd("uat_finance")
    adm_pwd = _pwd("uat_admin")
    mgr_pwd = _pwd("uat_manager")

    from apps.finance.models import (
        Expense,
        ExpensePayment,
        FacultyCompensationAgreement,
        FacultyCompensationEntitlement,
        FacultyCompensationPayout,
        RecurringExpense,
    )

    draft = Expense.objects.filter(approval_status=Expense.ApprovalStatus.DRAFT).order_by("-pk").first()
    pending = Expense.objects.filter(
        approval_status=Expense.ApprovalStatus.PENDING_APPROVAL
    ).order_by("-pk").first()
    payable = Expense.objects.filter(
        approval_status=Expense.ApprovalStatus.APPROVED, title="B3 browser payable"
    ).first()
    payment = ExpensePayment.objects.filter(status=ExpensePayment.Status.POSTED).order_by("-pk").first()
    recurring = RecurringExpense.objects.order_by("-pk").first()
    agreement = FacultyCompensationAgreement.objects.order_by("-pk").first()
    entitlement = FacultyCompensationEntitlement.objects.order_by("-pk").first()
    payout = FacultyCompensationPayout.objects.filter(
        status=FacultyCompensationPayout.Status.POSTED
    ).order_by("-pk").first()

    screens = [
        ("01_dashboard", reverse("dashboard"), "uat_director", dir_pwd),
        ("02_expense_categories", reverse("expense_category_list"), "uat_director", dir_pwd),
        ("03_expense_list", reverse("expense_list"), "uat_finance", fin_pwd),
        ("04_expense_create", reverse("expense_create"), "uat_manager", mgr_pwd),
        ("05_expense_pending", reverse("expense_pending_list"), "uat_director", dir_pwd),
        ("06_expense_reports", reverse("expense_reports"), "uat_director", dir_pwd),
        ("07_recurring_list", reverse("recurring_expense_list"), "uat_finance", fin_pwd),
        ("08_recurring_create", reverse("recurring_expense_create"), "uat_finance", fin_pwd),
        ("09_faculty_agreements", reverse("faculty_compensation_agreement_list"), "uat_director", dir_pwd),
        ("10_faculty_agreement_create", reverse("faculty_compensation_agreement_create"), "uat_manager", mgr_pwd),
        ("11_entitlement_list", reverse("faculty_compensation_entitlement_list"), "uat_director", dir_pwd),
        ("12_entitlement_create", reverse("faculty_compensation_entitlement_create"), "uat_manager", mgr_pwd),
        ("13_payout_list", reverse("faculty_compensation_payout_list"), "uat_finance", fin_pwd),
        ("14_faculty_reports", reverse("faculty_compensation_reports"), "uat_director", dir_pwd),
        ("15_centre_select", reverse("centre_select"), "uat_manager", mgr_pwd),
        ("16_outstanding", reverse("faculty_compensation_outstanding_list"), "uat_director", dir_pwd),
    ]
    if draft is not None:
        screens.append(("17_expense_edit", reverse("expense_edit", kwargs={"pk": draft.pk}), "uat_director", dir_pwd))
        screens.append(("18_expense_detail", reverse("expense_detail", kwargs={"pk": draft.pk}), "uat_director", dir_pwd))
    if pending is not None:
        screens.append(("19_expense_approval", reverse("expense_detail", kwargs={"pk": pending.pk}), "uat_admin", adm_pwd))
    if payable is not None:
        screens.append(
            (
                "20_expense_payment",
                reverse("expense_payment_create", kwargs={"pk": payable.pk}),
                "uat_finance",
                fin_pwd,
            )
        )
    if payment is not None:
        # Reversal confirmation is rendered on the expense detail page.
        # The reverse endpoint itself accepts POST only.
        screens.append(
            (
                "21_expense_reversal",
                reverse("expense_detail", kwargs={"pk": payment.expense_id}),
                "uat_director",
                dir_pwd,
            )
        )
    if recurring is not None:
        screens.append(
            (
                "22_recurring_detail",
                reverse("recurring_expense_detail", kwargs={"pk": recurring.pk}),
                "uat_finance",
                fin_pwd,
            )
        )
    if agreement is not None:
        screens.append(
            (
                "23_agreement_detail",
                reverse("faculty_compensation_agreement_detail", kwargs={"pk": agreement.pk}),
                "uat_director",
                dir_pwd,
            )
        )
    if entitlement is not None:
        screens.append(
            (
                "24_entitlement_detail",
                reverse("faculty_compensation_entitlement_detail", kwargs={"pk": entitlement.pk}),
                "uat_director",
                dir_pwd,
            )
        )
        screens.append(
            (
                "25_payout_create",
                reverse("faculty_compensation_payout_create", kwargs={"entitlement_pk": entitlement.pk}),
                "uat_finance",
                fin_pwd,
            )
        )
    if payout is not None:
        screens.append(
            (
                "26_payout_reversal",
                reverse("faculty_compensation_payout_reverse", kwargs={"pk": payout.pk}),
                "uat_director",
                dir_pwd,
            )
        )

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
            for name, path, username, password in screens:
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
                    page.fill('input[name="username"]', username)
                    page.fill('input[name="password"]', password)
                    page.click('button[type="submit"], #loginSubmit, input[type="submit"]')
                    page.wait_for_load_state("networkidle")
                    response = page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("networkidle")
                    status = response.status if response is not None else 0
                    statuses.append({"screen": name, "width": width, "status": status})
                    overflow = page.evaluate(
                        "() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1"
                    )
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
                            "failed_detail": failed[:5],
                        }
                    )
                    _log(
                        f"{name}@{width}: status={status} overflow={overflow} console={len(errors)} failed={len(failed)}"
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
        "non_200": [s for s in statuses if s["status"] != 200],
        "results": results,
    }
    (HERE / "browser-results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _log(
        f"SUMMARY total={total} screens={summary['screens']} overflows={overflows} console={console_errors} failed={failed_requests}"
    )
    return 1 if overflows or console_errors or failed_requests or summary["non_200"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
