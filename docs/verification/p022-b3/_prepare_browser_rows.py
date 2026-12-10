"""Create disposable synthetic expense and faculty rows for B3 browser screens."""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.uat"
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / '.uat' / 'uat_db.sqlite3').as_posix()}"

import django

django.setup()

from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.core.models import Centre
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment
from apps.finance.expenses import create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout
from apps.finance.models import Expense, ExpenseCategory, ExpensePayment
from apps.finance.recurring_expenses import create_recurring_expense
from apps.finance.models import RecurringExpense
from common.uat_safety import assert_isolated_uat_environment

User = get_user_model()


def main() -> int:
    assert_isolated_uat_environment(operation="p022-b3 browser prep")
    director = User.objects.get(username="uat_director")
    admin = User.objects.get(username="uat_admin")
    manager = User.objects.get(username="uat_manager")
    finance = User.objects.get(username="uat_finance")
    centre = Centre.objects.filter(is_active=True).order_by("id").first()
    category = ExpenseCategory.objects.filter(is_active=True).order_by("id").first()
    if category is None:
        category = create_expense_category(actor=director, name="B3 Browser Category", code="B3BR")
    today = timezone.localdate()

    def draft(title, amount="1200.00"):
        return create_expense_draft(
            actor=manager if manager else director,
            centre=centre,
            category=category,
            title=title,
            description="B3 browser synthetic",
            expense_date=today,
            vendor_name="Synthetic Browser Vendor",
            amount=Decimal(amount),
            documents_available=False,
            missing_document_reason="Browser fixture evidence not required",
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
        )

    try:
        editable = draft("B3 browser draft")
    except Exception:
        editable = create_expense_draft(
            actor=director,
            centre=centre,
            category=category,
            title="B3 browser draft",
            description="B3 browser synthetic",
            expense_date=today,
            vendor_name="Synthetic Browser Vendor",
            amount=Decimal("1200.00"),
            documents_available=False,
            missing_document_reason="Browser fixture evidence not required",
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
        )

    pending = create_expense_draft(
        actor=director,
        centre=centre,
        category=category,
        title="B3 browser pending",
        description="B3 browser synthetic",
        expense_date=today,
        vendor_name="Synthetic Browser Vendor",
        amount=Decimal("1500.00"),
        documents_available=False,
        missing_document_reason="Browser fixture evidence not required",
        funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
        is_capital=False,
    )
    submit_expense(actor=director, expense=pending)

    payable = create_expense_draft(
        actor=manager,
        centre=centre,
        category=category,
        title="B3 browser payable",
        description="B3 browser synthetic",
        expense_date=today,
        vendor_name="Synthetic Browser Vendor",
        amount=Decimal("2000.00"),
        documents_available=False,
        missing_document_reason="Browser fixture evidence not required",
        funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
        is_capital=False,
    )
    submit_expense(actor=manager, expense=payable)
    approve_expense(actor=admin, expense=payable)

    reversible = create_expense_draft(
        actor=manager,
        centre=centre,
        category=category,
        title="B3 browser reversible",
        description="B3 browser synthetic",
        expense_date=today,
        vendor_name="Synthetic Browser Vendor",
        amount=Decimal("1800.00"),
        documents_available=False,
        missing_document_reason="Browser fixture evidence not required",
        funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
        is_capital=False,
    )
    submit_expense(actor=manager, expense=reversible)
    approve_expense(actor=admin, expense=reversible)
    payment = record_expense_payment(
        actor=finance,
        expense=reversible,
        amount=Decimal("400.00"),
        mode=ExpensePayment.Mode.CASH,
        idempotency_key="b3-browser-payment",
    )

    recurring = create_recurring_expense(
        actor=finance,
        centre=centre,
        category=category,
        title="B3 browser rent",
        description="Synthetic recurring",
        vendor_name="Synthetic Landlord",
        amount_type=RecurringExpense.AmountType.FIXED,
        expected_amount=Decimal("34300.00"),
        frequency=RecurringExpense.Frequency.MONTHLY,
        schedule_anchor_date=today.replace(day=1),
        start_date=today.replace(day=1),
    )

    faculty = Faculty.objects.filter(is_active=True).order_by("id").first()
    course = faculty.courses.filter(is_active=True).first() if faculty else None
    agreement = None
    entitlement = None
    payout = None
    if faculty is not None and course is not None:
        agreement = create_agreement(
            actor=director,
            faculty=faculty,
            centre=centre,
            course=course,
            scheme="FIXED",
            fixed_amount=Decimal("10000.00"),
            effective_from=date(today.year, 1, 1),
            effective_to=date(today.year, 12, 31),
        )
        agreement = activate_agreement(actor=director, agreement=agreement)
        entitlement = create_entitlement_draft(
            actor=manager,
            agreement=agreement,
            period_start=today.replace(day=1),
            period_end=today,
        )
        submit_entitlement(actor=manager, entitlement=entitlement)
        approve_entitlement(actor=admin, entitlement=entitlement)
        payout = record_faculty_payout(
            actor=finance,
            entitlement=entitlement,
            amount=Decimal("2500.00"),
            mode="CASH",
            idempotency_key="b3-browser-payout",
        )

    print(
        "prep",
        editable.pk,
        pending.pk,
        payable.pk,
        reversible.pk,
        payment.pk,
        recurring.pk,
        getattr(agreement, "pk", None),
        getattr(entitlement, "pk", None),
        getattr(payout, "pk", None),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
