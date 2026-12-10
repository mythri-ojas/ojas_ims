"""Faculty compensation reports and outstanding register (P019-B5). Read-only GET."""

from __future__ import annotations

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.pagination import paginate_queryset
from common.permissions import (
    can_view_faculty_compensation_reports,
    faculty_compensation_report_permission_flags,
    role_required,
)

from .expense_report_periods import PERIOD_CUSTOM, resolve_report_period
from .faculty_compensation_entitlement_listing import DEFAULT_PAGE_SIZE
from .faculty_compensation_reports import (
    HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED,
    batch_contribution_report,
    batch_wise_report,
    centre_wise_report,
    course_wise_report,
    faculty_wise_report,
    financial_overview,
    monthly_analysis,
    outstanding_payables_queryset,
    payment_mode_report,
    reversal_register_qs,
    scheme_report,
    settlement_status_from_annotated,
)
from .forms_faculty_compensation_reports import FacultyCompensationReportFilterForm


def _parse_report_request(request):
    data = request.GET.copy() if request.GET else {}
    if not data.get("period"):
        data["period"] = "THIS_MONTH"
    if not data.get("report"):
        data["report"] = "overview"
    form = FacultyCompensationReportFilterForm(data=data, user=request.user)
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
        "scheme": cleaned.get("scheme") or "",
        "mode": cleaned.get("mode") or "",
        "period": period,
    }
    report = (cleaned.get("report") or "overview").strip() or "overview"
    batch_id = cleaned.get("batch_id")
    return form, period, filters, report, cleaned, batch_id


@role_required(can_view_faculty_compensation_reports)
@require_http_methods(["GET"])
def faculty_compensation_reports(request):
    try:
        form, period, filters, report, cleaned, batch_id = _parse_report_request(request)
    except ValidationError:
        messages.error(request, "Invalid report filters.")
        return redirect("faculty_compensation_reports")

    overview = financial_overview(request.user, period, filters=filters)
    list_url = reverse("faculty_compensation_entitlement_list")
    outstanding_url = reverse("faculty_compensation_outstanding_list")
    reports_url = reverse("faculty_compensation_reports")
    context = {
        **faculty_compensation_report_permission_flags(request.user),
        "filter_form": form,
        "period": period,
        "report": report,
        "overview": overview,
        "page_title": "Faculty compensation reports",
        "historical_as_of_supported": HISTORICAL_AS_OF_OUTSTANDING_SUPPORTED,
        "PERIOD_CUSTOM": PERIOD_CUSTOM,
        "drilldowns": {
            "approved": f"{list_url}?status=APPROVED",
            "pending": f"{list_url}?status=PENDING_APPROVAL",
            "unpaid": f"{list_url}?status=APPROVED&settlement_status=UNPAID",
            "partial": f"{list_url}?status=APPROVED&settlement_status=PARTIALLY_PAID",
            "outstanding": outstanding_url,
            "reversals": f"{reports_url}?report=reversals&period={period.preset}",
        },
    }

    if report == "faculty":
        context["faculty_rows"] = faculty_wise_report(request.user, filters=filters)
    elif report == "batch":
        context["batch_rows"] = batch_wise_report(request.user, filters=filters)
    elif report == "course":
        context["course_rows"] = course_wise_report(request.user, filters=filters)
    elif report == "centre":
        context["centre_rows"] = centre_wise_report(
            request.user, period, filters=filters
        )
    elif report == "monthly":
        context["monthly_rows"] = monthly_analysis(
            request.user, period, filters=filters
        )
    elif report == "scheme":
        context["scheme_rows"] = scheme_report(request.user, filters=filters)
    elif report == "payment_mode":
        context["mode_report"] = payment_mode_report(
            request.user, period, filters=filters
        )
    elif report == "reversals":
        qs = reversal_register_qs(request.user, period, filters=filters)
        page_obj = paginate_queryset(request, qs, per_page=DEFAULT_PAGE_SIZE)
        context["reversals"] = page_obj.object_list
        context["page_obj"] = page_obj
    elif report == "contribution":
        context["contribution"] = batch_contribution_report(
            request.user, batch_id=batch_id, period=period, filters=filters
        )

    if report == "overview":
        scheme_rows = scheme_report(request.user, filters=filters)
        total = sum((r["approved_amount"] for r in scheme_rows), start=0) or 1
        context["scheme_distribution"] = [
            {
                **r,
                "percent": float(r["approved_amount"] / total * 100) if total else 0,
                "url": f"{list_url}?status=APPROVED&scheme={r['scheme']}",
            }
            for r in scheme_rows
        ]

    return render(request, "finance/faculty_compensation_reports.html", context)


@role_required(can_view_faculty_compensation_reports)
@require_http_methods(["GET"])
def faculty_compensation_outstanding_list(request):
    data = request.GET.copy() if request.GET else {}
    form = FacultyCompensationReportFilterForm(data=data, user=request.user)
    filters = {"centre": None, "scheme": ""}
    if form.is_valid():
        filters["centre"] = form.cleaned_data.get("centre")
        filters["scheme"] = form.cleaned_data.get("scheme") or ""
    qs = outstanding_payables_queryset(request.user, filters=filters)
    page_obj = paginate_queryset(request, qs, per_page=DEFAULT_PAGE_SIZE)
    rows = list(page_obj.object_list)
    for row in rows:
        row.settlement_label = settlement_status_from_annotated(row)
    from .faculty_compensation_reports import current_approved_obligations

    snap = current_approved_obligations(request.user, filters=filters)
    context = {
        **faculty_compensation_report_permission_flags(request.user),
        "page_title": "Faculty outstanding payables",
        "filter_form": form,
        "entitlements": rows,
        "page_obj": page_obj,
        "snapshot": snap,
        "as_of": snap.as_of,
    }
    return render(
        request, "finance/faculty_compensation_outstanding_list.html", context
    )
