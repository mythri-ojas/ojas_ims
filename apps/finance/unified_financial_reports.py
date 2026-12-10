"""Consolidated financial reports orchestration (P020-B6 / C94).

Presentation + population helpers only. Reuses B1–B5 evaluate_metric /
activity / balance / Centre services. Read-only. No migration. No exports.
"""

from __future__ import annotations

from decimal import Decimal
from urllib.parse import urlencode

from django.db.models import Q
from django.urls import reverse

from apps.core.centre_memberships import get_authorized_centres
from common.choices import PaymentMode, PaymentStatus
from common.money import format_inr
from common.pagination import paginate_queryset
from common.permissions import (
    can_view_expenses,
    can_view_faculty_compensation_reports,
    can_view_fee_dues,
    can_view_payment_details,
)

from .expense_report_periods import (
    PERIOD_CUSTOM,
    PERIOD_FINANCIAL_YEAR,
    PERIOD_LAST_MONTH,
    PERIOD_THIS_MONTH,
    PERIOD_THIS_WEEK,
    PERIOD_TODAY,
)
from .expense_reports import scoped_payments_qs as expense_scoped_payments_qs
from .faculty_compensation_reports import scoped_payouts_qs as faculty_scoped_payouts_qs
from .fee_followups import business_today
from .models import ExpensePayment, FacultyCompensationPayout, Payment
from .services import quantize_money
from .unified_financial_activity import (
    monthly_activity_series,
    valid_payment_mode_breakdown_student,
)
from .unified_financial_centres import centre_comparison_report
from .unified_financial_reporting import (
    ZERO,
    CentreScopeMode,
    MetricAvailability,
    evaluate_metric,
    resolve_auth_context,
    resolve_date_context,
)

REPORT_PAGE_SIZE = 20

REPORT_OVERVIEW = "overview"
REPORT_STUDENT = "student_collections"
REPORT_EXPENSE = "expense_payments"
REPORT_FACULTY = "faculty_payouts"
REPORT_OUTFLOWS = "outflows"
REPORT_REVERSALS = "reversals"
REPORT_RECEIVABLES = "receivables"
REPORT_PAYABLES = "payables"
REPORT_CENTRES = "centres"
REPORT_MONTHLY = "monthly"
REPORT_PAYMENT_MODE = "payment_mode"
REPORT_EXCEPTIONS = "exceptions"

REPORT_CHOICES = (
    (REPORT_OVERVIEW, "Consolidated Overview"),
    (REPORT_STUDENT, "Student Collections"),
    (REPORT_EXPENSE, "Ordinary Expense Payments"),
    (REPORT_FACULTY, "Faculty Payouts"),
    (REPORT_OUTFLOWS, "Recorded Outflows"),
    (REPORT_REVERSALS, "Reversal Adjustments"),
    (REPORT_RECEIVABLES, "Current Receivables"),
    (REPORT_PAYABLES, "Current Payables"),
    (REPORT_CENTRES, "Centre Comparison"),
    (REPORT_MONTHLY, "Monthly Activity"),
    (REPORT_PAYMENT_MODE, "Payment Mode Analysis"),
    (REPORT_EXCEPTIONS, "Financial Exceptions"),
)

PERIOD_CHOICES = (
    (PERIOD_TODAY, "Today"),
    (PERIOD_THIS_WEEK, "This Week"),
    (PERIOD_THIS_MONTH, "This Month"),
    (PERIOD_LAST_MONTH, "Last Month"),
    (PERIOD_FINANCIAL_YEAR, "Financial Year"),
    (PERIOD_CUSTOM, "Custom Date Range"),
)


