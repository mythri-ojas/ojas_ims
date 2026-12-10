"""Unified Financial Overview for Operations Dashboard (P020-B5 / C92).

Presentation-only: organizes accepted B1–B4 metric envelopes for the dashboard.
Does not recalculate money. Read-only GET. No permission expansion.
"""

from __future__ import annotations

from decimal import Decimal

from django.urls import reverse

from apps.core.centre_memberships import get_authorized_centres
from common.money import format_inr
from common.permissions import (
    can_view_expenses,
    can_view_faculty_compensation_reports,
    can_view_fee_dues,
    can_view_payment_details,
)

from .expense_report_periods import (
    DEFAULT_PERIOD,
    PERIOD_CUSTOM,
    PERIOD_FINANCIAL_YEAR,
    PERIOD_LAST_MONTH,
    PERIOD_THIS_MONTH,
    PERIOD_THIS_WEEK,
    PERIOD_TODAY,
)
from .fee_followups import business_today
from .services import quantize_money
from .unified_financial_activity import monthly_activity_series
from .unified_financial_centres import centre_comparison_report
from .unified_financial_reporting import (
    ZERO,
    CentreScopeMode,
    MetricAvailability,
    ReasonCode,
    evaluate_metric,
    resolve_auth_context,
    resolve_date_context,
)

# Budget delta for documentation; actual CaptureQueriesContext measured in B5 tests.
UNIFIED_DASHBOARD_QUERY_BUDGET = 220

PERIOD_CHOICES = (
    (PERIOD_TODAY, "Today"),
    (PERIOD_THIS_WEEK, "This Week"),
    (PERIOD_THIS_MONTH, "This Month"),
    (PERIOD_LAST_MONTH, "Last Month"),
    (PERIOD_FINANCIAL_YEAR, "Financial Year"),
    (PERIOD_CUSTOM, "Custom Date Range"),
)


def _empty():
    return {
        "unified_finance_overview_available": False,
        "unified_finance_section_visible": False,
        "unified_period_preset": PERIOD_THIS_MONTH,
        "unified_period_label": "",
        "unified_as_of_label": "",
        "unified_scope_label": "",
        "unified_centre_choices": [],
        "unified_selected_centre_id": "",
        "unified_custom_start": "",
        "unified_custom_end": "",
        "unified_activity_cards": [],
        "unified_balance_cards": [],
        "unified_recv_distribution": None,
        "unified_payable_breakdown": [],
        "unified_exception_cards": [],
        "unified_trend_months": [],
        "unified_trend_label": "",
        "unified_centre_comparison": None,
        "unified_action_centre": [],
        "unified_action_centre_available": False,
        "unified_period_choices": [
            {"value": v, "label": lab} for v, lab in PERIOD_CHOICES
        ],
        "unified_diff_caption": (
            "Recorded collection–outflow difference is a movement figure only — "
            "not earnings, bank balance, or cash available."
        ),
        "unified_query_budget_delta": 0,
    }


def _parse_centre_ids(raw: str | None, user) -> set[int] | None:
    """Return selected centre ids, None for all-authorized/org default, or empty set if denied."""
    if raw is None or raw == "" or raw == "all":
        return None
    try:
        cid = int(raw)
    except (TypeError, ValueError):
        return set()  # invalid → fail closed via empty unauthorized
    auth_ids = {c.pk for c in get_authorized_centres(user)}
    if cid not in auth_ids:
        return set()  # unauthorized
    return {cid}


