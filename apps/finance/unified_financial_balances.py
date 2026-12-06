"""Unified current receivables and payables (P020-B3 / C88).

Read-only. Reuses B1 auth/date/envelope contracts and P015–P019 helpers.
Current balances are independent of historical activity period filters.
"""

from __future__ import annotations

from decimal import Decimal

from django.db.models import DecimalField, Sum
from django.db.models.functions import Coalesce

from .expense_reports import (
    current_approved_obligations as expense_current_obligations,
    operational_counts as expense_operational_counts,
)
from .faculty_compensation_reports import (
    current_approved_obligations as faculty_current_obligations,
)
from .fee_dues import pending_fee_base_queryset
from .fee_followups import business_today
from .fee_installments import aggregate_portfolio_due_summary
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
    _unavailable,
    evaluate_scope_compatibility,
    get_metric_definition,
)


def _as_of(date_ctx: UnifiedFinanceDateContext | None = None):
    return date_ctx.as_of if date_ctx else business_today()


def _guard_student_balances(auth, date_ctx, definition) -> MetricEnvelope | None:
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    # FEE_DUES_VIEW_ROLES == PAYMENT_VIEW_ROLES (mirrored in can_view_student_finance).
    if not auth.can_view_student_finance:
        return _restricted(
            definition,
            reason=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Fee dues / student finance view permission required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    return None


def _guard_expense_balances(auth, date_ctx, definition) -> MetricEnvelope | None:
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
            message="No authorized Centre for expense balances.",
            date_ctx=date_ctx,
            auth=auth,
        )
    return None


def _guard_faculty_balances(auth, date_ctx, definition) -> MetricEnvelope | None:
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
            message="No authorized Centre for faculty balances.",
            date_ctx=date_ctx,
            auth=auth,
        )
    return None


def _balance_money(
    definition,
    *,
    amount: Decimal,
    count: int | None,
    date_ctx: UnifiedFinanceDateContext,
    auth: UnifiedFinanceAuthContext,
    centre_scope_mode: str,
    centre_ids: tuple[int, ...],
    lifecycle_states: tuple[str, ...],
) -> MetricEnvelope:
    """Current-balance envelope with explicit as-of (not period activity)."""
    env = _available_money(
        definition,
        amount=amount,
        count=count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=centre_scope_mode,
        centre_ids=centre_ids,
        lifecycle_states=lifecycle_states,
    )
    # Force current as-of on balance metrics regardless of family helper defaults.
    return MetricEnvelope(
        metric_id=env.metric_id,
        availability=env.availability,
        amount=env.amount,
        count=env.count,
        currency=env.currency,
        unit=env.unit,
        family=env.family,
        domain=env.domain,
        date_basis=env.date_basis,
        period_start=None,
        period_end=None,
        as_of=date_ctx.as_of,
        centre_scope_mode=env.centre_scope_mode,
        reason_code=env.reason_code,
        message=env.message,
        drill_down=env.drill_down,
        extra={**env.extra, "current_balance": True, "as_of": date_ctx.as_of.isoformat()},
    )


def student_receivables_snapshot(*, as_of=None):
    """Authoritative pending-fee total + portfolio partition (P017)."""
    day = as_of or business_today()
    pending = pending_fee_base_queryset()
    total_row = pending.aggregate(
        total=Coalesce(
            Sum("annotated_outstanding"),
            Decimal("0.00"),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        )
    )
    total = quantize_money(total_row["total"] or ZERO)
    count = pending.count()
    portfolio = aggregate_portfolio_due_summary(pending, business_date=day)
    partition = quantize_money(
        portfolio.confirmed_overdue
        + portfolio.due_today
        + portfolio.upcoming_scheduled
        + portfolio.unscheduled_outstanding
        + portfolio.review_required_outstanding
    )
    return {
        "as_of": day,
        "total_receivables": total,
        "pending_admission_count": count,
        "portfolio": portfolio,
        "partition_total": partition,
        "reconciles": (
            portfolio.total_actual_outstanding == total and partition == total
        ),
    }


