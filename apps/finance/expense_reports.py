"""Authoritative expense reporting aggregates (P018-B6 / EX17). Read-only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Iterable

from django.db.models import Count, DecimalField, Exists, F, OuterRef, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncMonth

from common.permissions import can_view_expenses

from .expense_listing import _annotate_paid_amount
from .expense_payments import ExpenseDerivedPaymentStatus
from .expense_report_periods import ReportPeriod, resolve_report_period
from .expenses import get_scoped_expenses
from .fee_followups import business_today
from .models import Expense, ExpensePayment, RecurringExpense, RecurringExpenseOccurrence
from .recurring_expenses import get_scoped_recurring_expenses, recurring_summary_stats
from .services import quantize_money

ZERO = Decimal("0.00")


def _money_sum(qs, field: str = "amount") -> Decimal:
    total = qs.aggregate(total=Sum(field)).get("total")
    return quantize_money(total or ZERO)


def scoped_expenses_qs(user):
    if not can_view_expenses(user):
        return Expense.objects.none()
    return get_scoped_expenses(user)


def scoped_payments_qs(user, *, status: str | None = ExpensePayment.Status.POSTED):
    """Payment rows for expenses in the user's centre scope."""
    expense_ids = scoped_expenses_qs(user).values("pk")
    qs = ExpensePayment.objects.filter(expense_id__in=expense_ids)
    if status:
        qs = qs.filter(status=status)
    return qs.select_related("expense", "recorded_by", "reversed_by")


def apply_expense_report_filters(queryset, filters: dict):
    """Extend register filters for reports/register without join multiplication."""
    category = filters.get("category")
    if category is not None:
        queryset = queryset.filter(category_id=category.pk)
    classification = (filters.get("funding_classification") or "").strip()
    if classification:
        queryset = queryset.filter(funding_classification=classification)
    vendor = (filters.get("vendor") or "").strip()
    if vendor:
        queryset = queryset.filter(vendor_name__icontains=vendor)
    expense_date_from = filters.get("expense_date_from")
    expense_date_to = filters.get("expense_date_to")
    if expense_date_from:
        queryset = queryset.filter(expense_date__gte=expense_date_from)
    if expense_date_to:
        queryset = queryset.filter(expense_date__lte=expense_date_to)
    origin = (filters.get("origin") or "").strip().upper()
    if origin == "RECURRING":
        queryset = queryset.filter(
            Exists(
                RecurringExpenseOccurrence.objects.filter(
                    expense_id=OuterRef("pk"),
                    status=RecurringExpenseOccurrence.Status.GENERATED,
                )
            )
        )
    elif origin == "NON_RECURRING":
        queryset = queryset.filter(
            ~Exists(
                RecurringExpenseOccurrence.objects.filter(
                    expense_id=OuterRef("pk"),
                    status=RecurringExpenseOccurrence.Status.GENERATED,
                )
            )
        )
    payment_mode = (filters.get("payment_mode") or "").strip()
    if payment_mode:
        # Expense has at least one matching valid POSTED payment (not entire amount).
        queryset = queryset.filter(
            Exists(
                ExpensePayment.objects.filter(
                    expense_id=OuterRef("pk"),
                    status=ExpensePayment.Status.POSTED,
                    mode=payment_mode,
                )
            )
        )
    return queryset