def _card_from_envelope(
    env,
    *,
    key: str,
    label: str,
    icon: str,
    tone: str,
    url: str = "",
    hint: str = "",
    scope_hint: str = "",
):
    """Map MetricEnvelope → dashboard card. Restricted cards omitted by caller."""
    avail = env.availability
    if avail == MetricAvailability.RESTRICTED:
        return None
    if avail in (
        MetricAvailability.UNAVAILABLE,
        MetricAvailability.INTEGRITY_ERROR,
        MetricAvailability.DEFERRED,
    ):
        reason = env.message or "Unavailable"
        if avail == MetricAvailability.DEFERRED:
            reason = "Deferred"
        return {
            "key": key,
            "label": label,
            "icon": icon,
            "tone": "secondary",
            "kind": "unavailable",
            "available": False,
            "value": "—",
            "amount": None,
            "count": None,
            "url": "",
            "hint": reason,
            "scope_hint": scope_hint,
            "clickable": False,
        }
    # AVAILABLE
    if env.unit == "count" or (env.amount is None and env.count is not None):
        display = str(env.count if env.count is not None else 0)
        kind = "count"
    else:
        amount = env.amount if env.amount is not None else ZERO
        display = format_inr(amount)
        kind = "money"
    return {
        "key": key,
        "label": label,
        "icon": icon,
        "tone": tone,
        "kind": kind,
        "available": True,
        "value": display,
        "amount": env.amount,
        "count": env.count,
        "url": url,
        "hint": hint,
        "scope_hint": scope_hint,
        "clickable": bool(url),
    }


def _safe_reverse(name: str, fallback: str = "") -> str:
    try:
        return reverse(name)
    except Exception:  # noqa: BLE001
        return fallback


