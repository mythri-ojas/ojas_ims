"""Unified Finance Reports workspace views (P020-B6). Read-only GET."""

from __future__ import annotations

from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from common.permissions import role_required

from .unified_financial_reports import (
    can_view_unified_finance_reports,
    build_unified_financial_report_context,
)


@role_required(can_view_unified_finance_reports)
@require_http_methods(["GET"])
def unified_finance_reports(request):
    context = build_unified_financial_report_context(
        request,
        user=request.user,
        report=request.GET.get("report"),
        period_preset=request.GET.get("period") or request.GET.get("uf_period"),
        custom_start=request.GET.get("uf_start") or request.GET.get("date_from"),
        custom_end=request.GET.get("uf_end") or request.GET.get("date_to"),
        centre_raw=request.GET.get("centre") or request.GET.get("uf_centre"),
        search=request.GET.get("q"),
        domain=request.GET.get("domain"),
    )
    context["nav_finance_reports"] = True
    return render(request, "finance/unified_finance_reports.html", context)
