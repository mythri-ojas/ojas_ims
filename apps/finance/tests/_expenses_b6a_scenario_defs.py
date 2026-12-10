"""Scenario registry for P018-B6A expense register and reports acceptance matrix."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.urls import reverse

from apps.finance.expense_report_periods import (
    PERIOD_CUSTOM,
    PERIOD_FINANCIAL_YEAR,
    PERIOD_LAST_MONTH,
    PERIOD_THIS_MONTH,
    PERIOD_THIS_WEEK,
    PERIOD_TODAY,
)


def build_b6_scenarios():
    reg: list[tuple[str, str, object]] = []
    seq = 0

    def add(title, fn):
        nonlocal seq
        seq += 1
        reg.append((f"B6-{seq:03d}", title, fn))

    finance_pkg = None

    def fp():
        nonlocal finance_pkg
        if finance_pkg is None:
            from apps import finance as finance_pkg_mod

            finance_pkg = finance_pkg_mod
        return finance_pkg

    report_fns = (
        "current_approved_obligations",
        "payment_activity_for_period",
        "financial_overview",
        "category_obligation_report",
        "centre_obligation_report",
        "monthly_analysis",
        "vendor_obligation_report",
        "payment_mode_report",
        "outstanding_payables_queryset",
        "approval_status_report",
        "reversal_register_qs",
        "reimbursement_report",
        "retrospective_report",
        "recurring_expense_report",
        "operational_counts",
        "approved_amount_no_join_multiply",
        "scoped_expenses_qs",
        "scoped_payments_qs",
        "apply_expense_report_filters",
        "annotate_register_money",
        "register_payment_status_label",
        "detect_payment_anomalies",
        "aging_bucket",
    )

    # --- ARC: architecture / modules ---
    add(
        "ARC expense_reports module import",
        lambda ctx: ctx.assert_true(ctx.import_expense_reports()),
    )
    add(
        "ARC expense_report_periods module import",
        lambda ctx: ctx.assert_true(ctx.import_expense_report_periods()),
    )
    add(
        "ARC expense_report_views module import",
        lambda ctx: ctx.assert_true(ctx.import_expense_report_views()),
    )
    add(
        "ARC forms_expense_reports AdvancedExpenseFilterForm",
        lambda ctx: ctx.assert_true(ctx.has_advanced_expense_filter_form()),
    )
    add(
        "ARC expense_listing filtered_expenses",
        lambda ctx: ctx.assert_true(ctx.has_filtered_expenses()),
    )
    for fn_name in report_fns:
        add(
            f"ARC expense_reports.{fn_name}",
            lambda ctx, fn_name=fn_name: ctx.assert_true(ctx.has_report_fn(fn_name)),
        )
    add(
        "ARC migration 0018 depends on 0017",
        lambda ctx: ctx.assert_migration_depends(
            "finance",
            "0018_recurring_expense_foundation",
            "finance",
            "0017_expense_payment_foundation",
        ),
    )
    add(
        "ARC finance latest migration is 0018 recurring",
        lambda ctx: ctx.assert_true(ctx.latest_finance_migration_is_0018()),
    )
    add(
        "ARC makemigrations check no model drift",
        lambda ctx: ctx.assert_makemigrations_no_drift(),
    )
    add(
        "ARC B6 read-only views use GET only decorator",
        lambda ctx: ctx.assert_true(ctx.expense_reports_get_only()),
    )

    period_fns = (
        "resolve_report_period",
        "indian_financial_year_bounds",
        "week_bounds_monday",
        "month_bounds",
        "last_month_bounds",
    )
    for fn_name in period_fns:
        add(
            f"ARC expense_report_periods.{fn_name}",
            lambda ctx, fn_name=fn_name: ctx.assert_true(ctx.has_period_fn(fn_name)),
        )

    # --- DAT: period presets and business dates ---
    for preset in (
        PERIOD_TODAY,
        PERIOD_THIS_WEEK,
        PERIOD_THIS_MONTH,
        PERIOD_LAST_MONTH,
        PERIOD_FINANCIAL_YEAR,
        PERIOD_CUSTOM,
    ):
        add(
            f"DAT resolve_report_period preset {preset}",
            lambda ctx, preset=preset: ctx.run_dat(preset),
        )

    for month in range(1, 13):
        add(
            f"DAT indian FY bounds month {month}",
            lambda ctx, month=month: ctx.assert_fy_bounds_month(month),
        )

    for month in range(1, 13):
        add(
            f"DAT month_bounds starts first day month {month}",
            lambda ctx, month=month: ctx.assert_month_bounds_first(month),
        )

    for weekday in range(7):
        add(
            f"DAT week_bounds Monday anchor weekday {weekday}",
            lambda ctx, weekday=weekday: ctx.assert_week_bounds(weekday),
        )

    for day in (1, 15, 28):
        add(
            f"DAT ReportPeriod.contains mid-month day {day}",
            lambda ctx, day=day: ctx.assert_period_contains(day),
        )

    add("DAT custom end before start rejected", lambda ctx: ctx.run_dat("custom_invalid"))
    add(
        "DAT THIS_MONTH ends at as_of not month end",
        lambda ctx: ctx.run_dat("this_month_cap"),
    )

    # --- ORM: snapshot shapes / report row keys ---
    for field in (
        "approved_count",
        "approved_amount",
        "vendor_payable",
        "reimbursement_payable",
        "combined_payable",
        "retrospective_pending_count",
        "as_of",
    ):
        add(
            f"ORM ObligationSnapshot field {field}",
            lambda ctx, field=field: ctx.assert_obligation_field(field),
        )

    for field in (
        "valid_posted_amount",
        "valid_posted_count",
        "gross_recorded_amount",
        "gross_recorded_count",
        "reversal_adjustment_amount",
        "reversal_count",
        "net_adjusted_amount",
        "period",
    ):
        add(
            f"ORM PaymentActivitySnapshot field {field}",
            lambda ctx, field=field: ctx.assert_payment_activity_field(field),
        )

    for key in (
        "period",
        "obligations",
        "payments",
        "operational",
        "historical_balance_limitation",
        "as_of",
    ):
        add(
            f"ORM financial_overview key {key}",
            lambda ctx, key=key: ctx.assert_overview_key(key),
        )

    for key in (
        "pending_approval_count",
        "draft_count",
        "rejected_count",
        "cancelled_count",
        "retrospective_recognition_pending_count",
        "anomaly_count",
    ):
        add(
            f"ORM operational_counts key {key}",
            lambda ctx, key=key: ctx.assert_operational_key(key),
        )

    add(
        "ORM category obligation row keys",
        lambda ctx: ctx.assert_category_row_keys(),
    )
    add(
        "ORM recurring report exclusion_note present",
        lambda ctx: ctx.assert_recurring_report_note(),
    )

    # --- UI / NAV: routes ---
    add(
        "UI expense reports route",
        lambda ctx: ctx.assert_true(reverse("expense_reports").endswith("/expenses/reports/")),
    )
    add(
        "UI expense list register route",
        lambda ctx: ctx.assert_true(reverse("expense_list").endswith("/expenses/")),
    )

    report_slugs = (
        "overview",
        "category",
        "centre",
        "monthly",
        "vendor",
        "payables",
        "payment_mode",
        "approval",
        "reversals",
        "reimbursement",
        "retrospective",
        "recurring",
    )
    for slug in report_slugs:
        add(
            f"NAV report tab {slug} HTTP 200 director",
            lambda ctx, slug=slug: ctx.assert_report_http(slug),
        )

    nav_drilldowns = (
        ("approved", "status=APPROVED"),
        ("pending", "status=PENDING_APPROVAL"),
        ("unpaid", "status=APPROVED&payment_status=UNPAID"),
        ("reimbursement", "funding_classification=EMPLOYEE_FUNDED"),
        ("retrospective", "funding_classification=ORG_ALREADY_PAID"),
    )
    for label, qs in nav_drilldowns:
        add(
            f"NAV register drilldown {label}",
            lambda ctx, qs=qs: ctx.assert_list_drilldown(qs),
        )

    # --- PER: permissions ---
    per_view = (
        ("director", True),
        ("admin", True),
        ("manager", True),
        ("finance", True),
        ("counsellor", False),
    )
    for role, expected in per_view:
        add(
            f"PER can_view_expenses {role}={expected}",
            lambda ctx, role=role, expected=expected: ctx.assert_view_expenses(role, expected),
        )

    for role, expected in (
        ("director", True),
        ("admin", True),
        ("manager", False),
        ("finance", False),
        ("counsellor", False),
    ):
        add(
            f"PER org_wide centre access {role}={expected}",
            lambda ctx, role=role, expected=expected: ctx.assert_org_wide(role, expected),
        )

    for role in ("director", "admin", "manager", "finance"):
        add(
            f"PER reports workspace allowed {role}",
            lambda ctx, role=role: ctx.assert_reports_status(role, 200),
        )
    add(
        "PER counsellor reports workspace denied",
        lambda ctx: ctx.assert_reports_status("counsellor", 403),
    )

    # --- SEC: centre isolation ---
    sec_cases = (
        ("manager centre B absent in centre report", "centre_iso_service"),
        ("manager HTTP centre report hides B", "centre_iso_http"),
        ("manager scoped obligations exclude B", "obligation_iso"),
        ("anonymous reports redirect login", "anon_reports"),
        ("counsellor register list 403", "counsellor_list"),
    )
    for title, action in sec_cases:
        add(f"SEC {title}", lambda ctx, action=action: ctx.run_sec(action))

    # --- REG: advanced register ---
    reg_cases = (
        ("payment_mode filter UPI semantics", "payment_mode_filter"),
        ("origin RECURRING filter field", "origin_field"),
        ("filtered_expenses respects scope", "filtered_scope"),
        ("parse_expense_filters valid", "parse_filters"),
        ("register status label unpaid", "status_unpaid"),
        ("register status label fully paid", "status_paid"),
    )
    for title, action in reg_cases:
        add(f"REG {title}", lambda ctx, action=action: ctx.run_reg(action))

    # --- RPT: report services ---
    rpt_cases = (
        ("category breakdown totals", "category"),
        ("centre breakdown rows", "centre"),
        ("vendor report rows", "vendor"),
        ("payment mode period totals", "payment_mode"),
        ("approval status buckets", "approval"),
        ("reimbursement dict", "reimbursement"),
        ("retrospective dict", "retrospective"),
        ("recurring active sum", "recurring"),
        ("reversal register queryset", "reversals"),
        ("payables queryset unpaid", "payables"),
        ("monthly analysis separate series", "monthly"),
        ("aging bucket helper", "aging"),
    )
    for title, action in rpt_cases:
        add(f"RPT {title}", lambda ctx, action=action: ctx.run_rpt(action))

    # --- FIN: reconciliation and guards ---
    fin_cases = [
        ("mandatory reconciliation example", "reconciliation"),
        ("join multiplication guard", "join_guard"),
        ("recurring estimates excluded from obligations", "recurring_exclude"),
        ("combined payable equals vendor plus reimb", "combined_formula"),
        ("valid posted separate from approved amount", "ex17_separate"),
        ("cross month reversal activity semantics", "reversal_period"),
        ("partial payment vendor payable", "partial_payable"),
        ("reverse restores payable", "reverse_payable"),
        ("financial overview obligations snapshot", "overview_obl"),
        ("payment activity net adjusted formula", "net_adjusted"),
    ]
    for title, action in fin_cases:
        add(f"FIN {title}", lambda ctx, action=action: ctx.run_fin(action))

    # --- ER decision traceability ---
    er_symbols = (
        ("docs/EXPENSE_SECURITY_PERMISSION_MATRIX.md", "D-P018-31"),
        ("docs/EXPENSE_IMPLEMENTATION_PLAN.md", "P018-B6"),
        ("apps/finance/expense_reports.py", "exclusion_note"),
        ("apps/finance/expense_reports.py", "historical_balance_limitation"),
        ("docs/EXPENSE_MANAGEMENT_SPECIFICATION.md", "EX17"),
    )
    for path, symbol in er_symbols:
        add(
            f"ER decision symbol {symbol}",
            lambda ctx, path=path, symbol=symbol: ctx.assert_file_contains(path, symbol),
        )

    # --- FIN amount spot checks (bulk) ---
    base = Decimal("100.00")
    for n in range(50):
        amount = base + Decimal(n)
        add(
            f"FIN approved obligation amount spot {n}",
            lambda ctx, amount=amount: ctx.assert_approved_obligation_amount(amount),
        )

    return reg


B6_SCENARIOS = build_b6_scenarios()