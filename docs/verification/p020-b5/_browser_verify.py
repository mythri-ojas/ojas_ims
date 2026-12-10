"""P020-B5 browser: 16 dashboard states × 7 widths = 112 combinations."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
DB = HERE / "_browser.sqlite3"
SHOTS = HERE / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
if DB.exists():
    try:
        DB.unlink()
    except OSError:
        pass

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.courses.models import Course
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from common.choices import PaymentMode

WIDTHS = [320, 375, 390, 768, 1024, 1440, 1920]
PORT = 8815
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _pdf():
    return SimpleUploadedFile("b5br.pdf", b"%PDF-1.4 b5", content_type="application/pdf")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="ufb5_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="ufb5_br_admin", password="pass", role=User.Role.ADMIN
    )
    finance = UserModel.objects.create_user(
        username="ufb5_br_fin", password="pass", role=User.Role.FINANCE
    )
    manager = UserModel.objects.create_user(
        username="ufb5_br_mgr", password="pass", role=User.Role.MANAGER
    )
    counsellor = UserModel.objects.create_user(
        username="ufb5_br_cou", password="pass", role=User.Role.COUNSELLOR
    )
    empty_fin = UserModel.objects.create_user(
        username="ufb5_br_empty", password="pass", role=User.Role.FINANCE
    )
    centre_a = create_centre(actor=director, code="B5BA", name="Browser Centre A")
    centre_b = create_centre(actor=director, code="B5BB", name="Browser Centre B")
    for u in (admin, finance, manager):
        assign_user_to_centre(actor=director, user=u, centre=centre_a, make_default=True)

    course, _ = Course.objects.get_or_create(
        name="Browser Course", defaults={"course_code": "BR", "is_active": True}
    )
    if course.course_code != "BR":
        course.course_code = "BR"
        course.save(update_fields=["course_code"])

    cat = create_expense_category(actor=director, name="Browser Cat", code="B5C")
    today = business_today()
    admission = make_admission(
        course=course,
        agreed_fee="500000.00",
        user=manager,
        student_name="Browser Stu",
        mobile="9876500099",
    )
    record_payment(
        admission=admission,
        amount="100000.00",
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key="b5br-100",
        payment_date=today,
    )

    def expense(amount, centre, title):
        exp = create_expense_draft(
            actor=director,
            centre=centre,
            category=cat,
            title=title,
            expense_date=today,
            vendor_name="Vendor",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        add_expense_attachment(
            actor=director,
            expense=exp,
            upload=_pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=director, expense=exp)
        return approve_expense(actor=admin, expense=exp)

    ea = expense("25000.00", centre_a, "Browser Exp A")
    record_expense_payment(
        actor=director, expense=ea, amount="10000.00", mode="CASH", payment_date=today
    )
    eb = expense("15000.00", centre_b, "Browser Exp B")
    record_expense_payment(
        actor=director, expense=eb, amount="5000.00", mode="CASH", payment_date=today
    )

    fac = Faculty.objects.create(name="Browser Fac", mobile="9400099991", is_active=True)
    fac.courses.add(course)
    ag = activate_agreement(
        actor=director,
        agreement=create_agreement(
            actor=director,
            faculty=fac,
            centre=centre_a,
            course=course,
            scheme="FIXED",
            fixed_amount="20000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        ),
    )
    draft = create_entitlement_draft(
        actor=manager, agreement=ag, period_start=today, period_end=today
    )
    pending = submit_entitlement(actor=manager, entitlement=draft)
    ent = approve_entitlement(actor=admin, entitlement=pending)
    record_faculty_payout(
        actor=finance, entitlement=ent, amount="5000.00", mode="CASH", payment_date=today
    )

    return {
        "centre_a": centre_a,
        "centre_b": centre_b,
        "empty_fin": empty_fin,
        "counsellor": counsellor,
    }


def main():
    if RUN_LOG.exists():
        RUN_LOG.unlink()
    meta = seed()
    centre_a = meta["centre_a"]
    proc = subprocess.Popen(
        [sys.executable, "manage.py", "runserver", f"127.0.0.1:{PORT}", "--noreload"],
        cwd=str(ROOT),
        env={**os.environ},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(2.5)
    try:
        from playwright.sync_api import sync_playwright

        dash = reverse("dashboard")
        screens = [
            ("director_default", dash, "ufb5_br_dir"),
            ("admin_scoped", dash, "ufb5_br_admin"),
            ("manager_scoped", dash, "ufb5_br_mgr"),
            ("finance_scoped", dash, "ufb5_br_fin"),
            ("counsellor", dash, "ufb5_br_cou"),
            ("empty_authorized", dash, "ufb5_br_empty"),
            ("single_centre", f"{dash}?uf_centre={centre_a.pk}", "ufb5_br_dir"),
            ("all_centres", f"{dash}?uf_centre=all", "ufb5_br_dir"),
            ("custom_period", f"{dash}?uf_period=CUSTOM&uf_start=2025-11-01&uf_end=2025-11-30", "ufb5_br_dir"),
            ("this_week", f"{dash}?uf_period=THIS_WEEK", "ufb5_br_dir"),
            ("last_month", f"{dash}?uf_period=LAST_MONTH", "ufb5_br_dir"),
            ("fy_period", f"{dash}?uf_period=FINANCIAL_YEAR", "ufb5_br_dir"),
            ("director_action", f"{dash}#financial-action-centre", "ufb5_br_dir"),
            ("manager_centre", f"{dash}?uf_centre={centre_a.pk}", "ufb5_br_mgr"),
            ("finance_trends", f"{dash}#unified-trend-heading", "ufb5_br_fin"),
            ("director_overview", f"{dash}#unified-finance-overview", "ufb5_br_dir"),
        ]
        overflows = 0
        console_errors = 0
        total = 0
        results = []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            for name, path, username in screens:
                for width in WIDTHS:
                    total += 1
                    context = browser.new_context(viewport={"width": width, "height": 900})
                    page = context.new_page()
                    errors = []
                    page.on(
                        "console",
                        lambda msg: errors.append(msg.text) if msg.type == "error" else None,
                    )
                    page.goto(f"http://127.0.0.1:{PORT}/accounts/login/")
                    page.fill('input[name="username"]', username)
                    page.fill('input[name="password"]', "pass")
                    page.click("#loginSubmit")
                    page.wait_for_load_state("networkidle")
                    page.goto(f"http://127.0.0.1:{PORT}{path}")
                    page.wait_for_load_state("domcontentloaded")
                    metrics = page.evaluate(
                        """() => ({
                            doc: document.documentElement.scrollWidth,
                            win: window.innerWidth
                        })"""
                    )
                    overflow = metrics["doc"] > metrics["win"] + 1
                    if overflow:
                        overflows += 1
                    if errors:
                        console_errors += len(errors)
                    shot = SHOTS / f"{name}_{width}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    results.append(
                        {
                            "screen": name,
                            "width": width,
                            "scrollWidth": metrics["doc"],
                            "innerWidth": metrics["win"],
                            "overflow": overflow,
                            "console_errors": len(errors),
                            "screenshot": str(shot.relative_to(HERE)),
                        }
                    )
                    _log(f"{name} {width} {'OVERFLOW' if overflow else 'ok'}")
                    context.close()
            browser.close()
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        summary = {
            "total": total,
            "overflows": overflows,
            "console_errors": console_errors,
            "combinations": results,
        }
        (HERE / "browser-summary.json").write_text(
            json.dumps(
                {
                    "total": total,
                    "overflows": overflows,
                    "console_errors": console_errors,
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (HERE / "browser-results.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        if overflows or console_errors or total != 112:
            raise SystemExit(1)
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        try:
            if DB.exists():
                DB.unlink()
        except OSError:
            _log("cleanup_db_skipped")


if __name__ == "__main__":
    main()
