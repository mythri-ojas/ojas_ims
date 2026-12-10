"""Faculty compensation reporting aggregates (P019-B5). Read-only. EX20 preserved."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import (
    Case,
    Count,
    DecimalField,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
    When,
)
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone

from common.choices import PaymentStatus
from common.permissions import (
    can_view_faculty_compensation_reports,
    can_view_payment_details,
)

from .expense_report_periods import ReportPeriod, resolve_report_period
from .faculty_compensation_entitlements import get_scoped_entitlements
from .faculty_compensation_payouts import (
    SETTLEMENT_FULL,
    SETTLEMENT_NA,
    SETTLEMENT_PARTIAL,
    SETTLEMENT_UNPAID,
    get_scoped_payouts,
)
from .fee_followups import business_today
from .models import FacultyCompensationEntitlement, FacultyCompensationPayout, Payment
from .services import quantize_money

ZERO = Decimal("0.00")
MONEY = DecimalField(max_digits=14, decimal_places=2)

# Reliable historical as-of outstanding reconstruction is not supported in R1 B5.
HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED = False


def _money_sum(qs, field: str = "amount") -> Decimal:
    total = qs.aggregate(total=Sum(field)).get("total")
    return quantize_money(total or ZERO)


def scoped_entitlements_qs(user):
    if not can_view_faculty_compensation_reports(user):
        return FacultyCompensationEntitlement.objects.none()
    return get_scoped_entitlements(user)


def scoped_payouts_qs(user, *, status: str | None = None):
    if not can_view_faculty_compensation_reports(user):
        return FacultyCompensationPayout.objects.none()
    qs = get_scoped_payouts(user)
    if status:
        qs = qs.filter(status=status)
    return qs


def annotate_entitlement_money(queryset):
    """Annotate valid POSTED paid + outstanding via subquery (no payout join multiply)."""
    paid_sq = (
        FacultyCompensationPayout.objects.filter(
            entitlement_id=OuterRef("pk"),
            status=FacultyCompensationPayout.Status.POSTED,
        )
        .values("entitlement_id")
        .annotate(total=Sum("amount"))
        .values("total")[:1]
    )
    return queryset.annotate(
        valid_paid_amount=Coalesce(
            Subquery(paid_sq, output_field=MONEY),
            Value(ZERO),
            output_field=MONEY,
        )
    ).annotate(
        outstanding_amount=F("calculated_amount") - F("valid_paid_amount"),
    )


def settlement_status_from_annotated(entitlement) -> str:
    if entitlement.approval_status != FacultyCompensationEntitlement.ApprovalStatus.APPROVED:
        return SETTLEMENT_NA
    paid = quantize_money(getattr(entitlement, "valid_paid_amount", ZERO) or ZERO)
    approved = quantize_money(entitlement.calculated_amount)
    if paid < ZERO:
        return "INCONSISTENT"
    if paid == ZERO:
        return SETTLEMENT_UNPAID if approved > ZERO else SETTLEMENT_FULL
    if paid < approved:
        return SETTLEMENT_PARTIAL
    if paid == approved:
        return SETTLEMENT_FULL
    return "INCONSISTENT"


def apply_report_filters(queryset, filters: dict | None):
    """Centre / scheme / cohort filters. Authorization already applied on queryset."""
    if not filters:
        return queryset
    centre = filters.get("centre")
    if centre is not None:
        queryset = queryset.filter(centre_id=centre.pk)
    scheme = (filters.get("scheme") or "").strip()
    if scheme:
        queryset = queryset.filter(scheme_snapshot=scheme)
    faculty_id = filters.get("faculty_id")
    if faculty_id:
        queryset = queryset.filter(faculty_id=faculty_id)
    course_id = filters.get("course_id")
    if course_id:
        queryset = queryset.filter(course_id=course_id)
    batch_id = filters.get("batch_id")
    if batch_id:
        queryset = queryset.filter(batch_id=batch_id)
    return queryset


def apply_payout_report_filters(queryset, filters: dict | None):
    if not filters:
        return queryset
    centre = filters.get("centre")
    if centre is not None:
        queryset = queryset.filter(centre_id=centre.pk)
    scheme = (filters.get("scheme") or "").strip()
    if scheme:
        queryset = queryset.filter(scheme_snapshot=scheme)
    mode = (filters.get("mode") or "").strip()
    if mode:
        queryset = queryset.filter(mode=mode)
    faculty_id = filters.get("faculty_id")
    if faculty_id:
        queryset = queryset.filter(faculty_id_snapshot=faculty_id)
    return queryset


@dataclass(frozen=True)
class ObligationSnapshot:
    approved_count: int
    approved_amount: Decimal
    valid_paid_amount: Decimal
    outstanding_amount: Decimal
    unpaid_count: int
    partially_paid_count: int
    fully_paid_count: int
    outstanding_entitlement_count: int
    pending_approval_count: int
    pending_approval_amount: Decimal
    as_of: date
    date_basis: str = "Current approved obligations (not period approval events)"


def current_approved_obligations(user, *, filters: dict | None = None) -> ObligationSnapshot:
    today = business_today()
    qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
    )
    qs = apply_report_filters(qs, filters)
    qs = annotate_entitlement_money(qs)
    agg = qs.aggregate(
        approved_count=Count("id"),
        approved_amount=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
    )
    approved_amount = quantize_money(agg["approved_amount"] or ZERO)
    # Sum POSTED payouts separately — avoid Sum() over Subquery annotations (SQLite/Django).
    valid_paid_amount = _money_sum(
        scoped_payouts_qs(user).filter(
            status=FacultyCompensationPayout.Status.POSTED,
            entitlement_id__in=qs.values("pk"),
        )
    )
    outstanding_amount = quantize_money(approved_amount - valid_paid_amount)
    unpaid_count = qs.filter(valid_paid_amount=0, calculated_amount__gt=0).count()
    fully_paid_count = qs.filter(valid_paid_amount=F("calculated_amount")).count()
    partially_paid_count = qs.filter(
        valid_paid_amount__gt=0, valid_paid_amount__lt=F("calculated_amount")
    ).count()
    outstanding_entitlement_count = qs.filter(outstanding_amount__gt=0).count()
    pending = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL
    )
    pending = apply_report_filters(pending, filters)
    pending_agg = pending.aggregate(
        pending_approval_count=Count("id"),
        pending_approval_amount=Coalesce(
            Sum("calculated_amount"), Value(ZERO), output_field=MONEY
        ),
    )
    return ObligationSnapshot(
        approved_count=int(agg["approved_count"] or 0),
        approved_amount=approved_amount,
        valid_paid_amount=valid_paid_amount,
        outstanding_amount=outstanding_amount,
        unpaid_count=unpaid_count,
        partially_paid_count=partially_paid_count,
        fully_paid_count=fully_paid_count,
        outstanding_entitlement_count=outstanding_entitlement_count,
        pending_approval_count=int(pending_agg["pending_approval_count"] or 0),
        pending_approval_amount=quantize_money(
            pending_agg["pending_approval_amount"] or ZERO
        ),
        as_of=today,
    )


@dataclass(frozen=True)
class PayoutActivitySnapshot:
    valid_posted_amount: Decimal
    valid_posted_count: int
    gross_recorded_amount: Decimal
    gross_recorded_count: int
    reversal_adjustment_amount: Decimal
    reversal_count: int
    net_adjusted_amount: Decimal
    period: ReportPeriod


def payout_activity_for_period(
    user, period: ReportPeriod, *, filters: dict | None = None
) -> PayoutActivitySnapshot:
    base = apply_payout_report_filters(scoped_payouts_qs(user), filters)
    valid = base.filter(
        status=FacultyCompensationPayout.Status.POSTED,
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    gross = base.filter(
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    reversals = base.filter(
        status=FacultyCompensationPayout.Status.REVERSED,
        reversed_at__date__gte=period.start,
        reversed_at__date__lte=period.end,
    )
    valid_amt = _money_sum(valid)
    gross_amt = _money_sum(gross)
    rev_amt = _money_sum(reversals)
    return PayoutActivitySnapshot(
        valid_posted_amount=valid_amt,
        valid_posted_count=valid.count(),
        gross_recorded_amount=gross_amt,
        gross_recorded_count=gross.count(),
        reversal_adjustment_amount=rev_amt,
        reversal_count=reversals.count(),
        net_adjusted_amount=quantize_money(gross_amt - rev_amt),
        period=period,
    )


def financial_overview(user, period: ReportPeriod, *, filters: dict | None = None) -> dict:
    obligations = current_approved_obligations(user, filters=filters)
    activity = payout_activity_for_period(user, period, filters=filters)
    return {
        "obligations": obligations,
        "activity": activity,
        "as_of": obligations.as_of,
        "period": period,
        "historical_as_of_supported": HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED,
    }


def outstanding_payables_queryset(user, *, filters: dict | None = None):
    qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
    )
    qs = apply_report_filters(qs, filters)
    qs = annotate_entitlement_money(qs).filter(outstanding_amount__gt=0)
    return qs.order_by("-outstanding_amount", "faculty_name_snapshot", "id")


def faculty_wise_report(user, *, filters: dict | None = None) -> list[dict]:
    qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
    )
    qs = apply_report_filters(qs, filters)
    qs = annotate_entitlement_money(qs)
    rows = (
        qs.values("faculty_id", "faculty_name_snapshot")
        .annotate(
            entitlement_count=Count("id"),
            batch_count=Count("batch_id", distinct=True),
            approved_amount=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
        )
        .order_by("faculty_name_snapshot", "faculty_id")
    )
    paid_by_faculty = {
        r["faculty_id_snapshot"]: quantize_money(r["paid"] or ZERO)
        for r in scoped_payouts_qs(user)
        .filter(
            status=FacultyCompensationPayout.Status.POSTED,
            entitlement_id__in=qs.values("pk"),
        )
        .values("faculty_id_snapshot")
        .annotate(paid=Sum("amount"))
    }
    out = []
    for r in rows:
        fac_qs = qs.filter(faculty_id=r["faculty_id"])
        approved_amount = quantize_money(r["approved_amount"])
        valid_paid_amount = paid_by_faculty.get(r["faculty_id"], ZERO)
        out.append(
            {
                "faculty_id": r["faculty_id"],
                "faculty_name": r["faculty_name_snapshot"],
                "entitlement_count": r["entitlement_count"],
                "batch_count": r["batch_count"],
                "approved_amount": approved_amount,
                "valid_paid_amount": valid_paid_amount,
                "outstanding_amount": quantize_money(approved_amount - valid_paid_amount),
                "unpaid_count": fac_qs.filter(
                    valid_paid_amount=0, calculated_amount__gt=0
                ).count(),
                "partially_paid_count": fac_qs.filter(
                    valid_paid_amount__gt=0,
                    valid_paid_amount__lt=F("calculated_amount"),
                ).count(),
                "fully_paid_count": fac_qs.filter(
                    valid_paid_amount=F("calculated_amount")
                ).count(),
                "date_basis": "Current approved obligations / current outstanding",
            }
        )
    return out


def batch_wise_report(user, *, filters: dict | None = None) -> list[dict]:
    qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED,
        batch_id__isnull=False,
    )
    qs = apply_report_filters(qs, filters)
    qs = annotate_entitlement_money(qs)
    rows = (
        qs.values(
            "batch_id",
            "batch_number_snapshot",
            "course_id",
            "course_name_snapshot",
            "faculty_id",
            "faculty_name_snapshot",
            "centre_id",
            "centre_name_snapshot",
            "scheme_snapshot",
        )
        .annotate(
            entitlement_count=Count("id"),
            approved_amount=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
            valid_paid_amount=Coalesce(Sum("valid_paid_amount"), Value(ZERO), output_field=MONEY),
            outstanding_amount=Coalesce(
                Sum("outstanding_amount"), Value(ZERO), output_field=MONEY
            ),
        )
        .order_by("batch_number_snapshot", "batch_id")
    )
    return [
        {
            "batch_id": r["batch_id"],
            "batch_number": r["batch_number_snapshot"],
            "course_id": r["course_id"],
            "course_name": r["course_name_snapshot"],
            "faculty_id": r["faculty_id"],
            "faculty_name": r["faculty_name_snapshot"],
            "centre_id": r["centre_id"],
            "centre_name": r["centre_name_snapshot"],
            "scheme": r["scheme_snapshot"],
            "entitlement_count": r["entitlement_count"],
            "approved_amount": quantize_money(r["approved_amount"]),
            "valid_paid_amount": quantize_money(r["valid_paid_amount"]),
            "outstanding_amount": quantize_money(r["outstanding_amount"]),
            "date_basis": "Current approved obligations attributed to batch",
        }
        for r in rows
    ]


def course_wise_report(user, *, filters: dict | None = None) -> list[dict]:
    qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
    )
    qs = apply_report_filters(qs, filters)
    qs = annotate_entitlement_money(qs)
    rows = (
        qs.values("course_id", "course_name_snapshot", "course_code_snapshot")
        .annotate(
            faculty_count=Count("faculty_id", distinct=True),
            batch_count=Count("batch_id", distinct=True),
            entitlement_count=Count("id"),
            approved_amount=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
            valid_paid_amount=Coalesce(Sum("valid_paid_amount"), Value(ZERO), output_field=MONEY),
            outstanding_amount=Coalesce(
                Sum("outstanding_amount"), Value(ZERO), output_field=MONEY
            ),
        )
        .order_by("course_name_snapshot", "course_id")
    )
    return [
        {
            "course_id": r["course_id"],
            "course_name": r["course_name_snapshot"],
            "course_code": r["course_code_snapshot"] or "",
            "faculty_count": r["faculty_count"],
            "batch_count": r["batch_count"],
            "entitlement_count": r["entitlement_count"],
            "approved_amount": quantize_money(r["approved_amount"]),
            "valid_paid_amount": quantize_money(r["valid_paid_amount"]),
            "outstanding_amount": quantize_money(r["outstanding_amount"]),
            "date_basis": "Current approved obligations (course attribution snapshot)",
        }
        for r in rows
    ]


def centre_wise_report(
    user, period: ReportPeriod, *, filters: dict | None = None
) -> list[dict]:
    qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
    )
    qs = apply_report_filters(qs, filters)
    qs = annotate_entitlement_money(qs)
    approved_rows = {
        r["centre_id"]: r
        for r in qs.values("centre_id", "centre_code_snapshot", "centre_name_snapshot").annotate(
            faculty_count=Count("faculty_id", distinct=True),
            batch_count=Count("batch_id", distinct=True),
            entitlement_count=Count("id"),
            approved_amount=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
            valid_paid_amount=Coalesce(Sum("valid_paid_amount"), Value(ZERO), output_field=MONEY),
            outstanding_amount=Coalesce(
                Sum("outstanding_amount"), Value(ZERO), output_field=MONEY
            ),
        )
    }
    pay = apply_payout_report_filters(scoped_payouts_qs(user), filters).filter(
        status=FacultyCompensationPayout.Status.POSTED,
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    pay_rows = {
        r["centre_id"]: r["paid"]
        for r in pay.values("centre_id").annotate(paid=Sum("amount"))
    }
    rev = apply_payout_report_filters(scoped_payouts_qs(user), filters).filter(
        status=FacultyCompensationPayout.Status.REVERSED,
        reversed_at__date__gte=period.start,
        reversed_at__date__lte=period.end,
    )
    rev_rows = {
        r["centre_id"]: r["rev"]
        for r in rev.values("centre_id").annotate(rev=Sum("amount"))
    }
    centre_ids = set(approved_rows) | set(pay_rows) | set(rev_rows)
    out = []
    for cid in sorted(
        centre_ids,
        key=lambda x: (approved_rows.get(x, {}).get("centre_name_snapshot") or str(x)),
    ):
        a = approved_rows.get(cid, {})
        out.append(
            {
                "centre_id": cid,
                "centre_code": a.get("centre_code_snapshot") or "",
                "centre_name": a.get("centre_name_snapshot") or f"Centre #{cid}",
                "faculty_count": int(a.get("faculty_count") or 0),
                "batch_count": int(a.get("batch_count") or 0),
                "entitlement_count": int(a.get("entitlement_count") or 0),
                "approved_amount": quantize_money(a.get("approved_amount") or ZERO),
                "valid_paid_current": quantize_money(a.get("valid_paid_amount") or ZERO),
                "outstanding_amount": quantize_money(a.get("outstanding_amount") or ZERO),
                "period_valid_payouts": quantize_money(pay_rows.get(cid) or ZERO),
                "period_reversal_adjustments": quantize_money(rev_rows.get(cid) or ZERO),
            }
        )
    return out


def _month_bucket(value: date | datetime | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        value = timezone.localtime(value).date() if timezone.is_aware(value) else value.date()
    return date(value.year, value.month, 1)


def monthly_analysis(
    user, period: ReportPeriod, *, filters: dict | None = None, months: int = 6
) -> list[dict]:
    """Latest `months` calendar months ending at period.end (or today)."""
    end = period.end
    start_month = date(end.year, end.month, 1)
    # Walk back months-1
    cursor = start_month
    month_starts = []
    for _ in range(months):
        month_starts.append(cursor)
        if cursor.month == 1:
            cursor = date(cursor.year - 1, 12, 1)
        else:
            cursor = date(cursor.year, cursor.month - 1, 1)
    month_starts = list(reversed(month_starts))
    range_start = month_starts[0]

    approved_qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED,
        approved_at__date__gte=range_start,
        approved_at__date__lte=end,
    )
    approved_qs = apply_report_filters(approved_qs, filters)
    approved_by_month = {
        _month_bucket(r["m"]): r
        for r in approved_qs.annotate(m=TruncMonth("approved_at"))
        .values("m")
        .annotate(
            count=Count("id"),
            amount=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
        )
    }

    pay_base = apply_payout_report_filters(scoped_payouts_qs(user), filters)
    valid_by = {
        _month_bucket(r["m"]): r
        for r in pay_base.filter(
            status=FacultyCompensationPayout.Status.POSTED,
            payment_date__gte=range_start,
            payment_date__lte=end,
        )
        .annotate(m=TruncMonth("payment_date"))
        .values("m")
        .annotate(
            count=Count("id"),
            amount=Coalesce(Sum("amount"), Value(ZERO), output_field=MONEY),
        )
    }
    gross_by = {
        _month_bucket(r["m"]): r
        for r in pay_base.filter(payment_date__gte=range_start, payment_date__lte=end)
        .annotate(m=TruncMonth("payment_date"))
        .values("m")
        .annotate(
            count=Count("id"),
            amount=Coalesce(Sum("amount"), Value(ZERO), output_field=MONEY),
        )
    }
    rev_by = {
        _month_bucket(r["m"]): r
        for r in pay_base.filter(
            status=FacultyCompensationPayout.Status.REVERSED,
            reversed_at__date__gte=range_start,
            reversed_at__date__lte=end,
        )
        .annotate(m=TruncMonth("reversed_at"))
        .values("m")
        .annotate(
            count=Count("id"),
            amount=Coalesce(Sum("amount"), Value(ZERO), output_field=MONEY),
        )
    }

    out = []
    for m in month_starts:
        a = approved_by_month.get(m, {})
        v = valid_by.get(m, {})
        g = gross_by.get(m, {})
        r = rev_by.get(m, {})
        gross_amt = quantize_money(g.get("amount") or ZERO)
        rev_amt = quantize_money(r.get("amount") or ZERO)
        out.append(
            {
                "month": m,
                "label": m.strftime("%b %Y"),
                "approved_count": int(a.get("count") or 0),
                "approved_amount": quantize_money(a.get("amount") or ZERO),
                "valid_payout_amount": quantize_money(v.get("amount") or ZERO),
                "gross_recorded_amount": gross_amt,
                "reversal_adjustment_amount": rev_amt,
                "net_adjusted_amount": quantize_money(gross_amt - rev_amt),
            }
        )
    return out


def scheme_report(user, *, filters: dict | None = None) -> list[dict]:
    qs = scoped_entitlements_qs(user).filter(
        approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
    )
    qs = apply_report_filters(qs, filters)
    qs = annotate_entitlement_money(qs)
    rows = (
        qs.values("scheme_snapshot")
        .annotate(
            entitlement_count=Count("id"),
            approved_amount=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY),
            valid_paid_amount=Coalesce(Sum("valid_paid_amount"), Value(ZERO), output_field=MONEY),
            outstanding_amount=Coalesce(
                Sum("outstanding_amount"), Value(ZERO), output_field=MONEY
            ),
        )
        .order_by("scheme_snapshot")
    )
    return [
        {
            "scheme": r["scheme_snapshot"],
            "entitlement_count": r["entitlement_count"],
            "approved_amount": quantize_money(r["approved_amount"]),
            "valid_paid_amount": quantize_money(r["valid_paid_amount"]),
            "outstanding_amount": quantize_money(r["outstanding_amount"]),
            "date_basis": "Current approved obligations by scheme snapshot",
        }
        for r in rows
    ]


def payment_mode_report(
    user, period: ReportPeriod, *, filters: dict | None = None
) -> list[dict]:
    base = apply_payout_report_filters(scoped_payouts_qs(user), filters)
    valid = base.filter(
        status=FacultyCompensationPayout.Status.POSTED,
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    gross = base.filter(payment_date__gte=period.start, payment_date__lte=period.end)
    rev = base.filter(
        status=FacultyCompensationPayout.Status.REVERSED,
        reversed_at__date__gte=period.start,
        reversed_at__date__lte=period.end,
    )
    modes = [c[0] for c in FacultyCompensationPayout.Mode.choices]
    out = []
    cash_valid = ZERO
    online_valid = ZERO
    for mode in modes:
        v = valid.filter(mode=mode)
        g = gross.filter(mode=mode)
        r = rev.filter(mode=mode)
        v_amt = _money_sum(v)
        row = {
            "mode": mode,
            "valid_count": v.count(),
            "valid_amount": v_amt,
            "gross_amount": _money_sum(g),
            "reversal_adjustment_amount": _money_sum(r),
        }
        out.append(row)
        if mode == FacultyCompensationPayout.Mode.CASH:
            cash_valid = v_amt
        else:
            online_valid = quantize_money(online_valid + v_amt)
    total_valid = quantize_money(cash_valid + online_valid)
    return {
        "rows": out,
        "cash_valid": cash_valid,
        "online_valid": online_valid,
        "total_valid": total_valid,
        "reconciles": total_valid == _money_sum(valid),
    }


def reversal_register_qs(user, period: ReportPeriod, *, filters: dict | None = None):
    qs = apply_payout_report_filters(scoped_payouts_qs(user), filters).filter(
        status=FacultyCompensationPayout.Status.REVERSED,
        reversed_at__date__gte=period.start,
        reversed_at__date__lte=period.end,
    )
    return qs.select_related("entitlement", "centre", "reversed_by", "recorded_by").order_by(
        "-reversed_at", "-id"
    )


@dataclass(frozen=True)
class BatchContributionResult:
    available: bool
    unavailable_reason: str
    batch_id: int | None
    student_collections: Decimal | None
    approved_faculty_obligations: Decimal | None
    valid_faculty_payouts: Decimal | None
    obligation_based_contribution: Decimal | None
    recorded_collections_less_payouts: Decimal | None
    faculty_outstanding: Decimal | None
    label: str


def batch_contribution_report(
    user,
    *,
    batch_id: int | None,
    period: ReportPeriod,
    filters: dict | None = None,
) -> BatchContributionResult:
    """
    FC16: attributed POSTED student collections − valid faculty payouts (period).
    Also expose obligation-based contribution = collections − approved obligations.
    Neither is net profit. Ordinary Expense excluded.
    """
    label = "Batch contribution before other expenses — not net profit"
    if not batch_id:
        return BatchContributionResult(
            available=False,
            unavailable_reason="Select a batch to compute contribution.",
            batch_id=None,
            student_collections=None,
            approved_faculty_obligations=None,
            valid_faculty_payouts=None,
            obligation_based_contribution=None,
            recorded_collections_less_payouts=None,
            faculty_outstanding=None,
            label=label,
        )
    if not can_view_faculty_compensation_reports(user):
        return BatchContributionResult(
            available=False,
            unavailable_reason="Faculty compensation reporting access required.",
            batch_id=batch_id,
            student_collections=None,
            approved_faculty_obligations=None,
            valid_faculty_payouts=None,
            obligation_based_contribution=None,
            recorded_collections_less_payouts=None,
            faculty_outstanding=None,
            label=label,
        )
    if not can_view_payment_details(user):
        return BatchContributionResult(
            available=False,
            unavailable_reason="Student payment reporting permission required.",
            batch_id=batch_id,
            student_collections=None,
            approved_faculty_obligations=None,
            valid_faculty_payouts=None,
            obligation_based_contribution=None,
            recorded_collections_less_payouts=None,
            faculty_outstanding=None,
            label=label,
        )

    # Ensure at least one authorized entitlement/payout references this batch, or batch
    # appears on a scoped entitlement — otherwise deny (no unauthorized batch peek).
    scoped_ents = scoped_entitlements_qs(user).filter(batch_id=batch_id)
    if not scoped_ents.exists():
        # Allow if scoped payouts reference the batch snapshot.
        if not scoped_payouts_qs(user).filter(batch_id_snapshot=batch_id).exists():
            return BatchContributionResult(
                available=False,
                unavailable_reason="Batch is not in authorized faculty compensation scope.",
                batch_id=batch_id,
                student_collections=None,
                approved_faculty_obligations=None,
                valid_faculty_payouts=None,
                obligation_based_contribution=None,
                recorded_collections_less_payouts=None,
                faculty_outstanding=None,
                label=label,
            )

    collections = Payment.objects.filter(
        status=PaymentStatus.POSTED,
        batch_at_payment_id=batch_id,
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    student_total = _money_sum(collections)

    approved = annotate_entitlement_money(
        scoped_ents.filter(
            approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
        )
    )
    approved = apply_report_filters(approved, filters)
    approved_amt = quantize_money(
        approved.aggregate(
            t=Coalesce(Sum("calculated_amount"), Value(ZERO), output_field=MONEY)
        )["t"]
        or ZERO
    )
    outstanding = quantize_money(
        approved.aggregate(
            t=Coalesce(Sum("outstanding_amount"), Value(ZERO), output_field=MONEY)
        )["t"]
        or ZERO
    )

    payouts = scoped_payouts_qs(user).filter(
        status=FacultyCompensationPayout.Status.POSTED,
        batch_id_snapshot=batch_id,
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    payouts = apply_payout_report_filters(payouts, filters)
    payout_amt = _money_sum(payouts)

    return BatchContributionResult(
        available=True,
        unavailable_reason="",
        batch_id=batch_id,
        student_collections=student_total,
        approved_faculty_obligations=approved_amt,
        valid_faculty_payouts=payout_amt,
        obligation_based_contribution=quantize_money(student_total - approved_amt),
        recorded_collections_less_payouts=quantize_money(student_total - payout_amt),
        faculty_outstanding=outstanding,
        label=label,
    )
