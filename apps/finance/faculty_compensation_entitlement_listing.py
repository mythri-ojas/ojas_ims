"""Listing helpers for faculty compensation entitlements (P019-B2 / B5)."""

from __future__ import annotations

from urllib.parse import urlencode

from django.db.models import F, Q

from .faculty_compensation_entitlements import get_scoped_entitlements
from .faculty_compensation_reports import annotate_entitlement_money
from .forms_faculty_compensation_entitlements import FacultyCompensationEntitlementFilterForm
from .models import FacultyCompensationEntitlement

DEFAULT_PAGE_SIZE = 20
PAGE_SIZE_CHOICES = (10, 20, 50)
SEARCH_MAX = 100


def parse_entitlement_filters(request):
    form = FacultyCompensationEntitlementFilterForm(request.GET or None)
    filters = {
        "q": "",
        "status": "",
        "scheme": "",
        "settlement_status": "",
        "outstanding_only": False,
        "page_size": DEFAULT_PAGE_SIZE,
    }
    if form.is_valid():
        filters["q"] = (form.cleaned_data.get("q") or "").strip()[:SEARCH_MAX]
        filters["status"] = form.cleaned_data.get("status") or ""
        filters["scheme"] = form.cleaned_data.get("scheme") or ""
        filters["settlement_status"] = form.cleaned_data.get("settlement_status") or ""
        filters["outstanding_only"] = bool(form.cleaned_data.get("outstanding_only"))
        raw_size = form.cleaned_data.get("page_size") or str(DEFAULT_PAGE_SIZE)
        try:
            size = int(raw_size)
        except (TypeError, ValueError):
            size = DEFAULT_PAGE_SIZE
        if size not in PAGE_SIZE_CHOICES:
            size = DEFAULT_PAGE_SIZE
        filters["page_size"] = size
    return form, filters


def filtered_entitlements(user, filters: dict):
    qs = get_scoped_entitlements(user)
    q = filters.get("q") or ""
    if q:
        qs = qs.filter(
            Q(entitlement_number__icontains=q)
            | Q(faculty_name_snapshot__icontains=q)
            | Q(course_name_snapshot__icontains=q)
            | Q(centre_name_snapshot__icontains=q)
            | Q(agreement_number_snapshot__icontains=q)
            | Q(batch_number_snapshot__icontains=q)
        )
    status = filters.get("status") or ""
    if status in FacultyCompensationEntitlement.ApprovalStatus.values:
        qs = qs.filter(approval_status=status)
    scheme = filters.get("scheme") or ""
    if scheme:
        qs = qs.filter(scheme_snapshot=scheme)

    # Always annotate for register columns (B5).
    qs = annotate_entitlement_money(qs)

    settlement = filters.get("settlement_status") or ""
    if settlement == "UNPAID":
        qs = qs.filter(
            approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED,
            valid_paid_amount=0,
            calculated_amount__gt=0,
        )
    elif settlement == "PARTIALLY_PAID":
        qs = qs.filter(
            approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED,
            valid_paid_amount__gt=0,
            valid_paid_amount__lt=F("calculated_amount"),
        )
    elif settlement == "FULLY_PAID":
        qs = qs.filter(
            approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED,
            valid_paid_amount=F("calculated_amount"),
        )
    if filters.get("outstanding_only"):
        qs = qs.filter(
            approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED,
            outstanding_amount__gt=0,
        )
    return qs.distinct()


def filters_querystring(filters: dict) -> str:
    params = {}
    if filters.get("q"):
        params["q"] = filters["q"]
    if filters.get("status"):
        params["status"] = filters["status"]
    if filters.get("scheme"):
        params["scheme"] = filters["scheme"]
    if filters.get("settlement_status"):
        params["settlement_status"] = filters["settlement_status"]
    if filters.get("outstanding_only"):
        params["outstanding_only"] = "1"
    if filters.get("page_size") and filters["page_size"] != DEFAULT_PAGE_SIZE:
        params["page_size"] = filters["page_size"]
    return urlencode(params)


def has_active_filters(filters: dict) -> bool:
    return bool(
        filters.get("q")
        or filters.get("status")
        or filters.get("scheme")
        or filters.get("settlement_status")
        or filters.get("outstanding_only")
    )
