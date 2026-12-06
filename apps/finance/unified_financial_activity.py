"""Unified financial activity and reversal aggregation (P020-B2 / C86).

Read-only. Reuses B1 auth/date/envelope contracts and authoritative domain helpers.
Does not create transactions, views, URLs, or permission grants.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, Sum, Value
from django.db.models.functions import Coalesce, TruncMonth

from common.choices import PaymentMode, PaymentStatus

from .expense_reports import (
    payment_activity_for_period as expense_payment_activity,
    scoped_payments_qs as expense_scoped_payments_qs,
)
from .faculty_compensation_reports import (
    payout_activity_for_period as faculty_payout_activity,
    scoped_payouts_qs as faculty_scoped_payouts_qs,
)
from .models import ExpensePayment, FacultyCompensationPayout, Payment
from .services import quantize_money
from .unified_financial_reporting import (
    ZERO,
    CentreScopeMode,
    FinancialDomain,
    MetricAvailability,
    MetricEnvelope,
    ReasonCode,
    UnifiedFinanceAuthContext,
    UnifiedFinanceDateContext,
    _available_money,
    _restricted,
    evaluate_scope_compatibility,
    get_metric_definition,
)

MONEY = DecimalField(max_digits=14, decimal_places=2)


@dataclass(frozen=True)
class DomainActivitySnapshot:
    """Gross / valid / reversal / net for one domain over a period."""

    gross_amount: Decimal
    gross_count: int
    valid_amount: Decimal
    valid_count: int
    reversal_amount: Decimal
    reversal_count: int
    net_adjusted_amount: Decimal


def _money_sum(qs, field: str = "amount") -> Decimal:
    total = qs.aggregate(total=Sum(field)).get("total")
    return quantize_money(total or ZERO)


def student_activity_for_period(date_ctx: UnifiedFinanceDateContext) -> DomainActivitySnapshot:
    """Org-level student Payment activity (FI17 — no Centre filter)."""
    period = date_ctx.period
    base = Payment.objects.all()
    gross = base.filter(payment_date__gte=period.start, payment_date__lte=period.end)
    valid = base.filter(
        status=PaymentStatus.POSTED,
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    # Reversal business date = reversed_at IST calendar date (aware bounds).
    reversals = base.filter(
        status=PaymentStatus.REVERSED,
        reversed_at__gte=date_ctx.aware_start,
        reversed_at__lt=date_ctx.aware_end_exclusive,
    )
    gross_amt = _money_sum(gross)
    rev_amt = _money_sum(reversals)
    return DomainActivitySnapshot(
        gross_amount=gross_amt,
        gross_count=gross.count(),
        valid_amount=_money_sum(valid),
        valid_count=valid.count(),
        reversal_amount=rev_amt,
        reversal_count=reversals.count(),
        net_adjusted_amount=quantize_money(gross_amt - rev_amt),
    )


def _expense_base_qs(user, auth: UnifiedFinanceAuthContext):
    """All ExpensePayment rows in user Centre scope (any status)."""
    from .expense_reports import scoped_expenses_qs

    expense_ids = scoped_expenses_qs(user).values("pk")
    qs = ExpensePayment.objects.filter(expense_id__in=expense_ids)
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        qs = qs.filter(centre_id_snapshot__in=auth.selected_centre_ids)
    return qs


def expense_activity_for_period(
    user, auth: UnifiedFinanceAuthContext, date_ctx: UnifiedFinanceDateContext
) -> DomainActivitySnapshot:
    period = date_ctx.period
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        base = _expense_base_qs(user, auth)
        gross = base.filter(payment_date__gte=period.start, payment_date__lte=period.end)
        valid = base.filter(
            status=ExpensePayment.Status.POSTED,
            payment_date__gte=period.start,
            payment_date__lte=period.end,
        )
        reversals = base.filter(
            status=ExpensePayment.Status.REVERSED,
            reversed_at__gte=date_ctx.aware_start,
            reversed_at__lt=date_ctx.aware_end_exclusive,
        )
        gross_amt = _money_sum(gross)
        rev_amt = _money_sum(reversals)
        return DomainActivitySnapshot(
            gross_amount=gross_amt,
            gross_count=gross.count(),
            valid_amount=_money_sum(valid),
            valid_count=valid.count(),
            reversal_amount=rev_amt,
            reversal_count=reversals.count(),
            net_adjusted_amount=quantize_money(gross_amt - rev_amt),
        )

    snap = expense_payment_activity(user, period, filters=None)
    return DomainActivitySnapshot(
        gross_amount=snap.gross_recorded_amount,
        gross_count=snap.gross_recorded_count,
        valid_amount=snap.valid_posted_amount,
        valid_count=snap.valid_posted_count,
        reversal_amount=snap.reversal_adjustment_amount,
        reversal_count=snap.reversal_count,
        net_adjusted_amount=snap.net_adjusted_amount,
    )


def faculty_activity_for_period(
    user, auth: UnifiedFinanceAuthContext, date_ctx: UnifiedFinanceDateContext
) -> DomainActivitySnapshot:
    period = date_ctx.period
    filters = None
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and len(auth.selected_centre_ids) == 1:
        from apps.core.models import Centre

        centre = Centre.objects.filter(pk=next(iter(auth.selected_centre_ids))).first()
        if centre is not None:
            filters = {"centre": centre}
            snap = faculty_payout_activity(user, period, filters=filters)
            return DomainActivitySnapshot(
                gross_amount=snap.gross_recorded_amount,
                gross_count=snap.gross_recorded_count,
                valid_amount=snap.valid_posted_amount,
                valid_count=snap.valid_posted_count,
                reversal_amount=snap.reversal_adjustment_amount,
                reversal_count=snap.reversal_count,
                net_adjusted_amount=snap.net_adjusted_amount,
            )

    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        base = faculty_scoped_payouts_qs(user).filter(centre_id__in=auth.selected_centre_ids)
        gross = base.filter(payment_date__gte=period.start, payment_date__lte=period.end)
        valid = base.filter(
            status=FacultyCompensationPayout.Status.POSTED,
            payment_date__gte=period.start,
            payment_date__lte=period.end,
        )
        reversals = base.filter(
            status=FacultyCompensationPayout.Status.REVERSED,
            reversed_at__gte=date_ctx.aware_start,
            reversed_at__lt=date_ctx.aware_end_exclusive,
        )
        gross_amt = _money_sum(gross)
        rev_amt = _money_sum(reversals)
        return DomainActivitySnapshot(
            gross_amount=gross_amt,
            gross_count=gross.count(),
            valid_amount=_money_sum(valid),
            valid_count=valid.count(),
            reversal_amount=rev_amt,
            reversal_count=reversals.count(),
            net_adjusted_amount=quantize_money(gross_amt - rev_amt),
        )

    snap = faculty_payout_activity(user, period, filters=None)
    return DomainActivitySnapshot(
        gross_amount=snap.gross_recorded_amount,
        gross_count=snap.gross_recorded_count,
        valid_amount=snap.valid_posted_amount,
        valid_count=snap.valid_posted_count,
        reversal_amount=snap.reversal_adjustment_amount,
        reversal_count=snap.reversal_count,
        net_adjusted_amount=snap.net_adjusted_amount,
    )


def _guard_student(auth, date_ctx, definition) -> MetricEnvelope | None:
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if not auth.can_view_student_finance:
        return _restricted(
            definition,
            reason=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Student payment view permission required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    return None


def _guard_expense(auth, date_ctx, definition) -> MetricEnvelope | None:
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if not auth.can_view_expense_finance:
        return _restricted(
            definition,
            reason=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Expense view permission required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if auth.centre_scope_mode == CentreScopeMode.NONE:
        return _restricted(
            definition,
            reason=ReasonCode.NO_AUTHORIZED_CENTRE,
            message="No authorized Centre for expense reporting.",
            date_ctx=date_ctx,
            auth=auth,
        )
    return None


def _guard_faculty(auth, date_ctx, definition) -> MetricEnvelope | None:
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if not auth.can_view_faculty_finance:
        return _restricted(
            definition,
            reason=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Faculty compensation report permission required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if auth.centre_scope_mode == CentreScopeMode.NONE:
        return _restricted(
            definition,
            reason=ReasonCode.NO_AUTHORIZED_CENTRE,
            message="No authorized Centre for faculty compensation reporting.",
            date_ctx=date_ctx,
            auth=auth,
        )
    return None


def evaluate_student_activity_metric(
    metric_id: str, auth: UnifiedFinanceAuthContext, date_ctx: UnifiedFinanceDateContext
) -> MetricEnvelope:
    definition = get_metric_definition(metric_id)
    blocked = _guard_student(auth, date_ctx, definition)
    if blocked:
        return blocked
    # FI17 / P020-B4: explicit Centre selection must not return org-wide student totals
    # under a Centre-sliced request.
    if auth.centre_scope_mode == CentreScopeMode.SELECTED:
        from .unified_financial_reporting import _unavailable

        return _unavailable(
            definition,
            reason=ReasonCode.LEGACY_STUDENT_CENTRE_UNSCOPED,
            message=(
                "Student finance Centre ownership is not attributable; "
                "Centre-sliced student activity is unavailable (FI17)."
            ),
            date_ctx=date_ctx,
            auth=auth,
        )
    snap = student_activity_for_period(date_ctx)
    mapping = {
        "UF-STU-GROSS": (snap.gross_amount, snap.gross_count, ("POSTED", "REVERSED"), "payment_date"),
        "UF-STU-VALID": (snap.valid_amount, snap.valid_count, (PaymentStatus.POSTED,), "payment_date"),
        "UF-STU-REV": (snap.reversal_amount, snap.reversal_count, (PaymentStatus.REVERSED,), "reversed_at"),
        "UF-STU-NET": (snap.net_adjusted_amount, snap.gross_count, ("GROSS_MINUS_REV",), "mixed"),
    }
    amount, count, states, _basis = mapping[metric_id]
    # Keep registry date_basis; override family via definition.
    return _available_money(
        definition,
        amount=amount,
        count=count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value,
        centre_ids=(),
        lifecycle_states=states,
    )


def evaluate_expense_activity_metric(
    user,
    metric_id: str,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    definition = get_metric_definition(metric_id)
    blocked = _guard_expense(auth, date_ctx, definition)
    if blocked:
        return blocked
    snap = expense_activity_for_period(user, auth, date_ctx)
    mapping = {
        "UF-EXP-GROSS": (snap.gross_amount, snap.gross_count, ("POSTED", "REVERSED")),
        "UF-EXP-VALID": (snap.valid_amount, snap.valid_count, (ExpensePayment.Status.POSTED,)),
        "UF-EXP-REV": (snap.reversal_amount, snap.reversal_count, (ExpensePayment.Status.REVERSED,)),
        "UF-EXP-NET": (snap.net_adjusted_amount, snap.gross_count, ("GROSS_MINUS_REV",)),
    }
    amount, count, states = mapping[metric_id]
    return _available_money(
        definition,
        amount=amount,
        count=count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=states,
    )


def evaluate_faculty_activity_metric(
    user,
    metric_id: str,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    definition = get_metric_definition(metric_id)
    blocked = _guard_faculty(auth, date_ctx, definition)
    if blocked:
        return blocked
    snap = faculty_activity_for_period(user, auth, date_ctx)
    mapping = {
        "UF-FC-GROSS": (snap.gross_amount, snap.gross_count, ("POSTED", "REVERSED")),
        "UF-FC-VALID": (snap.valid_amount, snap.valid_count, (FacultyCompensationPayout.Status.POSTED,)),
        "UF-FC-REV": (snap.reversal_amount, snap.reversal_count, (FacultyCompensationPayout.Status.REVERSED,)),
        "UF-FC-NET": (snap.net_adjusted_amount, snap.gross_count, ("GROSS_MINUS_REV",)),
    }
    amount, count, states = mapping[metric_id]
    return _available_money(
        definition,
        amount=amount,
        count=count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=states,
    )


def evaluate_uf_out_valid(
    user,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    """UF-OUT-VALID = valid expense payments + valid faculty payouts when compatible."""
    from .unified_financial_reporting import _unavailable

    definition = get_metric_definition("UF-OUT-VALID")
    compat = evaluate_scope_compatibility(
        auth, domains=(FinancialDomain.EXPENSE, FinancialDomain.FACULTY)
    )
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if compat.reason_code == ReasonCode.DOMAIN_PERMISSION_DENIED:
        return _restricted(
            definition,
            reason=compat.reason_code,
            message=compat.message,
            date_ctx=date_ctx,
            auth=auth,
        )
    if not compat.compatible:
        return _unavailable(
            definition,
            reason=compat.reason_code,
            message=compat.message,
            date_ctx=date_ctx,
            auth=auth,
        )

    exp = evaluate_expense_activity_metric(user, "UF-EXP-VALID", auth, date_ctx)
    if exp.availability == MetricAvailability.RESTRICTED:
        return _restricted(
            definition,
            reason=exp.reason_code,
            message="Ordinary expense permission or Centre scope required for combined outflows.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if exp.availability != MetricAvailability.AVAILABLE:
        return _unavailable(
            definition,
            reason=exp.reason_code,
            message="Ordinary expense component is not available for combined outflows.",
            date_ctx=date_ctx,
            auth=auth,
        )

    fc = evaluate_faculty_activity_metric(user, "UF-FC-VALID", auth, date_ctx)
    if fc.availability == MetricAvailability.RESTRICTED:
        return _restricted(
            definition,
            reason=fc.reason_code,
            message="Faculty compensation permission or Centre scope required for combined outflows.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if fc.availability != MetricAvailability.AVAILABLE:
        return _unavailable(
            definition,
            reason=fc.reason_code,
            message="Faculty payout component is not available for combined outflows.",
            date_ctx=date_ctx,
            auth=auth,
        )

    total = quantize_money(exp.amount + fc.amount)
    return _available_money(
        definition,
        amount=total,
        count=(exp.count or 0) + (fc.count or 0),
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=("POSTED",),
    )


def evaluate_uf_diff_co(
    user,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    """UF-DIFF-CO = valid student collections − UF-OUT-VALID when fully compatible."""
    from .unified_financial_reporting import _unavailable

    definition = get_metric_definition("UF-DIFF-CO")
    domains = (FinancialDomain.STUDENT, FinancialDomain.EXPENSE, FinancialDomain.FACULTY)
    compat = evaluate_scope_compatibility(auth, domains=domains)
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if compat.reason_code == ReasonCode.DOMAIN_PERMISSION_DENIED:
        return _restricted(
            definition,
            reason=compat.reason_code,
            message=compat.message,
            date_ctx=date_ctx,
            auth=auth,
        )
    if not compat.compatible:
        return _unavailable(
            definition,
            reason=compat.reason_code,
            message=compat.message,
            date_ctx=date_ctx,
            auth=auth,
        )

    stu = evaluate_student_activity_metric("UF-STU-VALID", auth, date_ctx)
    if stu.availability != MetricAvailability.AVAILABLE:
        return _restricted(
            definition,
            reason=stu.reason_code,
            message="Student collections permission required for collection–outflow difference.",
            date_ctx=date_ctx,
            auth=auth,
        ) if stu.availability == MetricAvailability.RESTRICTED else _unavailable(
            definition,
            reason=stu.reason_code,
            message="Student collections component unavailable.",
            date_ctx=date_ctx,
            auth=auth,
        )

    out = evaluate_uf_out_valid(user, auth, date_ctx)
    if out.availability != MetricAvailability.AVAILABLE:
        # No partial sum under combined label; no nested amounts.
        if out.availability == MetricAvailability.RESTRICTED:
            return _restricted(
                definition,
                reason=out.reason_code,
                message="Combined outflows restricted; collection–outflow difference unavailable.",
                date_ctx=date_ctx,
                auth=auth,
            )
        return _unavailable(
            definition,
            reason=out.reason_code,
            message="Combined outflows unavailable; collection–outflow difference unavailable.",
            date_ctx=date_ctx,
            auth=auth,
        )

    diff = quantize_money(stu.amount - out.amount)
    return _available_money(
        definition,
        amount=diff,
        count=None,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=("DERIVED",),
    )


def evaluate_uf_diff_net(
    user,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    """Net adjusted: student net − expense net − faculty net (when compatible)."""
    from .unified_financial_reporting import _unavailable

    definition = get_metric_definition("UF-DIFF-NET")
    if definition is None:
        raise KeyError("UF-DIFF-NET")
    domains = (FinancialDomain.STUDENT, FinancialDomain.EXPENSE, FinancialDomain.FACULTY)
    compat = evaluate_scope_compatibility(auth, domains=domains)
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if compat.reason_code == ReasonCode.DOMAIN_PERMISSION_DENIED:
        return _restricted(
            definition,
            reason=compat.reason_code,
            message=compat.message,
            date_ctx=date_ctx,
            auth=auth,
        )
    if not compat.compatible:
        return _unavailable(
            definition,
            reason=compat.reason_code,
            message=compat.message,
            date_ctx=date_ctx,
            auth=auth,
        )

    stu = evaluate_student_activity_metric("UF-STU-NET", auth, date_ctx)
    exp = evaluate_expense_activity_metric(user, "UF-EXP-NET", auth, date_ctx)
    fc = evaluate_faculty_activity_metric(user, "UF-FC-NET", auth, date_ctx)
    if any(e.availability != MetricAvailability.AVAILABLE for e in (stu, exp, fc)):
        return _unavailable(
            definition,
            reason=ReasonCode.INCOMPATIBLE_SCOPE,
            message="All net-adjusted domain components must be available.",
            date_ctx=date_ctx,
            auth=auth,
        )
    total = quantize_money(stu.amount - exp.amount - fc.amount)
    return _available_money(
        definition,
        amount=total,
        count=None,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=("DERIVED_NET",),
    )


# ---------------------------------------------------------------------------
# Breakdown helpers (backend only — no UI)
# ---------------------------------------------------------------------------


def valid_payment_mode_breakdown_student(date_ctx: UnifiedFinanceDateContext) -> list[dict]:
    period = date_ctx.period
    rows = (
        Payment.objects.filter(
            status=PaymentStatus.POSTED,
            payment_date__gte=period.start,
            payment_date__lte=period.end,
        )
        .values("mode")
        .annotate(
            total=Coalesce(Sum("amount"), Value(ZERO), output_field=MONEY),
            txn_count=Count("id"),
        )
        .order_by("mode")
    )
    return [
        {
            "mode": r["mode"],
            "label": dict(PaymentMode.choices).get(r["mode"], r["mode"]),
            "amount": quantize_money(r["total"] or ZERO),
            "count": r["txn_count"],
        }
        for r in rows
    ]


def _month_bucket_starts(as_of: date, months: int) -> list[date]:
    cursor = date(as_of.year, as_of.month, 1)
    buckets: list[date] = []
    for _ in range(months):
        buckets.append(cursor)
        if cursor.month == 1:
            cursor = date(cursor.year - 1, 12, 1)
        else:
            cursor = date(cursor.year, cursor.month - 1, 1)
    buckets.reverse()
    return buckets


def _month_key(value) -> date | None:
    if value is None:
        return None
    key = value.date() if hasattr(value, "date") else value
    return date(key.year, key.month, 1)


def _aggregate_amount_by_month(qs, *, date_field: str, window_start: date | None = None, end: date | None = None) -> dict[date, Decimal]:
    """Single grouped Sum by calendar month of date_field.

    When window_start/end are provided, applies inclusive date filters (DateField-friendly).
    Pass a pre-filtered queryset and omit window for DateTime fields (e.g. reversed_at).
    """
    filtered = qs
    if window_start is not None:
        filtered = filtered.filter(**{f"{date_field}__gte": window_start})
    if end is not None:
        filtered = filtered.filter(**{f"{date_field}__lte": end})
    rows = (
        filtered.annotate(m=TruncMonth(date_field))
        .values("m")
        .annotate(total=Coalesce(Sum("amount"), Value(0), output_field=MONEY))
    )
    out: dict[date, Decimal] = {}
    for row in rows:
        key = _month_key(row["m"])
        if key is None:
            continue
        out[key] = quantize_money(row["total"] or ZERO)
    return out


def monthly_activity_series(
    *,
    domain: str,
    user,
    auth: UnifiedFinanceAuthContext,
    months: int = 6,
    as_of: date | None = None,
) -> list[dict]:
    """Backend monthly valid POSTED activity for the last `months` including zero months.

    Uses TruncMonth aggregation (bounded queries) instead of per-month evaluate loops.
    """
    from datetime import datetime, time

    from .fee_followups import business_today
    from .unified_financial_reporting import IST

    end = as_of or business_today()
    buckets = _month_bucket_starts(end, months)
    window_start = buckets[0]
    empty_map: dict[date, Decimal] = {}
    aware_start = datetime.combine(window_start, time.min, tzinfo=IST)
    aware_end_exclusive = datetime.combine(end + timedelta(days=1), time.min, tzinfo=IST)

    if domain == "student":
        valid_map = _aggregate_amount_by_month(
            Payment.objects.filter(status=PaymentStatus.POSTED),
            date_field="payment_date",
            window_start=window_start,
            end=end,
        )
        gross_map = _aggregate_amount_by_month(
            Payment.objects.all(),
            date_field="payment_date",
            window_start=window_start,
            end=end,
        )
        rev_map = _aggregate_amount_by_month(
            Payment.objects.filter(
                status=PaymentStatus.REVERSED,
                reversed_at__gte=aware_start,
                reversed_at__lt=aware_end_exclusive,
            ),
            date_field="reversed_at",
        )
    elif domain == "expense":
        if auth.centre_scope_mode == CentreScopeMode.NONE or not auth.can_view_expense_finance:
            valid_map = gross_map = rev_map = empty_map
        else:
            base = _expense_base_qs(user, auth)
            valid_map = _aggregate_amount_by_month(
                base.filter(status=ExpensePayment.Status.POSTED),
                date_field="payment_date",
                window_start=window_start,
                end=end,
            )
            gross_map = _aggregate_amount_by_month(
                base, date_field="payment_date", window_start=window_start, end=end
            )
            rev_map = _aggregate_amount_by_month(
                base.filter(
                    status=ExpensePayment.Status.REVERSED,
                    reversed_at__gte=aware_start,
                    reversed_at__lt=aware_end_exclusive,
                ),
                date_field="reversed_at",
            )
    elif domain == "faculty":
        if auth.centre_scope_mode == CentreScopeMode.NONE or not auth.can_view_faculty_finance:
            valid_map = gross_map = rev_map = empty_map
        else:
            if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
                base = faculty_scoped_payouts_qs(user).filter(
                    centre_id__in=auth.selected_centre_ids
                )
            else:
                base = faculty_scoped_payouts_qs(user)
            valid_map = _aggregate_amount_by_month(
                base.filter(status=FacultyCompensationPayout.Status.POSTED),
                date_field="payment_date",
                window_start=window_start,
                end=end,
            )
            gross_map = _aggregate_amount_by_month(
                base, date_field="payment_date", window_start=window_start, end=end
            )
            rev_map = _aggregate_amount_by_month(
                base.filter(
                    status=FacultyCompensationPayout.Status.REVERSED,
                    reversed_at__gte=aware_start,
                    reversed_at__lt=aware_end_exclusive,
                ),
                date_field="reversed_at",
            )
    else:
        raise ValueError(domain)

    result = []
    for month_start in buckets:
        valid_amt = quantize_money(valid_map.get(month_start, ZERO))
        gross_amt = quantize_money(gross_map.get(month_start, ZERO))
        rev_amt = quantize_money(rev_map.get(month_start, ZERO))
        result.append(
            {
                "month": month_start.isoformat(),
                "label": month_start.strftime("%b %Y"),
                "valid_amount": valid_amt,
                "gross_amount": gross_amt,
                "reversal_amount": rev_amt,
                "net_adjusted_amount": quantize_money(gross_amt - rev_amt),
            }
        )
    return result


ACTIVITY_METRIC_IDS = frozenset(
    {
        "UF-STU-GROSS",
        "UF-STU-VALID",
        "UF-STU-REV",
        "UF-STU-NET",
        "UF-EXP-GROSS",
        "UF-EXP-VALID",
        "UF-EXP-REV",
        "UF-EXP-NET",
        "UF-FC-GROSS",
        "UF-FC-VALID",
        "UF-FC-REV",
        "UF-FC-NET",
        "UF-OUT-VALID",
        "UF-DIFF-CO",
        "UF-DIFF-NET",
    }
)