def build_unified_financial_dashboard_context(
    user=None,
    *,
    period_preset: str | None = None,
    custom_start: str | None = None,
    custom_end: str | None = None,
    centre_raw: str | None = None,
    fee_dues_ctx: dict | None = None,
    expense_dash_ctx: dict | None = None,
    faculty_comp_dash_ctx: dict | None = None,
):
    """Build template context for Unified Financial Overview + Action Centre."""
    ctx = _empty()
    if user is None or not getattr(user, "is_authenticated", False):
        return ctx

    can_any = (
        can_view_payment_details(user)
        or can_view_fee_dues(user)
        or can_view_expenses(user)
        or can_view_faculty_compensation_reports(user)
    )
    if not can_any:
        return ctx

    ctx["unified_finance_section_visible"] = True
    preset = (period_preset or PERIOD_THIS_MONTH).strip() or PERIOD_THIS_MONTH
    if preset not in dict(PERIOD_CHOICES):
        preset = PERIOD_THIS_MONTH

    start = end = None
    if preset == PERIOD_CUSTOM:
        from datetime import date as date_cls

        try:
            start = date_cls.fromisoformat((custom_start or "").strip())
            end = date_cls.fromisoformat((custom_end or "").strip())
        except ValueError:
            preset = PERIOD_THIS_MONTH
            start = end = None

    selected = _parse_centre_ids(centre_raw, user)
    # Unauthorized selection: show section with denied banner, no amounts for Centre metrics
    centre_denied = centre_raw not in (None, "", "all") and selected == set()

    eval_kwargs: dict = {"preset": preset}
    if start and end:
        eval_kwargs["start"] = start
        eval_kwargs["end"] = end
    if selected:
        eval_kwargs["selected_centre_ids"] = selected

    auth = resolve_auth_context(
        user, selected_centre_ids=selected if selected else None
    )
    try:
        date_ctx = resolve_date_context(
            preset=preset, start=start, end=end, as_of=business_today()
        )
    except Exception:  # noqa: BLE001
        date_ctx = resolve_date_context(preset=PERIOD_THIS_MONTH)

    ctx["unified_period_preset"] = preset
    ctx["unified_period_label"] = date_ctx.period.label
    ctx["unified_as_of_label"] = f"Current as of {date_ctx.as_of.isoformat()} · IST"
    ctx["unified_custom_start"] = start.isoformat() if start else ""
    ctx["unified_custom_end"] = end.isoformat() if end else ""
    ctx["unified_centre_choices"] = [
        {"id": c.pk, "code": c.code, "name": c.name}
        for c in get_authorized_centres(user)
    ]
    ctx["unified_selected_centre_id"] = (
        str(next(iter(selected))) if selected else ("denied" if centre_denied else "all")
    )

    if auth.centre_scope_mode == CentreScopeMode.SELECTED and selected:
        c = next((x for x in ctx["unified_centre_choices"] if x["id"] in selected), None)
        ctx["unified_scope_label"] = (
            f"Selected Centre: {c['name']}" if c else "Selected Centre"
        )
    elif auth.org_wide_centre_access:
        ctx["unified_scope_label"] = "Organization-wide (Director/Admin Centre scope)"
    elif auth.centre_scope_mode == CentreScopeMode.ALL_AUTHORIZED:
        ctx["unified_scope_label"] = "All authorized Centres"
    else:
        ctx["unified_scope_label"] = "Authorized financial scope"

    if centre_denied:
        ctx["unified_finance_overview_available"] = True
        ctx["unified_scope_label"] = "Centre selection denied"
        ctx["unified_activity_cards"] = [
            {
                "key": "centre_denied",
                "label": "Centre selection",
                "icon": "bi-shield-x",
                "tone": "danger",
                "kind": "unavailable",
                "available": False,
                "value": "—",
                "amount": None,
                "url": "",
                "hint": "Selected Centre is not authorized.",
                "scope_hint": "",
                "clickable": False,
            }
        ]
        ctx["unified_query_budget_delta"] = 2
        return ctx

    fee_dues_url = _safe_reverse("fee_dues_list")
    expense_reports_url = _safe_reverse("expense_reports")
    fc_reports_url = _safe_reverse("faculty_compensation_reports")
    fc_outstanding_url = _safe_reverse("faculty_compensation_outstanding_list")
    # P020-B6 exact report destinations (preserve filters via GET).
    from .unified_financial_reports import unified_finance_report_url

    centre_param = (
        str(next(iter(selected))) if selected else "all"
    )
    period_kwargs = {
        "period": preset,
        "uf_start": start.isoformat() if start else "",
        "uf_end": end.isoformat() if end else "",
        "centre": centre_param,
    }
    stu_collections_url = unified_finance_report_url("student_collections", **period_kwargs)
    exp_payments_url = unified_finance_report_url("expense_payments", **period_kwargs)
    fc_payouts_url = unified_finance_report_url("faculty_payouts", **period_kwargs)
    outflows_url = unified_finance_report_url("outflows", **period_kwargs)
    overview_url = unified_finance_report_url("overview", **period_kwargs)
    receivables_url = unified_finance_report_url("receivables", **period_kwargs)
    payables_url = unified_finance_report_url("payables", **period_kwargs)
    exceptions_url = unified_finance_report_url("exceptions", **period_kwargs)

    # --- Activity (period) ---
    # Student metrics: org-level only when no Centre selection (FI17).
    stu_kwargs = dict(eval_kwargs)
    if selected:
        # Still evaluate with selection → unavailable envelopes for student.
        pass

    activity_specs = [
        ("UF-STU-VALID", "Valid Student Collections", "bi-cash-coin", "success", stu_collections_url, "Organization-level student finance"),
        ("UF-EXP-VALID", "Valid Ordinary Expense Payments", "bi-receipt", "primary", exp_payments_url, "Centre-scoped expense"),
        ("UF-FC-VALID", "Valid Faculty Payouts", "bi-person-badge", "info", fc_payouts_url, "Centre-scoped faculty"),
        ("UF-OUT-VALID", "Total Valid Recorded Outflows", "bi-arrow-up-right-circle", "primary", outflows_url, "Expense + faculty when compatible"),
        ("UF-DIFF-CO", "Recorded Collection–Outflow Difference", "bi-diagram-3", "warning", overview_url, "Not earnings / not bank balance"),
    ]
    shared = {"auth": auth, "date_ctx": date_ctx}
    if selected:
        shared["selected_centre_ids"] = selected

    activity_cards = []
    for mid, label, icon, tone, url, scope_h in activity_specs:
        env = evaluate_metric(user, mid, **shared)
        card = _card_from_envelope(
            env, key=mid, label=label, icon=icon, tone=tone, url=url if env.availability == MetricAvailability.AVAILABLE else "",
            hint=date_ctx.period.label, scope_hint=scope_h,
        )
        if card:
            activity_cards.append(card)
    ctx["unified_activity_cards"] = activity_cards

    # --- Current balances (as-of; period filters ignored by balance evaluators) ---
    balance_specs = [
        ("UF-STU-RECV", "Current Student Fee Receivables", "bi-wallet2", "danger", receivables_url, "Organization-level · current as-of"),
        ("UF-EXP-VENDOR", "Current Vendor Payables", "bi-building", "warning", payables_url, "Centre-scoped · current as-of"),
        ("UF-EXP-REIMB", "Current Employee Reimbursement Payables", "bi-person", "warning", payables_url, "Centre-scoped · current as-of"),
        ("UF-FC-PAY", "Current Faculty Compensation Payables", "bi-person-workspace", "warning", payables_url, "Centre-scoped · current as-of"),
        ("UF-PAY-TOTAL", "Total Current Payables", "bi-cash-stack", "danger", payables_url, "Vendor + reimb + faculty when compatible"),
    ]
    balance_cards = []
    balance_envs = {}
    for mid, label, icon, tone, url, scope_h in balance_specs:
        env = evaluate_metric(user, mid, **shared)
        balance_envs[mid] = env
        card = _card_from_envelope(
            env, key=mid, label=label, icon=icon, tone=tone,
            url=url if env.availability == MetricAvailability.AVAILABLE else "",
            hint=ctx["unified_as_of_label"], scope_hint=scope_h,
        )
        if card:
            balance_cards.append(card)
    ctx["unified_balance_cards"] = balance_cards

    # Receivables distribution (org-level only when student available without Centre slice)
    recv = balance_envs.get("UF-STU-RECV") or evaluate_metric(user, "UF-STU-RECV", **shared)
    if recv.availability == MetricAvailability.AVAILABLE and not selected:
        segments = []
        for mid, lab, tone in (
            ("UF-STU-OD", "Confirmed Overdue", "danger"),
            ("UF-STU-DUE-TODAY", "Due Today", "warning"),
            ("UF-STU-UPCOMING", "Upcoming Scheduled", "info"),
            ("UF-STU-UNSCHED", "Unscheduled", "secondary"),
            ("UF-STU-REVIEW", "Schedule Review Required", "warning"),
        ):
            env = evaluate_metric(user, mid, **shared)
            if env.availability == MetricAvailability.AVAILABLE and env.amount is not None:
                segments.append(
                    {
                        "key": mid,
                        "label": lab,
                        "amount": env.amount,
                        "display": format_inr(env.amount),
                        "tone": tone,
                        "url": fee_dues_url,
                    }
                )
        part = quantize_money(sum((s["amount"] for s in segments), ZERO))
        ctx["unified_recv_distribution"] = {
            "total": recv.amount,
            "total_display": format_inr(recv.amount),
            "segments": segments,
            "reconciles": part == recv.amount,
            "empty": recv.amount == ZERO,
            "scope_label": "Organization-level student receivables",
        }

    payable_keys = ("UF-EXP-VENDOR", "UF-EXP-REIMB", "UF-FC-PAY", "UF-PAY-TOTAL")
    ctx["unified_payable_breakdown"] = [
        c for c in balance_cards if c["key"] in payable_keys
    ]

    # Exceptions
    exc_cards = []
    for mid, label, icon, url in (
        ("UF-EXP-PEND", "Pending Expense Approvals", "bi-hourglass-split", exceptions_url),
        ("UF-FC-PEND", "Pending Faculty Entitlement Approvals", "bi-hourglass", exceptions_url),
        ("UF-EXP-RETRO", "Retrospective Recognition Pending", "bi-journal-check", exceptions_url),
    ):
        env = evaluate_metric(user, mid, **shared)
        card = _card_from_envelope(
            env, key=mid, label=label, icon=icon, tone="secondary",
            url=url if env.availability == MetricAvailability.AVAILABLE else "",
            hint="Not included in current approved payables",
            scope_hint="Workflow / exception",
        )
        if card:
            exc_cards.append(card)
    ctx["unified_exception_cards"] = exc_cards

    # Trends — last 6 months to as_of (labelled independently of selected period)
    ctx["unified_trend_label"] = (
        f"Six calendar months through {date_ctx.as_of.isoformat()} (valid POSTED activity)"
    )
    trend_auth = auth
    months = []
    if auth.can_view_student_finance and not selected:
        stu_series = monthly_activity_series(
            domain="student", user=user, auth=trend_auth, months=6, as_of=date_ctx.as_of
        )
    else:
        stu_series = []
    if auth.can_view_expense_finance and auth.centre_scope_mode != CentreScopeMode.NONE:
        exp_series = monthly_activity_series(
            domain="expense", user=user, auth=trend_auth, months=6, as_of=date_ctx.as_of
        )
    else:
        exp_series = []
    if auth.can_view_faculty_finance and auth.centre_scope_mode != CentreScopeMode.NONE:
        fc_series = monthly_activity_series(
            domain="faculty", user=user, auth=trend_auth, months=6, as_of=date_ctx.as_of
        )
    else:
        fc_series = []

    # Align by month label from expense or student series
    base = exp_series or fc_series or stu_series
    for i, row in enumerate(base):
        label = row.get("label") or row.get("month") or str(i)
        stu_amt = stu_series[i]["valid_amount"] if i < len(stu_series) else None
        exp_amt = exp_series[i]["valid_amount"] if i < len(exp_series) else None
        fc_amt = fc_series[i]["valid_amount"] if i < len(fc_series) else None
        out_amt = None
        if exp_amt is not None and fc_amt is not None:
            out_amt = quantize_money(exp_amt + fc_amt)
        max_amt = max(
            [a for a in (stu_amt, exp_amt, fc_amt, out_amt) if a is not None] or [ZERO]
        )
        def _pct(a):
            if a is None or max_amt <= ZERO:
                return 0
            return int(min(100, round(float(a / max_amt) * 100)))

        months.append(
            {
                "label": label,
                "student": stu_amt,
                "student_display": format_inr(stu_amt) if stu_amt is not None else "—",
                "expense": exp_amt,
                "expense_display": format_inr(exp_amt) if exp_amt is not None else "—",
                "faculty": fc_amt,
                "faculty_display": format_inr(fc_amt) if fc_amt is not None else "—",
                "outflow": out_amt,
                "outflow_display": format_inr(out_amt) if out_amt is not None else "—",
                "student_pct": _pct(stu_amt),
                "expense_pct": _pct(exp_amt),
                "faculty_pct": _pct(fc_amt),
                "outflow_pct": _pct(out_amt),
            }
        )
    ctx["unified_trend_months"] = months

    # Centre comparison — explicit GET selection, or scoped ALL_AUTHORIZED ≤5.
    # Never auto-load for ORG_WIDE (Director/Admin) without selection (N×metric cost).
    if auth.can_view_expense_finance or auth.can_view_faculty_finance:
        if auth.centre_scope_mode != CentreScopeMode.NONE:
            cmp_selected: set[int] | None = None
            if selected and len(selected) <= 5:
                cmp_selected = selected
            elif (
                auth.centre_scope_mode == CentreScopeMode.ALL_AUTHORIZED
                and 0 < len(auth.selected_centre_ids) <= 5
            ):
                cmp_selected = set(auth.selected_centre_ids)
            run_comparison = bool(cmp_selected)
            if not run_comparison:
                if auth.centre_scope_mode == CentreScopeMode.ORG_WIDE:
                    reason = (
                        "Select a Centre (or up to five Centres) to load "
                        "Centre comparison."
                    )
                elif selected and len(selected) > 5:
                    reason = "Select up to five Centres to load Centre comparison."
                else:
                    reason = "No authorized Centres for comparison."
                ctx["unified_centre_comparison"] = {
                    "available": False,
                    "reason": reason,
                    "rows": [],
                }
            else:
                cmp = centre_comparison_report(
                    user,
                    selected_centre_ids=cmp_selected,
                    preset=preset,
                    start=start,
                    end=end,
                    as_of=date_ctx.as_of,
                    metric_ids=(
                        "UF-EXP-VALID",
                        "UF-FC-VALID",
                        "UF-OUT-VALID",
                        "UF-PAY-TOTAL",
                    ),
                )
                if isinstance(cmp, dict):
                    ctx["unified_centre_comparison"] = {
                        "available": False,
                        "reason": cmp.get("message", "Unavailable"),
                        "rows": [],
                    }
                else:
                    rows = []
                    for row in cmp.rows:
                        exp = row.metrics.get("UF-EXP-VALID")
                        fc = row.metrics.get("UF-FC-VALID")
                        out = row.metrics.get("UF-OUT-VALID")
                        pay = row.metrics.get("UF-PAY-TOTAL")
                        exp_a = (
                            exp.amount
                            if exp and exp.availability == MetricAvailability.AVAILABLE.value
                            else None
                        )
                        fc_a = (
                            fc.amount
                            if fc and fc.availability == MetricAvailability.AVAILABLE.value
                            else None
                        )
                        max_bar = max(
                            [a for a in (exp_a, fc_a) if a is not None] or [ZERO]
                        )

                        def bar_pct(a, ceiling=max_bar):
                            if a is None or ceiling <= ZERO:
                                return 0
                            return int(min(100, round(float(a / ceiling) * 100)))

                        rows.append(
                            {
                                "centre_id": row.centre_id,
                                "centre_code": row.centre_code,
                                "centre_name": row.centre_name,
                                "expense": exp_a,
                                "expense_display": format_inr(exp_a)
                                if exp_a is not None
                                else "—",
                                "faculty": fc_a,
                                "faculty_display": format_inr(fc_a)
                                if fc_a is not None
                                else "—",
                                "outflow": out.amount
                                if out
                                and out.availability == MetricAvailability.AVAILABLE.value
                                else None,
                                "outflow_display": (
                                    format_inr(out.amount)
                                    if out
                                    and out.availability
                                    == MetricAvailability.AVAILABLE.value
                                    and out.amount is not None
                                    else "—"
                                ),
                                "payables": pay.amount
                                if pay
                                and pay.availability == MetricAvailability.AVAILABLE.value
                                else None,
                                "payables_display": (
                                    format_inr(pay.amount)
                                    if pay
                                    and pay.availability
                                    == MetricAvailability.AVAILABLE.value
                                    and pay.amount is not None
                                    else "—"
                                ),
                                "expense_pct": bar_pct(exp_a),
                                "faculty_pct": bar_pct(fc_a),
                            }
                        )
                    ctx["unified_centre_comparison"] = {
                        "available": True,
                        "reconciles": cmp.reconciles,
                        "period_label": date_ctx.period.label,
                        "as_of_label": ctx["unified_as_of_label"],
                        "rows": rows,
                        "student_note": (
                            "Student Centre collections/receivables are unavailable "
                            "without reliable Centre attribution (FI17)."
                        ),
                    }

    # Financial Action Centre — reuse already-built domain action lists (no re-aggregation).
    actions = []
    fee = fee_dues_ctx or {}
    if fee.get("fee_dues_followup_centre_available"):
        for card in fee.get("fee_dues_action_centre") or []:
            actions.append(
                {
                    **card,
                    "group": "Student Fee Actions",
                    "scope_hint": "Organization-level fee follow-up workflow",
                }
            )
    exp = expense_dash_ctx or {}
    if exp.get("expense_action_centre_available"):
        for card in exp.get("expense_action_centre") or []:
            actions.append(
                {
                    **card,
                    "group": "Expense Actions",
                    "scope_hint": "Centre-scoped expense workflow",
                }
            )
    fc = faculty_comp_dash_ctx or {}
    if fc.get("faculty_comp_action_centre_available"):
        for card in fc.get("faculty_comp_action_centre") or []:
            actions.append(
                {
                    **card,
                    "group": "Faculty Compensation Actions",
                    "scope_hint": "Centre-scoped faculty workflow",
                }
            )
    ctx["unified_action_centre"] = actions
    ctx["unified_action_centre_available"] = bool(actions)
    ctx["unified_finance_overview_available"] = True
    ctx["unified_query_budget_delta"] = UNIFIED_DASHBOARD_QUERY_BUDGET
    return ctx
