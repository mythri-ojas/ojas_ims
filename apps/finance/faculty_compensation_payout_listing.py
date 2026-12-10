"""Listing helpers for faculty compensation payouts (P019-B4)."""

from __future__ import annotations

from urllib.parse import urlencode

from django.db.models import Q

from .faculty_compensation_payouts import get_scoped_payouts
from .forms_faculty_compensation_payouts import FacultyCompensationPayoutFilterForm
from .models import FacultyCompensationPayout

DEFAULT_PAGE_SIZE = 20
PAGE_SIZE_CHOICES = (10, 20, 50)
SEARCH_MAX = 100


def parse_payout_filters(request):
    form = FacultyCompensationPayoutFilterForm(request.GET or None)
    filters = {
        "q": "",
        "status": "",
        "mode": "",
        "page_size": DEFAULT_PAGE_SIZE,
    }
    if form.is_valid():
        filters["q"] = (form.cleaned_data.get("q") or "").strip()[:SEARCH_MAX]
        filters["status"] = form.cleaned_data.get("status") or ""
        filters["mode"] = form.cleaned_data.get("mode") or ""
        raw_size = form.cleaned_data.get("page_size") or str(DEFAULT_PAGE_SIZE)
        try:
            size = int(raw_size)
        except (TypeError, ValueError):
            size = DEFAULT_PAGE_SIZE
        if size not in PAGE_SIZE_CHOICES:
            size = DEFAULT_PAGE_SIZE
        filters["page_size"] = size
    return form, filters


def filtered_payouts(user, filters: dict):
    qs = get_scoped_payouts(user)
    q = filters.get("q") or ""
    if q:
        qs = qs.filter(
            Q(payout_number__icontains=q)
            | Q(faculty_name_snapshot__icontains=q)
            | Q(entitlement_number_snapshot__icontains=q)
            | Q(course_name_snapshot__icontains=q)
            | Q(centre_name_snapshot__icontains=q)
        )
    status = filters.get("status") or ""
    if status in FacultyCompensationPayout.Status.values:
        qs = qs.filter(status=status)
    mode = filters.get("mode") or ""
    if mode in FacultyCompensationPayout.Mode.values:
        qs = qs.filter(mode=mode)
    return qs.distinct()


def filters_querystring(filters: dict) -> str:
    params = {}
    if filters.get("q"):
        params["q"] = filters["q"]
    if filters.get("status"):
        params["status"] = filters["status"]
    if filters.get("mode"):
        params["mode"] = filters["mode"]
    if filters.get("page_size") and filters["page_size"] != DEFAULT_PAGE_SIZE:
        params["page_size"] = filters["page_size"]
    return urlencode(params)


def has_active_filters(filters: dict) -> bool:
    return bool(filters.get("q") or filters.get("status") or filters.get("mode"))