def annotate_register_money(queryset):
    """Annotate valid settled + outstanding for approved rows (subquery, no join multiply)."""
    qs = _annotate_paid_amount(queryset)
    return qs.annotate(
        outstanding_amount=Coalesce(
            F("amount") - F("paid_amount"),
            Value(0),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    )


def register_payment_status_label(expense) -> str:
    if expense.approval_status != Expense.ApprovalStatus.APPROVED:
        return ExpenseDerivedPaymentStatus.N_A
    paid = getattr(expense, "paid_amount", None)
    if paid is None:
        return ExpenseDerivedPaymentStatus.N_A
    if paid <= 0:
        return ExpenseDerivedPaymentStatus.UNPAID
    if paid < expense.amount:
        return ExpenseDerivedPaymentStatus.PARTIALLY_PAID
    return ExpenseDerivedPaymentStatus.FULLY_PAID


@dataclass(frozen=True)
class ObligationSnapshot:
    """Current approved obligations (not period approval events unless labelled)."""

    approved_count: int
    approved_amount: Decimal
    vendor_payable: Decimal
    reimbursement_payable: Decimal
    combined_payable: Decimal
    retrospective_pending_count: int
    as_of: date


def current_approved_obligations(user, *, filters: dict | None = None) -> ObligationSnapshot:
    """Current APPROVED expenses — date filter on expense_date is cohort selection only."""
    today = business_today()
    qs = scoped_expenses_qs(user).filter(approval_status=Expense.ApprovalStatus.APPROVED)
    if filters:
        qs = apply_expense_report_filters(qs, filters)
    qs = annotate_register_money(qs)
    agg = qs.aggregate(
        approved_count=Count("id"),
        approved_amount=Coalesce(
            Sum("amount"),
            Value(0),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        ),
    )
    vendor_qs = qs.filter(
        funding_classification=Expense.FundingClassification.ORG_OBLIGATION
    )
    reimb_qs = qs.filter(
        funding_classification=Expense.FundingClassification.EMPLOYEE_FUNDED
    )
    vendor_payable = _payable_total(vendor_qs)
    reimbursement_payable = _payable_total(reimb_qs)
    retrospective_pending = qs.filter(
        funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
        paid_amount=0,
    ).count()
    return ObligationSnapshot(
        approved_count=int(agg["approved_count"] or 0),
        approved_amount=quantize_money(agg["approved_amount"] or ZERO),
        vendor_payable=vendor_payable,
        reimbursement_payable=reimbursement_payable,
        combined_payable=quantize_money(vendor_payable + reimbursement_payable),
        retrospective_pending_count=retrospective_pending,
        as_of=today,
    )


def _payable_total(annotated_approved_qs) -> Decimal:
    """Sum max(amount - paid, 0) without clamping negatives — surface as-is; flag anomalies separately."""
    qs = annotate_register_money(annotated_approved_qs)
    total = ZERO
    # Aggregate in DB: Sum(amount - paid_amount)
    row = qs.aggregate(
        total=Coalesce(
            Sum(F("amount") - F("paid_amount")),
            Value(0),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        )
    )
    return quantize_money(row["total"] or ZERO)


@dataclass(frozen=True)
class PaymentActivitySnapshot:
    """Payment-period metrics. Date basis = actual payment_date / reversed_at date."""

    valid_posted_amount: Decimal
    valid_posted_count: int
    gross_recorded_amount: Decimal
    gross_recorded_count: int
    reversal_adjustment_amount: Decimal
    reversal_count: int
    net_adjusted_amount: Decimal
    period: ReportPeriod


def payment_activity_for_period(
    user, period: ReportPeriod, *, filters: dict | None = None
) -> PaymentActivitySnapshot:
    """
    Gross = payments with payment_date in period (any status recorded in period originally).
    We treat gross as rows whose payment_date is in period (POSTED or later REVERSED).
    Valid posted = currently POSTED with payment_date in period.
    Reversal adjustments = REVERSED with reversed_at local date in period (amount positive as adjustment).
    Net adjusted = gross_recorded (by payment_date in period) - reversals (by reverse date in period).
    """
    expense_ids = scoped_expenses_qs(user).values("pk")
    if filters:
        expense_ids = apply_expense_report_filters(
            scoped_expenses_qs(user), filters
        ).values("pk")

    base = ExpensePayment.objects.filter(expense_id__in=expense_ids)
    valid = base.filter(
        status=ExpensePayment.Status.POSTED,
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    # Gross originally recorded by payment_date: include current POSTED and REVERSED
    # that were originally paid in the period (payment_date in period).
    gross = base.filter(
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    reversals = base.filter(
        status=ExpensePayment.Status.REVERSED,
        reversed_at__date__gte=period.start,
        reversed_at__date__lte=period.end,
    )
    valid_amt = _money_sum(valid)
    gross_amt = _money_sum(gross)
    rev_amt = _money_sum(reversals)
    return PaymentActivitySnapshot(
        valid_posted_amount=valid_amt,
        valid_posted_count=valid.count(),
        gross_recorded_amount=gross_amt,
        gross_recorded_count=gross.count(),
        reversal_adjustment_amount=rev_amt,
        reversal_count=reversals.count(),
        net_adjusted_amount=quantize_money(gross_amt - rev_amt),
        period=period,
    )


def operational_counts(user, *, filters: dict | None = None) -> dict:
    qs = scoped_expenses_qs(user)
    if filters:
        qs = apply_expense_report_filters(qs, filters)
    pending = qs.filter(approval_status=Expense.ApprovalStatus.PENDING_APPROVAL)
    draft = qs.filter(approval_status=Expense.ApprovalStatus.DRAFT)
    rejected = qs.filter(approval_status=Expense.ApprovalStatus.REJECTED)
    cancelled = qs.filter(approval_status=Expense.ApprovalStatus.CANCELLED)
    retro_pending = qs.filter(
        approval_status=Expense.ApprovalStatus.APPROVED,
        funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
    )
    retro_pending = annotate_register_money(retro_pending).filter(paid_amount=0)
    anomalies = detect_payment_anomalies(user)
    return {
        "pending_approval_count": pending.count(),
        "pending_approval_amount": _money_sum(pending),
        "draft_count": draft.count(),
        "rejected_count": rejected.count(),
        "cancelled_count": cancelled.count(),
        "retrospective_recognition_pending_count": retro_pending.count(),
        "anomaly_count": len(anomalies),
        "anomalies": anomalies[:20],
    }


def detect_payment_anomalies(user) -> list[dict]:
    """Surface integrity exceptions without mutating data."""
    issues = []
    approved = annotate_register_money(
        scoped_expenses_qs(user).filter(approval_status=Expense.ApprovalStatus.APPROVED)
    )
    for exp in approved.filter(paid_amount__gt=F("amount"))[:50]:
        issues.append(
            {
                "code": "OVERPAY",
                "expense_id": exp.pk,
                "expense_number": exp.expense_number,
                "message": "Valid posted payments exceed approved amount.",
            }
        )
    return issues


def category_obligation_report(user, *, filters: dict | None = None) -> list[dict]:
    qs = scoped_expenses_qs(user).filter(approval_status=Expense.ApprovalStatus.APPROVED)
    if filters:
        qs = apply_expense_report_filters(qs, filters)
    qs = annotate_register_money(qs)
    rows = (
        qs.values("category_id", "category_name_snapshot", "category_code_snapshot")
        .annotate(
            expense_count=Count("id"),
            approved_amount=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            settled_amount=Coalesce(
                Sum("paid_amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            outstanding_amount=Coalesce(
                Sum(F("amount") - F("paid_amount")),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
        )
        .order_by("category_name_snapshot", "category_id")
    )
    return [
        {
            "category_id": r["category_id"],
            "category_name": r["category_name_snapshot"],
            "category_code": r["category_code_snapshot"] or "",
            "expense_count": r["expense_count"],
            "approved_amount": quantize_money(r["approved_amount"]),
            "settled_amount": quantize_money(r["settled_amount"]),
            "outstanding_amount": quantize_money(r["outstanding_amount"]),
            "date_basis": "Current approved obligations (expense cohort filters apply)",
        }
        for r in rows
    ]


def centre_obligation_report(user, *, filters: dict | None = None) -> list[dict]:
    qs = scoped_expenses_qs(user)
    if filters:
        qs = apply_expense_report_filters(qs, filters)
    approved = annotate_register_money(
        qs.filter(approval_status=Expense.ApprovalStatus.APPROVED)
    )
    pending = qs.filter(approval_status=Expense.ApprovalStatus.PENDING_APPROVAL)
    approved_rows = {
        r["centre_id"]: r
        for r in approved.values(
            "centre_id", "centre_code_snapshot", "centre_name_snapshot"
        ).annotate(
            approved_amount=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            outstanding_amount=Coalesce(
                Sum(F("amount") - F("paid_amount")),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            approved_count=Count("id"),
        )
    }
    pending_rows = {
        r["centre_id"]: r["pending_count"]
        for r in pending.values("centre_id").annotate(pending_count=Count("id"))
    }
    # Valid payments by centre snapshot on payment
    period = (filters or {}).get("period")
    pay_qs = scoped_payments_qs(user)
    if period is not None:
        pay_qs = pay_qs.filter(
            payment_date__gte=period.start, payment_date__lte=period.end
        )
    pay_rows = {
        r["centre_id_snapshot"]: r["paid"]
        for r in pay_qs.values("centre_id_snapshot").annotate(paid=Sum("amount"))
    }
    centre_ids = set(approved_rows) | set(pending_rows) | set(pay_rows)
    out = []
    for cid in sorted(centre_ids, key=lambda x: (approved_rows.get(x, {}).get("centre_name_snapshot") or str(x))):
        a = approved_rows.get(cid, {})
        out.append(
            {
                "centre_id": cid,
                "centre_code": a.get("centre_code_snapshot") or "",
                "centre_name": a.get("centre_name_snapshot") or f"Centre #{cid}",
                "approved_amount": quantize_money(a.get("approved_amount") or ZERO),
                "outstanding_amount": quantize_money(a.get("outstanding_amount") or ZERO),
                "approved_count": int(a.get("approved_count") or 0),
                "valid_payments": quantize_money(pay_rows.get(cid) or ZERO),
                "pending_approval_count": int(pending_rows.get(cid) or 0),
            }
        )
    return out


def _month_bucket(value: date | datetime | None) -> date | None:
    """Normalize TruncMonth keys (SQLite may mix date and datetime)."""
    if value is None:
        return None
    if isinstance(value, datetime):
        value = value.date()
    return date(value.year, value.month, 1)


def monthly_analysis(user, period: ReportPeriod, *, filters: dict | None = None) -> list[dict]:
    """Separate series by date basis — do not merge into one misleading total."""
    expense_ids = apply_expense_report_filters(
        scoped_expenses_qs(user), filters or {}
    ).values("pk")
    approved = Expense.objects.filter(
        pk__in=expense_ids,
        approval_status=Expense.ApprovalStatus.APPROVED,
        expense_date__gte=period.start,
        expense_date__lte=period.end,
    )
    approved_by_month = {
        _month_bucket(r["month"]): r
        for r in approved.annotate(month=TruncMonth("expense_date"))
        .values("month")
        .annotate(
            amount=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            count=Count("id"),
        )
    }
    payments = ExpensePayment.objects.filter(expense_id__in=expense_ids)
    valid_by_month = {
        _month_bucket(r["month"]): r
        for r in payments.filter(
            status=ExpensePayment.Status.POSTED,
            payment_date__gte=period.start,
            payment_date__lte=period.end,
        )
        .annotate(month=TruncMonth("payment_date"))
        .values("month")
        .annotate(
            amount=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            count=Count("id"),
        )
    }
    gross_by_month = {
        _month_bucket(r["month"]): r
        for r in payments.filter(
            payment_date__gte=period.start,
            payment_date__lte=period.end,
        )
        .annotate(month=TruncMonth("payment_date"))
        .values("month")
        .annotate(
            amount=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            count=Count("id"),
        )
    }
    rev_by_month = {
        _month_bucket(r["month"]): r
        for r in payments.filter(
            status=ExpensePayment.Status.REVERSED,
            reversed_at__date__gte=period.start,
            reversed_at__date__lte=period.end,
        )
        .annotate(month=TruncMonth("reversed_at"))
        .values("month")
        .annotate(
            amount=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            count=Count("id"),
        )
    }
    months = sorted(
        {
            *approved_by_month.keys(),
            *valid_by_month.keys(),
            *gross_by_month.keys(),
            *rev_by_month.keys(),
        }
    )
    rows = []
    for m in months:
        if m is None:
            continue
        approved_amt = quantize_money(
            (approved_by_month.get(m) or {}).get("amount") or ZERO
        )
        valid_amt = quantize_money((valid_by_month.get(m) or {}).get("amount") or ZERO)
        gross_amt = quantize_money((gross_by_month.get(m) or {}).get("amount") or ZERO)
        rev_amt = quantize_money((rev_by_month.get(m) or {}).get("amount") or ZERO)
        rows.append(
            {
                "month": m,
                "approved_obligations_expense_date": approved_amt,
                "approved_count": int((approved_by_month.get(m) or {}).get("count") or 0),
                "valid_payments_payment_date": valid_amt,
                "gross_recorded_payment_date": gross_amt,
                "reversal_adjustments_reversal_date": rev_amt,
                "net_adjusted": quantize_money(gross_amt - rev_amt),
            }
        )
    return rows


def vendor_obligation_report(user, *, filters: dict | None = None) -> list[dict]:
    qs = scoped_expenses_qs(user).filter(
        approval_status=Expense.ApprovalStatus.APPROVED,
        funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
    )
    if filters:
        qs = apply_expense_report_filters(qs, filters)
    qs = annotate_register_money(qs)
    rows = (
        qs.values("vendor_name")
        .annotate(
            expense_count=Count("id"),
            approved_amount=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            settled_amount=Coalesce(
                Sum("paid_amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
            outstanding_amount=Coalesce(
                Sum(F("amount") - F("paid_amount")),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
        )
        .order_by("vendor_name")
    )
    out = []
    for r in rows:
        name = (r["vendor_name"] or "").strip() or "(Unspecified vendor)"
        out.append(
            {
                "vendor_name": name,
                "expense_count": r["expense_count"],
                "approved_amount": quantize_money(r["approved_amount"]),
                "settled_amount": quantize_money(r["settled_amount"]),
                "outstanding_amount": quantize_money(r["outstanding_amount"]),
                "normalization": "Exact vendor_name match; similar names are not merged.",
            }
        )
    return out


def payment_mode_report(
    user, period: ReportPeriod, *, filters: dict | None = None
) -> list[dict]:
    expense_ids = apply_expense_report_filters(
        scoped_expenses_qs(user), filters or {}
    ).values("pk")
    qs = ExpensePayment.objects.filter(
        expense_id__in=expense_ids,
        status=ExpensePayment.Status.POSTED,
        payment_date__gte=period.start,
        payment_date__lte=period.end,
    )
    rows = (
        qs.values("mode")
        .annotate(
            payment_count=Count("id"),
            amount=Coalesce(
                Sum("amount"),
                Value(0),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
        )
        .order_by("mode")
    )
    total = _money_sum(qs)
    out = []
    for r in rows:
        amt = quantize_money(r["amount"])
        out.append(
            {
                "mode": r["mode"],
                "mode_label": dict(ExpensePayment.Mode.choices).get(r["mode"], r["mode"]),
                "payment_count": r["payment_count"],
                "amount": amt,
                "date_basis": "Actual payment_date (POSTED only)",
            }
        )
    out.append(
        {
            "mode": "_TOTAL",
            "mode_label": "Total valid payments",
            "payment_count": qs.count(),
            "amount": total,
            "date_basis": "Actual payment_date (POSTED only)",
        }
    )
    return out


def outstanding_payables_queryset(user, *, payable_kind: str = "", payment_status: str = ""):
    qs = annotate_register_money(
        scoped_expenses_qs(user).filter(approval_status=Expense.ApprovalStatus.APPROVED)
    )
    kind = (payable_kind or "").strip().upper()
    if kind == "VENDOR":
        qs = qs.filter(funding_classification=Expense.FundingClassification.ORG_OBLIGATION)
    elif kind == "REIMBURSEMENT":
        qs = qs.filter(
            funding_classification=Expense.FundingClassification.EMPLOYEE_FUNDED
        )
    elif kind == "RETROSPECTIVE":
        qs = qs.filter(
            funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID
        )
    ps = (payment_status or "").strip().upper()
    if ps == "UNPAID":
        qs = qs.filter(paid_amount=0)
    elif ps == "PARTIALLY_PAID":
        qs = qs.filter(paid_amount__gt=0, paid_amount__lt=F("amount"))
    # Exclude fully paid from default payable workspace unless explicitly requested
    if not ps:
        qs = qs.filter(paid_amount__lt=F("amount"))
    return qs.order_by("due_date", "expense_date", "id")


def aging_bucket(due: date | None, *, today: date) -> str:
    if due is None:
        return "NO_DUE_DATE"
    delta = (today - due).days
    if delta < 0:
        return "NOT_YET_DUE"
    if delta == 0:
        return "DUE_TODAY"
    if delta <= 7:
        return "1_7"
    if delta <= 15:
        return "8_15"
    if delta <= 30:
        return "16_30"
    if delta <= 60:
        return "31_60"
    return "61_PLUS"


def approval_status_report(user, *, filters: dict | None = None) -> dict:
    qs = scoped_expenses_qs(user)
    if filters:
        qs = apply_expense_report_filters(qs, filters)
    rows = []
    for status, label in Expense.ApprovalStatus.choices:
        subset = qs.filter(approval_status=status)
        rows.append(
            {
                "status": status,
                "label": label,
                "count": subset.count(),
                "amount": _money_sum(subset),
            }
        )
    return {"rows": rows}


def reversal_register_qs(user, period: ReportPeriod | None = None):
    qs = scoped_payments_qs(user, status=ExpensePayment.Status.REVERSED)
    if period is not None:
        qs = qs.filter(
            reversed_at__date__gte=period.start,
            reversed_at__date__lte=period.end,
        )
    return qs.order_by("-reversed_at", "-id")


def reimbursement_report(user, *, filters: dict | None = None) -> dict:
    qs = scoped_expenses_qs(user).filter(
        funding_classification=Expense.FundingClassification.EMPLOYEE_FUNDED
    )
    if filters:
        qs = apply_expense_report_filters(qs, filters)
    approved = annotate_register_money(
        qs.filter(approval_status=Expense.ApprovalStatus.APPROVED)
    )
    pending = qs.filter(approval_status=Expense.ApprovalStatus.PENDING_APPROVAL)
    rejected = qs.filter(approval_status=Expense.ApprovalStatus.REJECTED)
    expense_ids = qs.values("pk")
    valid_reimb = ExpensePayment.objects.filter(
        expense_id__in=expense_ids,
        status=ExpensePayment.Status.POSTED,
        payment_kind=ExpensePayment.PaymentKind.REIMBURSEMENT,
    )
    reversed_reimb = ExpensePayment.objects.filter(
        expense_id__in=expense_ids,
        status=ExpensePayment.Status.REVERSED,
        payment_kind=ExpensePayment.PaymentKind.REIMBURSEMENT,
    )
    return {
        "approved_claim_amount": _money_sum(approved),
        "approved_claim_count": approved.count(),
        "outstanding_reimbursement": _payable_total(approved),
        "valid_reimbursements": _money_sum(valid_reimb),
        "pending_count": pending.count(),
        "rejected_count": rejected.count(),
        "reversed_count": reversed_reimb.count(),
        "note": "Employee personal spend is not organization cash outflow until reimbursement payment.",
    }


def retrospective_report(user, *, filters: dict | None = None) -> dict:
    """EX07-aligned retrospective recognition metrics (B4A contract preserved)."""
    qs = scoped_expenses_qs(user).filter(
        funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID
    )
    if filters:
        qs = apply_expense_report_filters(qs, filters)
    pending_approval = qs.filter(
        approval_status=Expense.ApprovalStatus.PENDING_APPROVAL
    )
    approved = annotate_register_money(
        qs.filter(approval_status=Expense.ApprovalStatus.APPROVED)
    )
    rejected = qs.filter(approval_status=Expense.ApprovalStatus.REJECTED)
    recognized = ExpensePayment.objects.filter(
        expense_id__in=qs.values("pk"),
        status=ExpensePayment.Status.POSTED,
        payment_kind=ExpensePayment.PaymentKind.RETROSPECTIVE_ORG,
    )
    reversed_rec = ExpensePayment.objects.filter(
        expense_id__in=qs.values("pk"),
        status=ExpensePayment.Status.REVERSED,
        payment_kind=ExpensePayment.PaymentKind.RETROSPECTIVE_ORG,
    )
    recognition_pending = approved.filter(paid_amount=0)
    return {
        "pending_approval_count": pending_approval.count(),
        "approved_recognition_pending_count": recognition_pending.count(),
        "recognized_payment_amount": _money_sum(recognized),
        "recognized_payment_count": recognized.count(),
        "rejected_count": rejected.count(),
        "reversed_recognition_count": reversed_rec.count(),
        "note": "Verified historical company disbursements remain visible; no duplicate recognition.",
    }


def recurring_expense_report(user) -> dict:
    stats = recurring_summary_stats(user)
    scoped = get_scoped_recurring_expenses(user)
    occ = RecurringExpenseOccurrence.objects.filter(recurring_id__in=scoped.values("pk"))
    generated = occ.filter(status=RecurringExpenseOccurrence.Status.GENERATED)
    skipped = occ.filter(status=RecurringExpenseOccurrence.Status.SKIPPED)
    expected_fixed = scoped.filter(
        status=RecurringExpense.Status.ACTIVE,
        amount_type=RecurringExpense.AmountType.FIXED,
        expected_amount__isnull=False,
    )
    return {
        **stats,
        "generated_occurrence_count": generated.count(),
        "skipped_occurrence_count": skipped.count(),
        "active_fixed_expected_sum": _money_sum(expected_fixed, "expected_amount"),
        "exclusion_note": (
            "Recurring expected amounts are planning estimates and are excluded "
            "from actual expenditure and approved obligation totals."
        ),
    }


def financial_overview(user, period: ReportPeriod, *, filters: dict | None = None) -> dict:
    obligations = current_approved_obligations(user, filters=filters)
    payments = payment_activity_for_period(user, period, filters=filters)
    ops = operational_counts(user, filters=filters)
    return {
        "period": period,
        "obligations": obligations,
        "payments": payments,
        "operational": ops,
        "historical_balance_limitation": (
            "Historical as-of payable balances are not reconstructed in B6. "
            "Payable figures are current balances as of the business date shown."
        ),
        "as_of": business_today(),
    }


def approved_amount_no_join_multiply(user) -> Decimal:
    """Guard helper for join-multiplication tests — Sum on expense base only."""
    qs = scoped_expenses_qs(user).filter(approval_status=Expense.ApprovalStatus.APPROVED)
    return _money_sum(qs)
