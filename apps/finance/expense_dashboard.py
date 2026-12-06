"""Expense overview assembler for the Operations Dashboard (P018-B7).

Reuses authoritative P018-B6 reporting helpers. Does not redefine financial
semantics. Unauthorized viewers receive unavailable sections (not ₹0).
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from decimal import Decimal

from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.urls import reverse

from common.money import format_inr
from common.permissions import can_view_expenses, can_view_recurring_expenses

from .expense_report_periods import (
    PERIOD_CUSTOM,
    PERIOD_THIS_MONTH,
    PERIOD_TODAY,
    ReportPeriod,
    resolve_report_period,
)
from .expense_reports import (
    annotate_register_money,
    category_obligation_report,
    current_approved_obligations,
    monthly_analysis,
    operational_counts,
    payment_activity_for_period,
    payment_mode_report,
    recurring_expense_report,
    register_payment_status_label,
    scoped_expenses_qs,
    scoped_payments_qs,
)
from .fee_followups import business_today
from .models import Expense, ExpensePayment
from .services import quantize_money

ZERO = Decimal("0.00")
RECENT_EXPENSE_LIMIT = 5
CATEGORY_DISPLAY_LIMIT = 6
MONTHLY_TREND_MONTHS = 6

# Fixed overhead estimate for dashboard_query_budget accounting.
# Bounded aggregate overhead (overview + actions + trend + category + today + recent).
EXPENSE_DASHBOARD_QUERY_BUDGET = 50


def _add_months(anchor: date, delta_months: int) -> date:
    month = anchor.month - 1 + delta_months
    year = anchor.year + month // 12
    month = month % 12 + 1
    day = min(anchor.day, monthrange(year, month)[1])
    return date(year, month, day)


def _month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def _six_month_period(*, as_of: date | None = None) -> ReportPeriod:
    today = as_of or business_today()
    start = _month_start(_add_months(today, -(MONTHLY_TREND_MONTHS - 1)))
    return resolve_report_period(
        preset=PERIOD_CUSTOM, start=start, end=today, as_of=today
    )


def _money_card(*, key, label, amount, icon, tone, url, hint=""):
    return {
        "key": key,
        "label": label,
        "value": format_inr(amount),
        "amount": quantize_money(amount),
        "icon": icon,
        "tone": tone,
        "url": url,
        "hint": hint,
        "kind": "money",
    }


def _count_card(*, key, label, count, icon, tone, url, hint=""):
    return {
        "key": key,
        "label": label,
        "value": count,
        "count": count,
        "icon": icon,
        "tone": tone,
        "url": url,
        "hint": hint,
        "kind": "count",
    }


def _empty_context():
    return {
        "expense_overview_available": False,
        "expense_action_centre_available": False,
        "expense_as_of": None,
        "expense_as_of_label": "",
        "expense_period_label": "",
        "expense_timezone_name": "Asia/Kolkata",
        "expense_financial_cards": [],
        "expense_action_centre": [],
        "expense_monthly_trend": [],
        "expense_category_rows": [],
        "expense_category_other": None,
        "expense_today_payments": None,
        "expense_today_mode_rows": [],
        "expense_reversal_month": None,
        "expense_recent": [],
        "expense_anomaly_count": 0,
        "expense_anomaly_hint": "",
        "expense_historical_balance_limitation": "",
        "expense_reports_url": "",
        "expense_query_budget_delta": 0,
    }


def _retrospective_pending_amount(user) -> Decimal:
    qs = annotate_register_money(
        scoped_expenses_qs(user).filter(
            approval_status=Expense.ApprovalStatus.APPROVED,
            funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
        )
    ).filter(paid_amount=0)
    row = qs.aggregate(
        total=Coalesce(
            Sum("amount"),
            Value(0),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        )
    )
    return quantize_money(row["total"] or ZERO)


def _payable_expense_count(user, *, funding: str) -> int:
    qs = annotate_register_money(
        scoped_expenses_qs(user).filter(
            approval_status=Expense.ApprovalStatus.APPROVED,
            funding_classification=funding,
        )
    )
    return qs.filter(outstanding_amount__gt=0).count()


def _todays_payments_by_category(user, period: ReportPeriod) -> dict:
    """Valid POSTED payments for period grouped by expense category snapshot."""
    payments = scoped_payments_qs(user, status=ExpensePayment.Status.POSTED).filter(
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    cash_q = Q(mode=ExpensePayment.Mode.CASH)
    online_q = Q(
        mode__in=[
            ExpensePayment.Mode.UPI,
            ExpensePayment.Mode.BANK_TRANSFER,
            ExpensePayment.Mode.CARD,
        ]
    )
    rows = list(
        payments.values(
            "expense__category_id",
            "expense__category_name_snapshot",
        )
        .annotate(
            cash=Coalesce(
                Sum("amount", filter=cash_q),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            online=Coalesce(
                Sum("amount", filter=online_q),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            total=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            payment_count=Count("id"),
        )
        .order_by("-total", "expense__category_name_snapshot")
    )
    total_cash = ZERO
    total_online = ZERO
    total_all = ZERO
    display = []
    for row in rows:
        cash = quantize_money(row["cash"] or ZERO)
        online = quantize_money(row["online"] or ZERO)
        total = quantize_money(row["total"] or ZERO)
        total_cash += cash
        total_online += online
        total_all += total
        cat_id = row["expense__category_id"]
        display.append(
            {
                "category_id": cat_id,
                "category_name": row["expense__category_name_snapshot"] or "Unspecified",
                "cash": cash,
                "online": online,
                "total": total,
                "payment_count": row["payment_count"],
                "url": (
                    f"{reverse('expense_list')}?status=APPROVED&category={cat_id}"
                    if cat_id
                    else reverse("expense_list")
                ),
            }
        )
    activity = payment_activity_for_period(user, period)
    return {
        "rows": display,
        "cash": quantize_money(total_cash),
        "online": quantize_money(total_online),
        "total": quantize_money(total_all),
        "valid_posted_amount": activity.valid_posted_amount,
        "reversal_adjustment_amount": activity.reversal_adjustment_amount,
        "gross_recorded_amount": activity.gross_recorded_amount,
        "net_adjusted_amount": activity.net_adjusted_amount,
        "period": period,
        "date_basis": "Actual payment_date (POSTED); reversals by reversed_at date",
        "empty": not display,
        "reports_url": f"{reverse('expense_reports')}?report=payment_mode&period=TODAY",
    }


def _category_display_rows(user, month_filters: dict) -> tuple[list[dict], dict | None]:
    rows = category_obligation_report(user, filters=month_filters)
    list_url = reverse("expense_list")
    prepared = []
    for row in rows:
        prepared.append(
            {
                **row,
                "approved_amount": quantize_money(row["approved_amount"]),
                "url": (
                    f"{list_url}?status=APPROVED&category={row['category_id']}"
                    if row.get("category_id")
                    else f"{list_url}?status=APPROVED"
                ),
            }
        )
    if len(prepared) <= CATEGORY_DISPLAY_LIMIT:
        return prepared, None
    head = prepared[: CATEGORY_DISPLAY_LIMIT - 1]
    tail = prepared[CATEGORY_DISPLAY_LIMIT - 1 :]
    other_amount = quantize_money(sum((r["approved_amount"] for r in tail), ZERO))
    other_count = sum(int(r["expense_count"]) for r in tail)
    other = {
        "category_id": None,
        "category_name": "Other Categories",
        "expense_count": other_count,
        "approved_amount": other_amount,
        "url": f"{reverse('expense_reports')}?report=category&period=THIS_MONTH",
        "is_other": True,
    }
    return head + [other], other


def _recent_expenses(user) -> list[dict]:
    qs = annotate_register_money(
        scoped_expenses_qs(user)
        .select_related("centre", "category")
        .order_by("-created_at", "-id")
    )
    items = []
    for exp in qs[:RECENT_EXPENSE_LIMIT]:
        items.append(
            {
                "id": exp.pk,
                "expense_number": exp.expense_number or "—",
                "title": exp.title,
                "centre_name": exp.centre_name_snapshot or (
                    exp.centre.name if exp.centre_id else "—"
                ),
                "category_name": exp.category_name_snapshot or "—",
                "amount": quantize_money(exp.amount),
                "approval_status": exp.approval_status,
                "approval_status_label": exp.get_approval_status_display(),
                "payment_status": register_payment_status_label(exp),
                "url": reverse("expense_detail", kwargs={"pk": exp.pk}),
            }
        )
    return items


def build_expense_dashboard_context(user=None, *, as_of: date | None = None) -> dict:
    """Return expense dashboard keys for merge into Operations Dashboard."""
    if user is None or not can_view_expenses(user):
        return _empty_context()

    today = as_of or business_today()
    month_period = resolve_report_period(preset=PERIOD_THIS_MONTH, as_of=today)
    today_period = resolve_report_period(preset=PERIOD_TODAY, as_of=today)
    six_period = _six_month_period(as_of=today)
    month_filters = {
        "expense_date_from": month_period.start,
        "expense_date_to": month_period.end,
    }

    # Current-month activity (expense_date cohort for obligations; payment_date for payments).
    month_obligations = current_approved_obligations(user, filters=month_filters)
    month_payments = payment_activity_for_period(user, month_period)
    # Current balances (no month cohort) — DE05.
    current_balances = current_approved_obligations(user, filters=None)
    ops = operational_counts(user, filters=None)
    retro_amount = _retrospective_pending_amount(user)

    list_url = reverse("expense_list")
    reports_url = reverse("expense_reports")
    pending_url = reverse("expense_pending_list")

    financial_cards = [
        _money_card(
            key="approved_obligations_month",
            label="Approved Obligations",
            amount=month_obligations.approved_amount,
            icon="bi-clipboard-check",
            tone="info",
            url=(
                f"{list_url}?status=APPROVED"
                f"&expense_date_from={month_period.start.isoformat()}"
                f"&expense_date_to={month_period.end.isoformat()}"
            ),
            hint=f"Expense date · {month_period.label}",
        ),
        _money_card(
            key="valid_payments_month",
            label="Valid Recorded Payments",
            amount=month_payments.valid_posted_amount,
            icon="bi-cash-coin",
            tone="success",
            url=f"{reports_url}?report=payment_mode&period=THIS_MONTH",
            hint=f"Actual payment date · {month_period.label}",
        ),
        _money_card(
            key="vendor_payables",
            label="Vendor Payables",
            amount=current_balances.vendor_payable,
            icon="bi-building",
            tone="warning",
            url=f"{reports_url}?report=payables&payable_kind=VENDOR&period=THIS_MONTH",
            hint=f"Current as of {today.isoformat()}",
        ),
        _money_card(
            key="reimbursement_payables",
            label="Reimbursement Payables",
            amount=current_balances.reimbursement_payable,
            icon="bi-person-badge",
            tone="warning",
            url=f"{reports_url}?report=reimbursement&period=THIS_MONTH",
            hint=f"Current as of {today.isoformat()}",
        ),
        _money_card(
            key="pending_approval",
            label="Pending Approval",
            amount=ops["pending_approval_amount"],
            icon="bi-hourglass-split",
            tone="danger",
            url=pending_url,
            hint=f"{ops['pending_approval_count']} expense(s) · not obligations",
        ),
        _money_card(
            key="retrospective_pending",
            label="Recognition Pending",
            amount=retro_amount,
            icon="bi-clock-history",
            tone="primary",
            url=f"{reports_url}?report=retrospective&period=THIS_MONTH",
            hint="Approved ORG_ALREADY_PAID awaiting recognition payment",
        ),
    ]

    action_cards = [
        _count_card(
            key="action_pending_approval",
            label="Pending Approvals",
            count=ops["pending_approval_count"],
            icon="bi-hourglass-split",
            tone="danger",
            url=pending_url,
            hint="Expenses awaiting approval",
        ),
        _count_card(
            key="action_vendor_payables",
            label="Vendor Payable Expenses",
            count=_payable_expense_count(
                user, funding=Expense.FundingClassification.ORG_OBLIGATION
            ),
            icon="bi-building",
            tone="warning",
            url=f"{reports_url}?report=payables&payable_kind=VENDOR&period=THIS_MONTH",
            hint="Approved vendor obligations with balance",
        ),
        _count_card(
            key="action_reimbursements",
            label="Pending Reimbursements",
            count=_payable_expense_count(
                user, funding=Expense.FundingClassification.EMPLOYEE_FUNDED
            ),
            icon="bi-person-badge",
            tone="warning",
            url=f"{reports_url}?report=payables&payable_kind=REIMBURSEMENT&period=THIS_MONTH",
            hint="Approved reimbursement claims with balance",
        ),
        _count_card(
            key="action_retrospective",
            label="Recognition Pending",
            count=ops["retrospective_recognition_pending_count"],
            icon="bi-clock-history",
            tone="primary",
            url=f"{reports_url}?report=retrospective&period=THIS_MONTH",
            hint="Retrospective recognition expenses",
        ),
    ]

    if can_view_recurring_expenses(user):
        recurring = recurring_expense_report(user)
        recurring_list = reverse("recurring_expense_list")
        action_cards.extend(
            [
                _count_card(
                    key="action_recurring_due_today",
                    label="Recurring Due Today",
                    count=int(recurring.get("due_today") or 0),
                    icon="bi-calendar-event",
                    tone="info",
                    url=f"{recurring_list}?due=DUE_TODAY",
                    hint="Ungenerated occurrences due today",
                ),
                _count_card(
                    key="action_recurring_overdue",
                    label="Recurring Overdue",
                    count=int(recurring.get("overdue") or 0),
                    icon="bi-exclamation-triangle",
                    tone="danger",
                    url=f"{recurring_list}?due=OVERDUE",
                    hint="Ungenerated overdue occurrences",
                ),
                _count_card(
                    key="action_recurring_upcoming",
                    label="Upcoming Recurring (30d)",
                    count=int(recurring.get("upcoming_30") or 0),
                    icon="bi-calendar-week",
                    tone="success",
                    url=f"{recurring_list}?due=UPCOMING",
                    hint="Planning occurrences — estimates excluded from totals",
                ),
            ]
        )
    else:
        recurring = {}

    monthly_rows = monthly_analysis(user, six_period)
    category_rows, category_other = _category_display_rows(user, month_filters)
    today_payments = _todays_payments_by_category(user, today_period)
    mode_rows = [
        r for r in payment_mode_report(user, today_period) if r["mode"] != "_TOTAL"
    ]
    recent = _recent_expenses(user)

    anomaly_count = int(ops.get("anomaly_count") or 0)
    anomaly_hint = ""
    if anomaly_count:
        anomaly_hint = (
            f"{anomaly_count} financial integrity exception(s) visible in reports. "
            "Balances are not silently clamped."
        )

    return {
        "expense_overview_available": True,
        "expense_action_centre_available": True,
        "expense_as_of": today,
        "expense_as_of_label": f"As of {today.isoformat()} (Asia/Kolkata)",
        "expense_period_label": month_period.label,
        "expense_timezone_name": month_period.timezone_name,
        "expense_financial_cards": financial_cards,
        "expense_action_centre": action_cards,
        "expense_monthly_trend": monthly_rows,
        "expense_category_rows": category_rows,
        "expense_category_other": category_other,
        "expense_today_payments": today_payments,
        "expense_today_mode_rows": mode_rows,
        "expense_reversal_month": {
            "gross": month_payments.gross_recorded_amount,
            "valid": month_payments.valid_posted_amount,
            "reversals": month_payments.reversal_adjustment_amount,
            "net": month_payments.net_adjusted_amount,
            "hint": (
                "Gross by payment_date; reversals by reversed_at date; "
                "accounting corrections only (not cash returned)."
            ),
            "url": f"{reports_url}?report=reversals&period=THIS_MONTH",
        },
        "expense_recent": recent,
        "expense_anomaly_count": anomaly_count,
        "expense_anomaly_hint": anomaly_hint,
        "expense_historical_balance_limitation": (
            "Historical as-of payable balances are not reconstructed. "
            "Payable cards show current balances as of the business date."
        ),
        "expense_reports_url": f"{reports_url}?report=overview&period=THIS_MONTH",
        "expense_query_budget_delta": EXPENSE_DASHBOARD_QUERY_BUDGET,
        # Internal reconciliation hooks for tests.
        "_month_obligations": month_obligations,
        "_month_payments": month_payments,
        "_current_balances": current_balances,
        "_ops": ops,
        "_retro_amount": retro_amount,
        "_recurring": recurring,
        "_month_period": month_period,
        "_today_period": today_period,
        "_six_period": six_period,
    }
