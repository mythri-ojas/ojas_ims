"""Expense reports workspace views (P018-B6). Read-only GET."""

from __future__ import annotations

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.pagination import paginate_queryset
from common.permissions import can_view_expenses, expense_permission_flags, role_required

from .expense_listing import DEFAULT_PAGE_SIZE
from .expense_report_periods import PERIOD_CUSTOM, resolve_report_period
from .expense_reports import (
    approval_status_report,
    category_obligation_report,
    centre_obligation_report,
    financial_overview,
    monthly_analysis,
    outstanding_payables_queryset,
    payment_mode_report,
    recurring_expense_report,
    reimbursement_report,
    retrospective_report,
    reversal_register_qs,
    vendor_obligation_report,
)
from .forms_expense_reports import ExpenseReportFilterForm
from .models import ExpensePayment


def _parse_report_request(request):
    data = request.GET.copy() if request.GET else {}
    if not data.get("period"):
        data["period"] = "THIS_MONTH"
    if not data.get("report"):
        data["report"] = "overview"
    form = ExpenseReportFilterForm(data=data, user=request.user)
    if not form.is_valid():
        raise ValidationError(form.errors)
    cleaned = form.cleaned_data
    period = resolve_report_period(
        preset=cleaned.get("period"),
        start=cleaned.get("date_from"),
        end=cleaned.get("date_to"),
    )
    filters = {
        "centre": cleaned.get("centre"),
        "category": cleaned.get("category"),
        "funding_classification": cleaned.get("funding_classification") or "",
        "period": period,
    }
    report = (cleaned.get("report") or "overview").strip() or "overview"
    return form, period, filters, report, cleaned


@role_required(can_view_expenses)
@require_http_methods(["GET"])
def expense_reports(request):
    try:
        form, period, filters, report, cleaned = _parse_report_request(request)
    except ValidationError as exc:
        messages.error(request, "Invalid report filters.")
        return redirect("expense_reports")

    overview = financial_overview(request.user, period, filters=filters)
    context = {
        **expense_permission_flags(request.user),
        "filter_form": form,
        "period": period,
        "report": report,
        "overview": overview,
        "page_title": "Expense reports",
        "nav_reports": True,
    }

    list_url = reverse("expense_list")
    reports_url = reverse("expense_reports")
    context["drilldowns"] = {
        "approved": f"{list_url}?status=APPROVED",
        "pending": f"{list_url}?status=PENDING_APPROVAL",
        "unpaid": f"{list_url}?status=APPROVED&payment_status=UNPAID",
        "reimbursement": f"{list_url}?funding_classification=EMPLOYEE_FUNDED&status=APPROVED",
        "retrospective": f"{list_url}?funding_classification=ORG_ALREADY_PAID",
        "reversals": f"{reports_url}?report=reversals&period={period.preset}",
    }

    if report == "category":
        context["category_rows"] = category_obligation_report(
            request.user, filters=filters
        )
    elif report == "centre":
        context["centre_rows"] = centre_obligation_report(
            request.user, filters=filters
        )
    elif report == "monthly":
        context["monthly_rows"] = monthly_analysis(
            request.user, period, filters=filters
        )
    elif report == "vendor":
        context["vendor_rows"] = vendor_obligation_report(
            request.user, filters=filters
        )
    elif report == "payables":
        qs = outstanding_payables_queryset(
            request.user,
            payable_kind=cleaned.get("payable_kind") or "",
            payment_status=cleaned.get("payment_status") or "",
        )
        if filters.get("centre"):
            qs = qs.filter(centre=filters["centre"])
        if filters.get("category"):
            qs = qs.filter(category=filters["category"])
        page_obj = paginate_queryset(request, qs, per_page=DEFAULT_PAGE_SIZE)
        context["payables"] = page_obj.object_list
        context["page_obj"] = page_obj
    elif report == "payment_mode":
        context["mode_rows"] = payment_mode_report(
            request.user, period, filters=filters
        )
    elif report == "approval":
        context["approval"] = approval_status_report(request.user, filters=filters)
    elif report == "reversals":
        qs = reversal_register_qs(request.user, period)
        page_obj = paginate_queryset(request, qs, per_page=DEFAULT_PAGE_SIZE)
        context["reversals"] = page_obj.object_list
        context["page_obj"] = page_obj
        context["PaymentMode"] = ExpensePayment.Mode
    elif report == "reimbursement":
        context["reimbursement"] = reimbursement_report(
            request.user, filters=filters
        )
    elif report == "retrospective":
        context["retrospective"] = retrospective_report(
            request.user, filters=filters
        )
    elif report == "recurring":
        context["recurring"] = recurring_expense_report(request.user)

    # Distribution bars for overview (CSS, no external chart lib)
    if report == "overview":
        cat = category_obligation_report(request.user, filters=filters)
        total = sum((r["approved_amount"] for r in cat), start=0) or 1
        context["category_distribution"] = [
            {
                **r,
                "percent": float(r["approved_amount"] / total * 100) if total else 0,
                "url": f"{list_url}?status=APPROVED&category={r['category_id']}",
            }
            for r in cat[:8]
        ]

    return render(request, "finance/expense_reports.html", context)
