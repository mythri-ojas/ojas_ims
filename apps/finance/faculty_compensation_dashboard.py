"""Faculty Compensation Overview for Operations Dashboard (P019-B6).

Reuses B5 reporting helpers. Unauthorized viewers receive unavailable
sections (not ₹0). EX20: never mutates finance; never merges into Expense.
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from decimal import Decimal

from django.db.models import Count, DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django.urls import reverse

from common.money import format_inr
from common.permissions import can_view_faculty_compensation_reports

from .expense_report_periods import (
    PERIOD_CUSTOM,
    PERIOD_THIS_MONTH,
    ReportPeriod,
    resolve_report_period,
)
from .faculty_compensation_reports import (
    HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED,
    current_approved_obligations,
    monthly_analysis,
    payout_activity_for_period,
    scoped_entitlements_qs,
    scoped_payouts_qs,
)
from .fee_followups import business_today
from .models import FacultyCompensationEntitlement, FacultyCompensationPayout
from .services import quantize_money

ZERO = Decimal("0.00")
MONEY = DecimalField(max_digits=14, decimal_places=2)
MONTHLY_TREND_MONTHS = 6
TOP_FACULTY_LIMIT = 5
FACULTY_DASHBOARD_QUERY_BUDGET = 45


def _top_outstanding_faculty(user, *, limit: int = TOP_FACULTY_LIMIT) -> list[dict]:
    """Compact top-N by current outstanding without per-faculty N+1 settlement counts."""
    approved_qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
    )
    approved_rows = {
        r["faculty_id"]: r
        for r in approved_qs.values("faculty_id", "faculty_name_snapshot")
        .annotate(
            approved_amount=Coalesce(
                Sum("calculated_amount"), Value(ZERO), output_field=MONEY
            )
        )
    }
    paid_rows = {
        r["faculty_id_snapshot"]: quantize_money(r["paid"] or ZERO)
        for r in scoped_payouts_qs(user)
        .filter(
            status=FacultyCompensationPayout.Status.POSTED,
            entitlement_id__in=approved_qs.values("pk"),
        )
        .values("faculty_id_snapshot")
        .annotate(paid=Sum("amount"))
    }
    rows = []
    for faculty_id, row in approved_rows.items():
        approved_amount = quantize_money(row["approved_amount"] or ZERO)
        valid_paid = paid_rows.get(faculty_id, ZERO)
        outstanding = quantize_money(approved_amount - valid_paid)
        if outstanding <= ZERO:
            continue
        rows.append(
            {
                "faculty_id": faculty_id,
                "faculty_name": row["faculty_name_snapshot"],
                "approved_amount": approved_amount,
                "valid_paid_amount": valid_paid,
                "outstanding_amount": outstanding,
            }
        )
    rows.sort(key=lambda r: (-r["outstanding_amount"], r["faculty_name"], r["faculty_id"]))
    return rows[:limit]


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
        "faculty_comp_overview_available": False,
        "faculty_comp_action_centre_available": False,
        "faculty_comp_as_of": None,
        "faculty_comp_as_of_label": "",
        "faculty_comp_period_label": "",
        "faculty_comp_timezone_name": "Asia/Kolkata",
        "faculty_comp_financial_cards": [],
        "faculty_comp_action_centre": [],
        "faculty_comp_monthly_trend": [],
        "faculty_comp_settlement_distribution": None,
        "faculty_comp_reversal_month": None,
        "faculty_comp_top_faculty": [],
        "faculty_comp_reports_url": "",
        "faculty_comp_historical_as_of_deferred": True,
        "faculty_comp_query_budget_delta": 0,
    }


def _month_approved_activity(user, period: ReportPeriod) -> tuple[int, Decimal]:
    """Entitlements whose approval event falls in the activity period."""
    qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED,
        approved_at__date__gte=period.start,
        approved_at__date__lte=period.end,
    )
    agg = qs.aggregate(
        count=Count("id"),
        amount=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
    )
    return int(agg["count"] or 0), quantize_money(agg["amount"] or ZERO)


def build_faculty_compensation_dashboard_context(
    user=None, *, as_of: date | None = None
) -> dict:
    if user is None or not can_view_faculty_compensation_reports(user):
        return _empty_context()

    today = as_of or business_today()
    month_period = resolve_report_period(preset=PERIOD_THIS_MONTH, as_of=today)
    six_period = _six_month_period(as_of=today)

    current = current_approved_obligations(user, filters=None)
    month_activity = payout_activity_for_period(user, month_period)
    month_approved_count, month_approved_amount = _month_approved_activity(
        user, month_period
    )
    monthly_rows = monthly_analysis(
        user, six_period, filters=None, months=MONTHLY_TREND_MONTHS
    )

    ent_url = reverse("faculty_compensation_entitlement_list")
    outstanding_url = reverse("faculty_compensation_outstanding_list")
    reports_url = reverse("faculty_compensation_reports")
    payout_url = reverse("faculty_compensation_payout_list")

    financial_cards = [
        _money_card(
            key="fc_approved_month",
            label="Approved Compensation (month)",
            amount=month_approved_amount,
            icon="bi-clipboard-check",
            tone="info",
            url=f"{reports_url}?report=overview&period=THIS_MONTH",
            hint=(
                f"Approval date · {month_period.label} · "
                f"{month_approved_count} entitlement(s)"
            ),
        ),
        _money_card(
            key="fc_valid_payouts_month",
            label="Valid Faculty Payouts (month)",
            amount=month_activity.valid_posted_amount,
            icon="bi-cash-coin",
            tone="success",
            url=f"{reports_url}?report=payment_mode&period=THIS_MONTH",
            hint=f"Actual payout date · POSTED · {month_period.label}",
        ),
        _money_card(
            key="fc_current_outstanding",
            label="Current Outstanding",
            amount=current.outstanding_amount,
            icon="bi-exclamation-circle",
            tone="warning",
            url=outstanding_url,
            hint=f"Current as of {today.isoformat()} (IST) · not period activity",
        ),
        _money_card(
            key="fc_pending_approval",
            label="Pending Approval",
            amount=current.pending_approval_amount,
            icon="bi-hourglass-split",
            tone="danger",
            url=f"{ent_url}?status=PENDING_APPROVAL",
            hint=(
                f"{current.pending_approval_count} entitlement(s) · "
                "not approved obligations"
            ),
        ),
        _count_card(
            key="fc_unpaid_count",
            label="Unpaid Entitlements",
            count=current.unpaid_count,
            icon="bi-circle",
            tone="warning",
            url=f"{ent_url}?status=APPROVED&settlement_status=UNPAID",
            hint="Current approved · no valid POSTED payout",
        ),
        _count_card(
            key="fc_partial_count",
            label="Partially Paid Entitlements",
            count=current.partially_paid_count,
            icon="bi-pie-chart",
            tone="primary",
            url=f"{ent_url}?status=APPROVED&settlement_status=PARTIALLY_PAID",
            hint="Current approved · partial settlement",
        ),
    ]

    action_cards = [
        _count_card(
            key="fc_action_pending",
            label="Pending Approvals",
            count=current.pending_approval_count,
            icon="bi-hourglass-split",
            tone="danger",
            url=f"{ent_url}?status=PENDING_APPROVAL",
            hint="Entitlements awaiting approval",
        ),
        _count_card(
            key="fc_action_unpaid",
            label="Unpaid Approved",
            count=current.unpaid_count,
            icon="bi-circle",
            tone="warning",
            url=f"{ent_url}?status=APPROVED&settlement_status=UNPAID",
            hint="Approved with zero valid paid",
        ),
        _count_card(
            key="fc_action_partial",
            label="Partially Paid",
            count=current.partially_paid_count,
            icon="bi-pie-chart",
            tone="primary",
            url=f"{ent_url}?status=APPROVED&settlement_status=PARTIALLY_PAID",
            hint="Approved with outstanding balance",
        ),
        _count_card(
            key="fc_action_reversals",
            label="Reversals This Month",
            count=month_activity.reversal_count,
            icon="bi-arrow-counterclockwise",
            tone="info",
            url=f"{reports_url}?report=reversals&period=THIS_MONTH",
            hint="By reversal date · not cash refunds",
        ),
    ]

    approved = current.approved_amount
    settled = current.valid_paid_amount
    outstanding = current.outstanding_amount
    reconciles = quantize_money(settled + outstanding) == approved
    if approved > ZERO:
        settled_pct = float(settled / approved * 100)
        outstanding_pct = float(outstanding / approved * 100)
    else:
        settled_pct = 0.0
        outstanding_pct = 0.0
    distribution = {
        "approved": approved,
        "settled": settled,
        "outstanding": outstanding,
        "reconciles": reconciles,
        "empty": approved == ZERO,
        "settled_percent": settled_pct,
        "outstanding_percent": outstanding_pct,
        "as_of": today,
        "date_basis": "Current approved entitlements (not month activity)",
        "segments": [
            {
                "key": "settled",
                "label": "Valid settled",
                "amount": settled,
                "percent": settled_pct,
                "tone": "success",
                "url": f"{reports_url}?report=overview",
            },
            {
                "key": "outstanding",
                "label": "Outstanding",
                "amount": outstanding,
                "percent": outstanding_pct,
                "tone": "warning",
                "url": outstanding_url,
            },
        ],
    }

    top_faculty = []
    for row in _top_outstanding_faculty(user, limit=TOP_FACULTY_LIMIT):
        top_faculty.append(
            {
                **row,
                "url": (
                    f"{ent_url}?status=APPROVED&outstanding_only=1"
                    f"&q={row['faculty_name']}"
                ),
            }
        )

    return {
        "faculty_comp_overview_available": True,
        "faculty_comp_action_centre_available": True,
        "faculty_comp_as_of": today,
        "faculty_comp_as_of_label": f"Current balances as of {today.isoformat()} (IST)",
        "faculty_comp_period_label": month_period.label,
        "faculty_comp_timezone_name": "Asia/Kolkata",
        "faculty_comp_financial_cards": financial_cards,
        "faculty_comp_action_centre": action_cards,
        "faculty_comp_monthly_trend": monthly_rows,
        "faculty_comp_settlement_distribution": distribution,
        "faculty_comp_reversal_month": {
            "gross": month_activity.gross_recorded_amount,
            "valid": month_activity.valid_posted_amount,
            "reversals": month_activity.reversal_adjustment_amount,
            "net": month_activity.net_adjusted_amount,
            "count": month_activity.reversal_count,
            "url": f"{reports_url}?report=reversals&period=THIS_MONTH",
            "hint": "Reversal adjustments are not cash refunds",
        },
        "faculty_comp_top_faculty": top_faculty,
        "faculty_comp_top_faculty_limit": TOP_FACULTY_LIMIT,
        "faculty_comp_reports_url": reports_url,
        "faculty_comp_outstanding_url": outstanding_url,
        "faculty_comp_payout_url": payout_url,
        "faculty_comp_historical_as_of_deferred": (
            not HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED
        ),
        "faculty_comp_query_budget_delta": FACULTY_DASHBOARD_QUERY_BUDGET,
    }