def can_view_unified_finance_reports(user) -> bool:
    """Any independently authorized financial domain grants workspace entry."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    return (
        can_view_payment_details(user)
        or can_view_fee_dues(user)
        or can_view_expenses(user)
        or can_view_faculty_compensation_reports(user)
    )


def unified_finance_report_url(report: str = REPORT_OVERVIEW, **params) -> str:
    query = {"report": report, **{k: v for k, v in params.items() if v not in (None, "")}}
    return f"{reverse('unified_finance_reports')}?{urlencode(query)}"


def _parse_centre(raw, user):
    if raw is None or raw == "" or raw == "all":
        return None
    try:
        cid = int(raw)
    except (TypeError, ValueError):
        return set()
    auth_ids = {c.pk for c in get_authorized_centres(user)}
    if cid not in auth_ids:
        return set()
    return {cid}


def _envelope_card(env, *, key, label, hint="", scope_hint=""):
    if env.availability == MetricAvailability.RESTRICTED:
        return None
    if env.availability != MetricAvailability.AVAILABLE:
        return {
            "key": key,
            "label": label,
            "available": False,
            "value": "—",
            "amount": None,
            "count": env.count,
            "hint": env.message or "Unavailable",
            "scope_hint": scope_hint,
        }
    if env.unit == "count" or (env.amount is None and env.count is not None):
        display = str(env.count if env.count is not None else 0)
    else:
        display = format_inr(env.amount if env.amount is not None else ZERO)
    return {
        "key": key,
        "label": label,
        "available": True,
        "value": display,
        "amount": env.amount,
        "count": env.count,
        "hint": hint,
        "scope_hint": scope_hint,
    }


def _search_filter_payment_qs(qs, q: str):
    q = (q or "").strip()
    if not q:
        return qs
    return qs.filter(
        Q(admission__admission_number__icontains=q)
        | Q(admission__student_name__icontains=q)
        | Q(external_reference__icontains=q)
    )


def student_valid_payments_qs(date_ctx, *, search=""):
    period = date_ctx.period
    qs = (
        Payment.objects.filter(
            status=PaymentStatus.POSTED,
            payment_date__gte=period.start,
            payment_date__lte=period.end,
        )
        .select_related("admission", "admission__course", "batch_at_payment")
        .order_by("-payment_date", "-id")
    )
    return _search_filter_payment_qs(qs, search)


def student_reversal_qs(date_ctx, *, search=""):
    qs = (
        Payment.objects.filter(
            status=PaymentStatus.REVERSED,
            reversed_at__gte=date_ctx.aware_start,
            reversed_at__lt=date_ctx.aware_end_exclusive,
        )
        .select_related("admission", "reversed_by")
        .order_by("-reversed_at", "-id")
    )
    return _search_filter_payment_qs(qs, search)


def expense_valid_payments_qs(user, auth, date_ctx, *, search=""):
    period = date_ctx.period
    qs = expense_scoped_payments_qs(user, status=ExpensePayment.Status.POSTED)
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        qs = qs.filter(centre_id_snapshot__in=auth.selected_centre_ids)
    qs = qs.filter(payment_date__gte=period.start, payment_date__lte=period.end)
    q = (search or "").strip()
    if q:
        qs = qs.filter(
            Q(expense__expense_number__icontains=q)
            | Q(expense__title__icontains=q)
            | Q(expense__vendor_name__icontains=q)
            | Q(transaction_reference__icontains=q)
        )
    return qs.select_related("expense", "expense__category", "expense__centre").order_by(
        "-payment_date", "-id"
    )


def expense_reversal_qs(user, auth, date_ctx, *, search=""):
    qs = expense_scoped_payments_qs(user, status=ExpensePayment.Status.REVERSED)
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        qs = qs.filter(centre_id_snapshot__in=auth.selected_centre_ids)
    qs = qs.filter(
        reversed_at__gte=date_ctx.aware_start,
        reversed_at__lt=date_ctx.aware_end_exclusive,
    )
    q = (search or "").strip()
    if q:
        qs = qs.filter(
            Q(expense__expense_number__icontains=q) | Q(expense__title__icontains=q)
        )
    return qs.select_related("expense", "reversed_by").order_by("-reversed_at", "-id")


def faculty_valid_payouts_qs(user, auth, date_ctx, *, search=""):
    period = date_ctx.period
    qs = faculty_scoped_payouts_qs(user, status=FacultyCompensationPayout.Status.POSTED)
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        qs = qs.filter(centre_id__in=auth.selected_centre_ids)
    qs = qs.filter(payment_date__gte=period.start, payment_date__lte=period.end)
    q = (search or "").strip()
    if q:
        qs = qs.filter(
            Q(entitlement__agreement__faculty__name__icontains=q)
            | Q(payout_number__icontains=q)
            | Q(transaction_reference__icontains=q)
        )
    return qs.select_related(
        "entitlement",
        "entitlement__agreement",
        "entitlement__agreement__faculty",
        "entitlement__agreement__centre",
        "entitlement__agreement__course",
    ).order_by("-payment_date", "-id")


def faculty_reversal_qs(user, auth, date_ctx, *, search=""):
    qs = faculty_scoped_payouts_qs(user, status=FacultyCompensationPayout.Status.REVERSED)
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        qs = qs.filter(centre_id__in=auth.selected_centre_ids)
    qs = qs.filter(
        reversed_at__gte=date_ctx.aware_start,
        reversed_at__lt=date_ctx.aware_end_exclusive,
    )
    q = (search or "").strip()
    if q:
        qs = qs.filter(
            Q(entitlement__agreement__faculty__name__icontains=q)
            | Q(payout_number__icontains=q)
        )
    return qs.select_related(
        "entitlement__agreement__faculty", "reversed_by"
    ).order_by("-reversed_at", "-id")


def aggregate_money(qs, field="amount") -> Decimal:
    from django.db.models import Sum

    total = qs.aggregate(total=Sum(field)).get("total")
    return quantize_money(total or ZERO)


def drilldown_mapping() -> dict[str, dict]:
    """Metric ID → B6 report destination metadata (exact populations)."""
    return {
        "UF-STU-VALID": {
            "report": REPORT_STUDENT,
            "domain": "student",
            "date_basis": "payment_date",
            "lifecycle": "POSTED",
        },
        "UF-EXP-VALID": {
            "report": REPORT_EXPENSE,
            "domain": "expense",
            "date_basis": "payment_date",
            "lifecycle": "POSTED",
        },
        "UF-FC-VALID": {
            "report": REPORT_FACULTY,
            "domain": "faculty",
            "date_basis": "payment_date",
            "lifecycle": "POSTED",
        },
        "UF-OUT-VALID": {
            "report": REPORT_OUTFLOWS,
            "domain": "combined",
            "date_basis": "payment_date",
            "lifecycle": "POSTED",
        },
        "UF-DIFF-CO": {
            "report": REPORT_OVERVIEW,
            "domain": "combined",
            "date_basis": "period",
            "lifecycle": "POSTED",
        },
        "UF-STU-RECV": {
            "report": REPORT_RECEIVABLES,
            "domain": "student",
            "date_basis": "current_as_of",
            "lifecycle": "current",
        },
        "UF-EXP-VENDOR": {
            "report": REPORT_PAYABLES,
            "domain": "expense",
            "date_basis": "current_as_of",
            "lifecycle": "current",
            "kind": "vendor",
        },
        "UF-EXP-REIMB": {
            "report": REPORT_PAYABLES,
            "domain": "expense",
            "date_basis": "current_as_of",
            "lifecycle": "current",
            "kind": "reimb",
        },
        "UF-FC-PAY": {
            "report": REPORT_PAYABLES,
            "domain": "faculty",
            "date_basis": "current_as_of",
            "lifecycle": "current",
            "kind": "faculty",
        },
        "UF-PAY-TOTAL": {
            "report": REPORT_PAYABLES,
            "domain": "combined",
            "date_basis": "current_as_of",
            "lifecycle": "current",
        },
        "UF-EXP-PEND": {
            "report": REPORT_EXCEPTIONS,
            "domain": "expense",
            "date_basis": "workflow",
            "lifecycle": "pending",
        },
        "UF-FC-PEND": {
            "report": REPORT_EXCEPTIONS,
            "domain": "faculty",
            "date_basis": "workflow",
            "lifecycle": "pending",
        },
        "UF-EXP-RETRO": {
            "report": REPORT_EXCEPTIONS,
            "domain": "expense",
            "date_basis": "workflow",
            "lifecycle": "retrospective",
        },
    }


def build_unified_financial_report_context(
    request=None,
    user=None,
    *,
    report: str | None = None,
    period_preset: str | None = None,
    custom_start: str | None = None,
    custom_end: str | None = None,
    centre_raw: str | None = None,
    search: str | None = None,
    domain: str | None = None,
):
    """Build template context for Finance Reports workspace."""
    user = user or (getattr(request, "user", None) if request else None)
    empty = {
        "unified_reports_available": False,
        "page_title": "Finance Reports",
        "report": REPORT_OVERVIEW,
        "report_choices": list(REPORT_CHOICES),
        "period_choices": [{"value": v, "label": lab} for v, lab in PERIOD_CHOICES],
    }
    if not can_view_unified_finance_reports(user):
        return empty

    report = (report or REPORT_OVERVIEW).strip() or REPORT_OVERVIEW
    if report not in dict(REPORT_CHOICES):
        report = REPORT_OVERVIEW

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

    selected = _parse_centre(centre_raw, user)
    centre_denied = centre_raw not in (None, "", "all") and selected == set()

    auth = resolve_auth_context(
        user, selected_centre_ids=selected if selected else None
    )
    try:
        date_ctx = resolve_date_context(
            preset=preset, start=start, end=end, as_of=business_today()
        )
    except Exception:  # noqa: BLE001
        date_ctx = resolve_date_context(preset=PERIOD_THIS_MONTH)

    shared = {"auth": auth, "date_ctx": date_ctx}
    if selected:
        shared["selected_centre_ids"] = selected

    ctx = {
        **empty,
        "unified_reports_available": True,
        "report": report,
        "period_preset": preset,
        "period_label": date_ctx.period.label,
        "as_of_label": f"Current as of {date_ctx.as_of.isoformat()} · IST",
        "custom_start": start.isoformat() if start else "",
        "custom_end": end.isoformat() if end else "",
        "centre_choices": [
            {"id": c.pk, "code": c.code, "name": c.name}
            for c in get_authorized_centres(user)
        ],
        "selected_centre_id": (
            str(next(iter(selected))) if selected else ("denied" if centre_denied else "all")
        ),
        "search": (search or "").strip(),
        "domain": (domain or "").strip(),
        "centre_denied": centre_denied,
        "can_student": auth.can_view_student_finance or can_view_fee_dues(user),
        "can_expense": auth.can_view_expense_finance,
        "can_faculty": auth.can_view_faculty_finance,
        "diff_caption": (
            "Recorded collection–outflow difference is a movement figure only — "
            "not earnings, bank balance, or cash available."
        ),
        "cross_domain_approach": (
            "Separate authorized domain tabs with reconciled combined totals; "
            "no invented general-ledger register."
        ),
        "page_obj": None,
        "rows": [],
        "population_total": ZERO,
        "population_count": 0,
        "cards": [],
        "monthly_rows": [],
        "mode_rows": [],
        "centre_comparison": None,
        "exception_cards": [],
        "drilldown_map": drilldown_mapping(),
    }

    if auth.centre_scope_mode == CentreScopeMode.SELECTED and selected:
        c = next((x for x in ctx["centre_choices"] if x["id"] in selected), None)
        ctx["scope_label"] = f"Selected Centre: {c['name']}" if c else "Selected Centre"
    elif auth.org_wide_centre_access:
        ctx["scope_label"] = "Organization-wide (Director/Admin Centre scope)"
    elif auth.centre_scope_mode == CentreScopeMode.ALL_AUTHORIZED:
        ctx["scope_label"] = "All authorized Centres"
    else:
        ctx["scope_label"] = "Authorized financial scope"

    if centre_denied:
        ctx["scope_label"] = "Centre selection denied"
        ctx["cards"] = [
            {
                "key": "denied",
                "label": "Centre selection",
                "available": False,
                "value": "—",
                "hint": "Selected Centre is not authorized.",
                "scope_hint": "",
            }
        ]
        return ctx

    # --- Overview cards ---
    overview_specs = [
        ("UF-STU-VALID", "Valid Student Collections", "Organization-level · period"),
        ("UF-EXP-VALID", "Valid Ordinary Expense Payments", "Centre-scoped · period"),
        ("UF-FC-VALID", "Valid Faculty Payouts", "Centre-scoped · period"),
        ("UF-OUT-VALID", "Total Valid Recorded Outflows", "Compatible combined · period"),
        ("UF-DIFF-CO", "Recorded Collection–Outflow Difference", "Compatible only"),
        ("UF-STU-RECV", "Current Student Fee Receivables", "Organization-level · current"),
        ("UF-EXP-VENDOR", "Current Vendor Payables", "Centre-scoped · current"),
        ("UF-EXP-REIMB", "Current Employee Reimbursement Payables", "Centre-scoped · current"),
        ("UF-FC-PAY", "Current Faculty Compensation Payables", "Centre-scoped · current"),
        ("UF-PAY-TOTAL", "Total Current Payables", "Compatible combined · current"),
    ]
    cards = []
    for mid, label, scope_h in overview_specs:
        env = evaluate_metric(user, mid, **shared)
        card = _envelope_card(
            env, key=mid, label=label, hint=date_ctx.period.label if "period" in scope_h else ctx["as_of_label"],
            scope_hint=scope_h,
        )
        if card:
            meta = drilldown_mapping().get(mid, {})
            card["url"] = (
                unified_finance_report_url(
                    meta.get("report", REPORT_OVERVIEW),
                    period=preset,
                    uf_start=ctx["custom_start"],
                    uf_end=ctx["custom_end"],
                    centre=ctx["selected_centre_id"] if ctx["selected_centre_id"] not in ("all", "denied") else "all",
                    kind=meta.get("kind", ""),
                )
                if env.availability == MetricAvailability.AVAILABLE
                else ""
            )
            cards.append(card)
    ctx["overview_cards"] = cards

    if report == REPORT_OVERVIEW:
        ctx["cards"] = cards
        exc = []
        for mid, label in (
            ("UF-EXP-PEND", "Pending Expense Approvals"),
            ("UF-FC-PEND", "Pending Faculty Entitlement Approvals"),
            ("UF-EXP-RETRO", "Retrospective Recognition Pending"),
        ):
            env = evaluate_metric(user, mid, **shared)
            card = _envelope_card(env, key=mid, label=label, hint="Not included in current payables")
            if card:
                exc.append(card)
        ctx["exception_cards"] = exc
        return ctx

    if report == REPORT_STUDENT:
        if not (auth.can_view_student_finance or can_view_fee_dues(user)):
            ctx["cards"] = [{"key": "restricted", "label": "Student collections", "available": False, "value": "—", "hint": "Restricted", "scope_hint": ""}]
            return ctx
        if selected:
            ctx["cards"] = [{"key": "fi17", "label": "Student collections", "available": False, "value": "—", "hint": "Centre-sliced student activity unavailable (FI17)", "scope_hint": ""}]
            return ctx
        qs = student_valid_payments_qs(date_ctx, search=ctx["search"])
        ctx["population_total"] = aggregate_money(qs)
        ctx["population_count"] = qs.count()
        env = evaluate_metric(user, "UF-STU-VALID", **shared)
        ctx["metric_reconciles"] = (
            env.availability == MetricAvailability.AVAILABLE
            and env.amount == ctx["population_total"]
        )
        if request is not None:
            page = paginate_queryset(request, qs, per_page=REPORT_PAGE_SIZE)
            ctx["page_obj"] = page
            ctx["rows"] = list(page.object_list)
        return ctx

    if report == REPORT_EXPENSE:
        if not auth.can_view_expense_finance:
            ctx["cards"] = [{"key": "restricted", "label": "Expense payments", "available": False, "value": "—", "hint": "Restricted", "scope_hint": ""}]
            return ctx
        qs = expense_valid_payments_qs(user, auth, date_ctx, search=ctx["search"])
        ctx["population_total"] = aggregate_money(qs)
        ctx["population_count"] = qs.count()
        env = evaluate_metric(user, "UF-EXP-VALID", **shared)
        ctx["metric_reconciles"] = (
            env.availability == MetricAvailability.AVAILABLE
            and env.amount == ctx["population_total"]
        )
        if request is not None:
            page = paginate_queryset(request, qs, per_page=REPORT_PAGE_SIZE)
            ctx["page_obj"] = page
            ctx["rows"] = list(page.object_list)
        return ctx

    if report == REPORT_FACULTY:
        if not auth.can_view_faculty_finance:
            ctx["cards"] = [{"key": "restricted", "label": "Faculty payouts", "available": False, "value": "—", "hint": "Restricted", "scope_hint": ""}]
            return ctx
        qs = faculty_valid_payouts_qs(user, auth, date_ctx, search=ctx["search"])
        ctx["population_total"] = aggregate_money(qs)
        ctx["population_count"] = qs.count()
        env = evaluate_metric(user, "UF-FC-VALID", **shared)
        ctx["metric_reconciles"] = (
            env.availability == MetricAvailability.AVAILABLE
            and env.amount == ctx["population_total"]
        )
        if request is not None:
            page = paginate_queryset(request, qs, per_page=REPORT_PAGE_SIZE)
            ctx["page_obj"] = page
            ctx["rows"] = list(page.object_list)
        return ctx

    if report == REPORT_OUTFLOWS:
        # Separate domain populations + reconciled combined metric (not a merged ledger).
        out_env = evaluate_metric(user, "UF-OUT-VALID", **shared)
        card = _envelope_card(
            out_env,
            key="UF-OUT-VALID",
            label="Total Valid Recorded Outflows",
            hint=date_ctx.period.label,
            scope_hint="Expense + faculty when compatible",
        )
        ctx["cards"] = [card] if card else []
        ctx["outflow_available"] = out_env.availability == MetricAvailability.AVAILABLE
        parts = []
        total = ZERO
        count = 0
        if auth.can_view_expense_finance:
            eqs = expense_valid_payments_qs(user, auth, date_ctx, search=ctx["search"])
            et = aggregate_money(eqs)
            ec = eqs.count()
            parts.append({"domain": "expense", "total": et, "count": ec, "display": format_inr(et)})
            total = quantize_money(total + et)
            count += ec
        if auth.can_view_faculty_finance:
            fqs = faculty_valid_payouts_qs(user, auth, date_ctx, search=ctx["search"])
            ft = aggregate_money(fqs)
            fc = fqs.count()
            parts.append({"domain": "faculty", "total": ft, "count": fc, "display": format_inr(ft)})
            total = quantize_money(total + ft)
            count += fc
        ctx["outflow_parts"] = parts
        ctx["population_total"] = total
        ctx["population_count"] = count
        if out_env.availability == MetricAvailability.AVAILABLE:
            ctx["metric_reconciles"] = out_env.amount == total
        else:
            ctx["metric_reconciles"] = False
            ctx["population_total_display"] = "—"
        # Paginate expense rows by default; faculty via domain=faculty
        dom = ctx["domain"] or "expense"
        if dom == "faculty" and auth.can_view_faculty_finance:
            qs = faculty_valid_payouts_qs(user, auth, date_ctx, search=ctx["search"])
            ctx["active_domain"] = "faculty"
        elif auth.can_view_expense_finance:
            qs = expense_valid_payments_qs(user, auth, date_ctx, search=ctx["search"])
            ctx["active_domain"] = "expense"
        else:
            qs = ExpensePayment.objects.none()
            ctx["active_domain"] = "none"
        if request is not None:
            page = paginate_queryset(request, qs, per_page=REPORT_PAGE_SIZE)
            ctx["page_obj"] = page
            ctx["rows"] = list(page.object_list)
        return ctx

    if report == REPORT_REVERSALS:
        ctx["reversal_note"] = (
            "Reversal adjustments use actual reversal date. "
            "They are not refunds or cash recovery."
        )
        domains = []
        if (auth.can_view_student_finance or can_view_fee_dues(user)) and not selected:
            sqs = student_reversal_qs(date_ctx, search=ctx["search"])
            domains.append(("student", aggregate_money(sqs), sqs.count(), sqs))
        if auth.can_view_expense_finance:
            eqs = expense_reversal_qs(user, auth, date_ctx, search=ctx["search"])
            domains.append(("expense", aggregate_money(eqs), eqs.count(), eqs))
        if auth.can_view_faculty_finance:
            fqs = faculty_reversal_qs(user, auth, date_ctx, search=ctx["search"])
            domains.append(("faculty", aggregate_money(fqs), fqs.count(), fqs))
        ctx["reversal_parts"] = [
            {"domain": d, "total": t, "count": c, "display": format_inr(t)}
            for d, t, c, _ in domains
        ]
        dom = ctx["domain"] or (domains[0][0] if domains else "expense")
        qs = next((q for d, _, _, q in domains if d == dom), Payment.objects.none())
        ctx["active_domain"] = dom
        ctx["population_total"] = aggregate_money(qs) if hasattr(qs, "aggregate") else ZERO
        ctx["population_count"] = qs.count() if hasattr(qs, "count") else 0
        if request is not None:
            page = paginate_queryset(request, qs, per_page=REPORT_PAGE_SIZE)
            ctx["page_obj"] = page
            ctx["rows"] = list(page.object_list)
        return ctx

    if report == REPORT_RECEIVABLES:
        if not (auth.can_view_student_finance or can_view_fee_dues(user)):
            ctx["cards"] = [{"key": "restricted", "label": "Receivables", "available": False, "value": "—", "hint": "Restricted", "scope_hint": ""}]
            return ctx
        if selected:
            ctx["cards"] = [{"key": "fi17", "label": "Receivables", "available": False, "value": "—", "hint": "Centre-sliced student receivables unavailable (FI17)", "scope_hint": ""}]
            return ctx
        recv_cards = []
        for mid, label in (
            ("UF-STU-RECV", "Total Current Receivables"),
            ("UF-STU-OD", "Confirmed Overdue"),
            ("UF-STU-DUE-TODAY", "Due Today"),
            ("UF-STU-UPCOMING", "Upcoming Scheduled"),
            ("UF-STU-UNSCHED", "Unscheduled"),
            ("UF-STU-REVIEW", "Schedule Review Required"),
        ):
            env = evaluate_metric(user, mid, **shared)
            card = _envelope_card(env, key=mid, label=label, hint=ctx["as_of_label"])
            if card:
                recv_cards.append(card)
        ctx["cards"] = recv_cards
        parts = [c["amount"] for c in recv_cards if c["key"] != "UF-STU-RECV" and c.get("available") and c.get("amount") is not None]
        total = next((c["amount"] for c in recv_cards if c["key"] == "UF-STU-RECV" and c.get("available")), None)
        if total is not None and parts:
            ctx["recv_reconciles"] = quantize_money(sum(parts, ZERO)) == total
        return ctx

    if report == REPORT_PAYABLES:
        pay_cards = []
        for mid, label in (
            ("UF-EXP-VENDOR", "Current Vendor Payables"),
            ("UF-EXP-REIMB", "Current Employee Reimbursement Payables"),
            ("UF-FC-PAY", "Current Faculty Compensation Payables"),
            ("UF-PAY-TOTAL", "Total Current Payables"),
        ):
            env = evaluate_metric(user, mid, **shared)
            card = _envelope_card(env, key=mid, label=label, hint=ctx["as_of_label"])
            if card:
                pay_cards.append(card)
        ctx["cards"] = pay_cards
        # Deep-link notes to existing registers for detail rows
        ctx["payable_destinations"] = {
            "vendor": reverse("expense_reports") + "?report=payables&payable_kind=VENDOR",
            "reimb": reverse("expense_reports") + "?report=reimbursement",
            "faculty": reverse("faculty_compensation_outstanding_list"),
        }
        return ctx

    if report == REPORT_CENTRES:
        cmp_selected = selected if selected else None
        if auth.centre_scope_mode == CentreScopeMode.ORG_WIDE and not selected:
            ctx["centre_comparison"] = {
                "available": False,
                "reason": "Select a Centre (or up to five) to load Centre comparison.",
                "rows": [],
            }
            return ctx
        if (
            not selected
            and auth.centre_scope_mode == CentreScopeMode.ALL_AUTHORIZED
            and 0 < len(auth.selected_centre_ids) <= 5
        ):
            cmp_selected = set(auth.selected_centre_ids)
        if not cmp_selected:
            ctx["centre_comparison"] = {
                "available": False,
                "reason": "No authorized Centres for comparison.",
                "rows": [],
            }
            return ctx
        if len(cmp_selected) > 5:
            ctx["centre_comparison"] = {
                "available": False,
                "reason": "Select up to five Centres to load Centre comparison.",
                "rows": [],
            }
            return ctx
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
                "UF-EXP-VENDOR",
                "UF-EXP-REIMB",
                "UF-FC-PAY",
                "UF-PAY-TOTAL",
            ),
        )
        if isinstance(cmp, dict):
            ctx["centre_comparison"] = {
                "available": False,
                "reason": cmp.get("message", "Unavailable"),
                "rows": [],
            }
        else:
            rows = []
            for row in cmp.rows:
                def _amt(mid):
                    cell = row.metrics.get(mid)
                    if cell and cell.availability == MetricAvailability.AVAILABLE.value:
                        return cell.amount
                    return None

                rows.append(
                    {
                        "centre_id": row.centre_id,
                        "centre_code": row.centre_code,
                        "centre_name": row.centre_name,
                        "expense": _amt("UF-EXP-VALID"),
                        "expense_display": format_inr(_amt("UF-EXP-VALID")) if _amt("UF-EXP-VALID") is not None else "—",
                        "faculty": _amt("UF-FC-VALID"),
                        "faculty_display": format_inr(_amt("UF-FC-VALID")) if _amt("UF-FC-VALID") is not None else "—",
                        "outflow": _amt("UF-OUT-VALID"),
                        "outflow_display": format_inr(_amt("UF-OUT-VALID")) if _amt("UF-OUT-VALID") is not None else "—",
                        "vendor": _amt("UF-EXP-VENDOR"),
                        "vendor_display": format_inr(_amt("UF-EXP-VENDOR")) if _amt("UF-EXP-VENDOR") is not None else "—",
                        "reimb": _amt("UF-EXP-REIMB"),
                        "reimb_display": format_inr(_amt("UF-EXP-REIMB")) if _amt("UF-EXP-REIMB") is not None else "—",
                        "fc_pay": _amt("UF-FC-PAY"),
                        "fc_pay_display": format_inr(_amt("UF-FC-PAY")) if _amt("UF-FC-PAY") is not None else "—",
                        "payables": _amt("UF-PAY-TOTAL"),
                        "payables_display": format_inr(_amt("UF-PAY-TOTAL")) if _amt("UF-PAY-TOTAL") is not None else "—",
                    }
                )
            ctx["centre_comparison"] = {
                "available": True,
                "reconciles": cmp.reconciles,
                "period_label": date_ctx.period.label,
                "as_of_label": ctx["as_of_label"],
                "rows": rows,
                "student_note": (
                    "Student Centre collections/receivables are unavailable "
                    "without reliable Centre attribution (FI17)."
                ),
            }
        return ctx

    if report == REPORT_MONTHLY:
        months = []
        stu = (
            monthly_activity_series(domain="student", user=user, auth=auth, months=6, as_of=date_ctx.as_of)
            if auth.can_view_student_finance and not selected
            else []
        )
        exp = (
            monthly_activity_series(domain="expense", user=user, auth=auth, months=6, as_of=date_ctx.as_of)
            if auth.can_view_expense_finance
            else []
        )
        fc = (
            monthly_activity_series(domain="faculty", user=user, auth=auth, months=6, as_of=date_ctx.as_of)
            if auth.can_view_faculty_finance
            else []
        )
        base = exp or fc or stu
        for i, row in enumerate(base):
            stu_a = stu[i]["valid_amount"] if i < len(stu) else None
            exp_a = exp[i]["valid_amount"] if i < len(exp) else None
            fc_a = fc[i]["valid_amount"] if i < len(fc) else None
            out_a = None
            if exp_a is not None and fc_a is not None:
                out_a = quantize_money(exp_a + fc_a)
            months.append(
                {
                    "label": row.get("label"),
                    "student_display": format_inr(stu_a) if stu_a is not None else "—",
                    "expense_display": format_inr(exp_a) if exp_a is not None else "—",
                    "faculty_display": format_inr(fc_a) if fc_a is not None else "—",
                    "outflow_display": format_inr(out_a) if out_a is not None else "—",
                    "reversal_display": format_inr(row.get("reversal_amount") or ZERO),
                }
            )
        ctx["monthly_rows"] = months
        ctx["monthly_label"] = f"Six calendar months through {date_ctx.as_of.isoformat()}"
        return ctx

    if report == REPORT_PAYMENT_MODE:
        mode_rows = []
        if auth.can_view_student_finance and not selected:
            for row in valid_payment_mode_breakdown_student(date_ctx):
                mode_rows.append(
                    {
                        "domain": "student",
                        "mode": row["mode"],
                        "label": row["label"],
                        "amount": row["amount"],
                        "display": format_inr(row["amount"]),
                        "count": row["count"],
                    }
                )
        if auth.can_view_expense_finance:
            qs = expense_valid_payments_qs(user, auth, date_ctx)
            from django.db.models import Count, Sum, Value
            from django.db.models.functions import Coalesce
            from django.db.models import DecimalField

            money = DecimalField(max_digits=14, decimal_places=2)
            for r in (
                qs.values("mode")
                .annotate(total=Coalesce(Sum("amount"), Value(ZERO), output_field=money), txn_count=Count("id"))
                .order_by("mode")
            ):
                mode_rows.append(
                    {
                        "domain": "expense",
                        "mode": r["mode"],
                        "label": dict(PaymentMode.choices).get(r["mode"], r["mode"]),
                        "amount": quantize_money(r["total"] or ZERO),
                        "display": format_inr(quantize_money(r["total"] or ZERO)),
                        "count": r["txn_count"],
                    }
                )
        if auth.can_view_faculty_finance:
            qs = faculty_valid_payouts_qs(user, auth, date_ctx)
            from django.db.models import Count, Sum, Value
            from django.db.models.functions import Coalesce
            from django.db.models import DecimalField

            money = DecimalField(max_digits=14, decimal_places=2)
            for r in (
                qs.values("mode")
                .annotate(total=Coalesce(Sum("amount"), Value(ZERO), output_field=money), txn_count=Count("id"))
                .order_by("mode")
            ):
                mode_rows.append(
                    {
                        "domain": "faculty",
                        "mode": r["mode"],
                        "label": dict(PaymentMode.choices).get(r["mode"], r["mode"]),
                        "amount": quantize_money(r["total"] or ZERO),
                        "display": format_inr(quantize_money(r["total"] or ZERO)),
                        "count": r["txn_count"],
                    }
                )
        ctx["mode_rows"] = mode_rows
        return ctx

    if report == REPORT_EXCEPTIONS:
        exc = []
        for mid, label in (
            ("UF-EXP-PEND", "Pending Expense Approvals"),
            ("UF-FC-PEND", "Pending Faculty Entitlement Approvals"),
            ("UF-EXP-RETRO", "Retrospective Recognition Pending"),
        ):
            env = evaluate_metric(user, mid, **shared)
            card = _envelope_card(env, key=mid, label=label, hint="Not included in current approved payables")
            if card:
                exc.append(card)
        ctx["exception_cards"] = exc
        ctx["exception_note"] = (
            "Fee follow-up exceptions remain on Fee Dues workspace; "
            "recurring workflow exceptions remain on Recurring Expenses."
        )
        return ctx

    return ctx