def evaluate_student_balance_metric(
    metric_id: str,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    definition = get_metric_definition(metric_id)
    blocked = _guard_student_balances(auth, date_ctx, definition)
    if blocked:
        return blocked
    # FI17 / P020-B4: Centre-sliced student balances are unavailable.
    if auth.centre_scope_mode == CentreScopeMode.SELECTED:
        return _unavailable(
            definition,
            reason=ReasonCode.LEGACY_STUDENT_CENTRE_UNSCOPED,
            message=(
                "Student finance Centre ownership is not attributable; "
                "Centre-sliced student receivables are unavailable (FI17)."
            ),
            date_ctx=date_ctx,
            auth=auth,
        )

    snap = student_receivables_snapshot(as_of=date_ctx.as_of)
    portfolio = snap["portfolio"]

    if metric_id == "UF-STU-RECV":
        if not snap["reconciles"]:
            return _unavailable(
                definition,
                reason=ReasonCode.FINANCIAL_INTEGRITY_ERROR,
                message="Student receivables portfolio does not reconcile with pending outstanding total.",
                availability=MetricAvailability.INTEGRITY_ERROR,
                date_ctx=date_ctx,
                auth=auth,
            )
        return _balance_money(
            definition,
            amount=snap["total_receivables"],
            count=snap["pending_admission_count"],
            date_ctx=date_ctx,
            auth=auth,
            centre_scope_mode=CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value,
            centre_ids=(),
            lifecycle_states=("ACTIVE_OUTSTANDING",),
        )

    mapping = {
        "UF-STU-PEND-ADM": (None, snap["pending_admission_count"], "count"),
        "UF-STU-OD": (portfolio.confirmed_overdue, portfolio.overdue_admission_count, "money"),
        "UF-STU-DUE-TODAY": (portfolio.due_today, portfolio.due_today_admission_count, "money"),
        "UF-STU-UPCOMING": (portfolio.upcoming_scheduled, portfolio.upcoming_admission_count, "money"),
        "UF-STU-UNSCHED": (
            portfolio.unscheduled_outstanding,
            portfolio.unscheduled_admission_count,
            "money",
        ),
        "UF-STU-REVIEW": (
            portfolio.review_required_outstanding,
            portfolio.review_required_admission_count,
            "money",
        ),
    }
    amount, count, unit = mapping[metric_id]
    if unit == "count":
        # Count metric: encode count in amount=None and count field; use ZERO amount for available empty.
        env = _balance_money(
            definition,
            amount=ZERO,
            count=count,
            date_ctx=date_ctx,
            auth=auth,
            centre_scope_mode=CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value,
            centre_ids=(),
            lifecycle_states=("PENDING_FEE_ADMISSION",),
        )
        return MetricEnvelope(
            metric_id=env.metric_id,
            availability=env.availability,
            amount=None,
            count=count,
            currency=None,
            unit="count",
            family=env.family,
            domain=env.domain,
            date_basis=env.date_basis,
            period_start=None,
            period_end=None,
            as_of=date_ctx.as_of,
            centre_scope_mode=env.centre_scope_mode,
            reason_code=env.reason_code,
            message=env.message,
            drill_down=env.drill_down,
            extra=env.extra,
        )

    return _balance_money(
        definition,
        amount=amount,
        count=count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value,
        centre_ids=(),
        lifecycle_states=(metric_id,),
    )


def evaluate_expense_balance_metric(
    user,
    metric_id: str,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    definition = get_metric_definition(metric_id)
    blocked = _guard_expense_balances(auth, date_ctx, definition)
    if blocked:
        return blocked

    # Current obligations ignore activity period — pass no expense_date cohort filters.
    obl = expense_current_obligations(user, filters=None)
    ops = expense_operational_counts(user, filters=None)

    # Narrow selected Centre by recomputing via scoped helper is already membership-scoped;
    # for SELECTED single centre, filter obligations snapshot via expense queryset sums.
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        from .expense_reports import annotate_register_money, scoped_expenses_qs
        from .models import Expense

        qs = scoped_expenses_qs(user).filter(
            approval_status=Expense.ApprovalStatus.APPROVED,
            centre_id__in=auth.selected_centre_ids,
        )
        qs = annotate_register_money(qs)
        vendor_qs = qs.filter(funding_classification=Expense.FundingClassification.ORG_OBLIGATION)
        reimb_qs = qs.filter(funding_classification=Expense.FundingClassification.EMPLOYEE_FUNDED)
        from .expense_reports import _payable_total

        vendor = _payable_total(vendor_qs)
        reimb = _payable_total(reimb_qs)
        retro_qs = qs.filter(
            funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
            paid_amount=0,
        )
        retro_count = retro_qs.count()
        retro_amt = quantize_money(
            retro_qs.aggregate(t=Sum("amount")).get("t") or ZERO
        )
        pending = scoped_expenses_qs(user).filter(
            approval_status=Expense.ApprovalStatus.PENDING_APPROVAL,
            centre_id__in=auth.selected_centre_ids,
        )
        pend_count = pending.count()
        pend_amt = quantize_money(pending.aggregate(t=Sum("amount")).get("t") or ZERO)
    else:
        vendor = obl.vendor_payable
        reimb = obl.reimbursement_payable
        retro_count = obl.retrospective_pending_count
        # Amount for retro pending
        from .expense_reports import annotate_register_money, scoped_expenses_qs
        from .models import Expense

        retro_qs = annotate_register_money(
            scoped_expenses_qs(user).filter(
                approval_status=Expense.ApprovalStatus.APPROVED,
                funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
            )
        ).filter(paid_amount=0)
        retro_amt = quantize_money(retro_qs.aggregate(t=Sum("amount")).get("t") or ZERO)
        pend_count = ops["pending_approval_count"]
        pend_amt = ops["pending_approval_amount"]

    values = {
        "UF-EXP-VENDOR": (vendor, None, ("APPROVED", "ORG_OBLIGATION")),
        "UF-EXP-REIMB": (reimb, None, ("APPROVED", "EMPLOYEE_FUNDED")),
        "UF-EXP-PEND": (pend_amt, pend_count, ("PENDING_APPROVAL",)),
        "UF-EXP-RETRO": (retro_amt, retro_count, ("ORG_ALREADY_PAID", "UNRECOGNIZED")),
    }
    amount, count, states = values[metric_id]
    return _balance_money(
        definition,
        amount=amount,
        count=count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=states,
    )


def evaluate_faculty_balance_metric(
    user,
    metric_id: str,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    definition = get_metric_definition(metric_id)
    blocked = _guard_faculty_balances(auth, date_ctx, definition)
    if blocked:
        return blocked

    filters = None
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and len(auth.selected_centre_ids) == 1:
        from apps.core.models import Centre

        centre = Centre.objects.filter(pk=next(iter(auth.selected_centre_ids))).first()
        if centre is not None:
            filters = {"centre": centre}

    if auth.centre_scope_mode == CentreScopeMode.SELECTED and len(auth.selected_centre_ids) > 1:
        # Multi-Centre selection: narrow scoped entitlements/payouts by Centre PK set.
        from django.db.models import Count, F, Sum, Value
        from django.db.models import DecimalField
        from django.db.models.functions import Coalesce

        from .faculty_compensation_reports import (
            annotate_entitlement_money,
            scoped_entitlements_qs,
            scoped_payouts_qs,
            _money_sum,
        )
        from .models import FacultyCompensationEntitlement, FacultyCompensationPayout

        MONEY = DecimalField(max_digits=14, decimal_places=2)
        qs = scoped_entitlements_qs(user).filter(
            approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED,
            centre_id__in=auth.selected_centre_ids,
        )
        qs = annotate_entitlement_money(qs)
        approved_amount = quantize_money(
            qs.aggregate(
                a=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY)
            )["a"]
            or ZERO
        )
        valid_paid = _money_sum(
            scoped_payouts_qs(user).filter(
                status=FacultyCompensationPayout.Status.POSTED,
                entitlement_id__in=qs.values("pk"),
            )
        )
        outstanding = quantize_money(approved_amount - valid_paid)
        unpaid_count = qs.filter(valid_paid_amount=0, calculated_amount__gt=0).count()
        partially_paid_count = qs.filter(
            valid_paid_amount__gt=0, valid_paid_amount__lt=F("calculated_amount")
        ).count()
        outstanding_count = qs.filter(outstanding_amount__gt=0).count()
        pending = scoped_entitlements_qs(user).filter(
            approval_status=FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL,
            centre_id__in=auth.selected_centre_ids,
        )
        pend_agg = pending.aggregate(
            c=Count("id"),
            a=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
        )

        from types import SimpleNamespace

        obl = SimpleNamespace(
            outstanding_amount=outstanding,
            outstanding_entitlement_count=outstanding_count,
            pending_approval_amount=quantize_money(pend_agg["a"] or ZERO),
            pending_approval_count=int(pend_agg["c"] or 0),
            unpaid_count=unpaid_count,
            partially_paid_count=partially_paid_count,
        )
    else:
        obl = faculty_current_obligations(user, filters=filters)

    values = {
        "UF-FC-PAY": (obl.outstanding_amount, obl.outstanding_entitlement_count, ("APPROVED",)),
        "UF-FC-PEND": (obl.pending_approval_amount, obl.pending_approval_count, ("PENDING_APPROVAL",)),
        "UF-FC-UNPAID": (ZERO, obl.unpaid_count, ("UNPAID",)),
        "UF-FC-PARTIAL": (ZERO, obl.partially_paid_count, ("PARTIALLY_PAID",)),
    }
    amount, count, states = values[metric_id]
    if metric_id in ("UF-FC-UNPAID", "UF-FC-PARTIAL"):
        env = _balance_money(
            definition,
            amount=ZERO,
            count=count,
            date_ctx=date_ctx,
            auth=auth,
            centre_scope_mode=auth.centre_scope_mode.value,
            centre_ids=tuple(sorted(auth.selected_centre_ids)),
            lifecycle_states=states,
        )
        return MetricEnvelope(
            metric_id=env.metric_id,
            availability=env.availability,
            amount=None,
            count=count,
            currency=None,
            unit="count",
            family=env.family,
            domain=env.domain,
            date_basis=env.date_basis,
            period_start=None,
            period_end=None,
            as_of=date_ctx.as_of,
            centre_scope_mode=env.centre_scope_mode,
            reason_code=env.reason_code,
            message=env.message,
            drill_down=env.drill_down,
            extra=env.extra,
        )
    return _balance_money(
        definition,
        amount=amount,
        count=count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=states,
    )


def evaluate_uf_pay_total(
    user,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    """UF-PAY-TOTAL = vendor + reimb + faculty payables when compatible."""
    definition = get_metric_definition("UF-PAY-TOTAL")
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

    vendor = evaluate_expense_balance_metric(user, "UF-EXP-VENDOR", auth, date_ctx)
    reimb = evaluate_expense_balance_metric(user, "UF-EXP-REIMB", auth, date_ctx)
    fc = evaluate_faculty_balance_metric(user, "UF-FC-PAY", auth, date_ctx)

    for part, label in (
        (vendor, "vendor payables"),
        (reimb, "employee reimbursement payables"),
        (fc, "faculty compensation payables"),
    ):
        if part.availability == MetricAvailability.RESTRICTED:
            return _restricted(
                definition,
                reason=part.reason_code,
                message=f"Required component restricted: {label}.",
                date_ctx=date_ctx,
                auth=auth,
            )
        if part.availability != MetricAvailability.AVAILABLE:
            return _unavailable(
                definition,
                reason=part.reason_code,
                message=f"Required component unavailable: {label}.",
                date_ctx=date_ctx,
                auth=auth,
            )

    total = quantize_money(vendor.amount + reimb.amount + fc.amount)
    return _balance_money(
        definition,
        amount=total,
        count=None,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=("DERIVED_PAYABLES",),
    )


BALANCE_METRIC_IDS = frozenset(
    {
        "UF-STU-RECV",
        "UF-STU-PEND-ADM",
        "UF-STU-OD",
        "UF-STU-DUE-TODAY",
        "UF-STU-UPCOMING",
        "UF-STU-UNSCHED",
        "UF-STU-REVIEW",
        "UF-EXP-VENDOR",
        "UF-EXP-REIMB",
        "UF-EXP-PEND",
        "UF-EXP-RETRO",
        "UF-FC-PAY",
        "UF-FC-PEND",
        "UF-FC-UNPAID",
        "UF-FC-PARTIAL",
        "UF-PAY-TOTAL",
    }
)
