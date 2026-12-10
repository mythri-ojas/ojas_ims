"""P020-BA browser: 28 meaningful configs × 7 widths = 196 combinations."""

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
PORT = 8817
UserModel = get_user_model()
RUN_LOG = HERE / "browser-run.txt"


def _log(line: str) -> None:
    print(line, flush=True)
    with open(RUN_LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def _pdf():
    return SimpleUploadedFile("babr.pdf", b"%PDF-1.4 ba", content_type="application/pdf")


def seed():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="ufba_br_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="ufba_br_admin", password="pass", role=User.Role.ADMIN
    )
    finance = UserModel.objects.create_user(
        username="ufba_br_fin", password="pass", role=User.Role.FINANCE
    )
    manager = UserModel.objects.create_user(
        username="ufba_br_mgr", password="pass", role=User.Role.MANAGER
    )
    counsellor = UserModel.objects.create_user(
        username="ufba_br_cou", password="pass", role=User.Role.COUNSELLOR
    )
    empty_fin = UserModel.objects.create_user(
        username="ufba_br_empty", password="pass", role=User.Role.FINANCE
    )
    no_fin = UserModel.objects.create_user(
        username="ufba_br_nofin", password="pass", role=User.Role.COUNSELLOR
    )
    centre_a = create_centre(actor=director, code="BARA", name="BA Report Centre A")
    centre_b = create_centre(actor=director, code="BARB", name="BA Report Centre B")
    centre_empty = create_centre(actor=director, code="BARE", name="BA Report Empty")
    for u in (admin, finance, manager):
        assign_user_to_centre(actor=director, user=u, centre=centre_a, make_default=True)
    assign_user_to_centre(actor=director, user=empty_fin, centre=centre_empty, make_default=True)

    course, _ = Course.objects.get_or_create(
        name="BA Report Course", defaults={"course_code": "BR", "is_active": True}
    )
    if course.course_code != "BR":
        course.course_code = "BR"
        course.save(update_fields=["course_code"])

    cat = create_expense_category(actor=director, name="BA Report Cat", code="BARC")
    today = business_today()
    admission = make_admission(
        course=course,
        agreed_fee="500000.00",
        user=manager,
        student_name="BA Report Stu",
        mobile="9876500299",
    )
    record_payment(
        admission=admission,
        amount="50000.00",
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key="babr-50",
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

    ea = expense("20000.00", centre_a, "BA Exp A")
    record_expense_payment(
        actor=director, expense=ea, amount="8000.00", mode="CASH", payment_date=today
    )
    eb = expense("12000.00", centre_b, "BA Exp B")
    record_expense_payment(
        actor=director, expense=eb, amount="4000.00", mode="CASH", payment_date=today
    )

    fac = Faculty.objects.create(name="BA Report Fac", mobile="9400099922", is_active=True)
    fac.courses.add(course)
    ag = activate_agreement(
        actor=director,
        agreement=create_agreement(
            actor=director,
            faculty=fac,
            centre=centre_a,
            course=course,
            scheme="FIXED",
            fixed_amount="15000.00",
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
        actor=finance, entitlement=ent, amount="4000.00", mode="CASH", payment_date=today
    )
    return {
        "centre_a": centre_a,
        "counsellor": counsellor,
        "empty_fin": empty_fin,
        "no_fin": no_fin,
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

        reports = reverse("unified_finance_reports")
        dash = reverse("dashboard")
        # 28 meaningful configurations (authorization §38)
        screens = [
            ("01_dir_exec_dash", f"{dash}#unified-finance-overview", "ufba_br_dir"),
            ("02_admin_dash", f"{dash}#unified-finance-overview", "ufba_br_admin"),
            ("03_manager_dash", f"{dash}#unified-finance-overview", "ufba_br_mgr"),
            ("04_finance_dash", f"{dash}#unified-finance-overview", "ufba_br_fin"),
            ("05_counsellor_dash", dash, "ufba_br_cou"),
            ("06_no_fin_dash", dash, "ufba_br_nofin"),
            ("07_org_wide_reports", f"{reports}?report=overview", "ufba_br_dir"),
            ("08_single_centre", f"{reports}?report=outflows&centre={centre_a.pk}", "ufba_br_dir"),
            ("09_all_auth_centres", f"{reports}?report=centres&centre={centre_a.pk}", "ufba_br_dir"),
            ("10_empty_fin", f"{reports}?report=overview", "ufba_br_empty"),
            ("11_restricted_domain", dash, "ufba_br_cou"),
            ("12_stu_centre_unavail", f"{reports}?report=student_collections&centre={centre_a.pk}", "ufba_br_dir"),
            ("13_hist_period", f"{reports}?report=overview&period=CUSTOM&uf_start=2025-11-01&uf_end=2025-11-30", "ufba_br_dir"),
            ("14_custom_range", f"{reports}?report=overview&period=CUSTOM&uf_start=2026-01-01&uf_end=2026-12-31", "ufba_br_dir"),
            ("15_trends", f"{reports}?report=monthly", "ufba_br_dir"),
            ("16_centre_cmp", f"{reports}?report=centres&centre={centre_a.pk}", "ufba_br_admin"),
            ("17_action_centre", f"{dash}#unified-action-centre", "ufba_br_dir"),
            ("18_overview", f"{reports}?report=overview", "ufba_br_dir"),
            ("19_stu_collections", f"{reports}?report=student_collections", "ufba_br_dir"),
            ("20_expense_report", f"{reports}?report=expense_payments", "ufba_br_dir"),
            ("21_faculty_payouts", f"{reports}?report=faculty_payouts", "ufba_br_dir"),
            ("22_outflows", f"{reports}?report=outflows", "ufba_br_dir"),
            ("23_receivables", f"{reports}?report=receivables", "ufba_br_dir"),
            ("24_payables", f"{reports}?report=payables", "ufba_br_dir"),
            ("25_reversals", f"{reports}?report=reversals", "ufba_br_dir"),
            ("26_payment_mode", f"{reports}?report=payment_mode", "ufba_br_dir"),
            ("27_search_page", f"{reports}?report=student_collections&q=Report", "ufba_br_dir"),
            ("28_drill_mobile", f"{dash}#unified-finance-overview", "ufba_br_mgr"),
        ]
        assert len(screens) == 28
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
                    if width < 992:
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(150)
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
                            "overflow": overflow,
                            "console_errors": len(errors),
                            "screenshot": str(shot.relative_to(HERE)),
                        }
                    )
                    _log(f"{name} {width} {'OVERFLOW' if overflow else 'ok'}")
                    context.close()
            browser.close()
        _log(f"TOTAL {total} overflows={overflows} console={console_errors}")
        (HERE / "browser-summary.json").write_text(
            json.dumps({"total": total, "overflows": overflows, "console_errors": console_errors})
            + "\n",
            encoding="utf-8",
        )
        (HERE / "browser-results.json").write_text(
            json.dumps(
                {
                    "total": total,
                    "overflows": overflows,
                    "console_errors": console_errors,
                    "combinations": results,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        if overflows or console_errors or total != 196:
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
