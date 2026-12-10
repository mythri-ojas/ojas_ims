"""Listing helpers for faculty compensation agreements (P019-B1)."""

from __future__ import annotations

from urllib.parse import urlencode

from django.db.models import Q

from apps.core.centre_memberships import get_authorized_centre_ids

from .faculty_compensation_agreements import get_scoped_agreements
from .forms_faculty_compensation import FacultyCompensationAgreementFilterForm
from .models import FacultyCompensationAgreement

DEFAULT_PAGE_SIZE = 20
PAGE_SIZE_CHOICES = (10, 20, 50)
SEARCH_MAX = 100


def parse_agreement_filters(request):
    form = FacultyCompensationAgreementFilterForm(request.GET or None, user=request.user)
    filters = {
        "q": "",
        "scheme": "",
        "status": "",
        "centre_id": None,
        "page_size": DEFAULT_PAGE_SIZE,
    }
    if form.is_valid():
        filters["q"] = (form.cleaned_data.get("q") or "").strip()[:SEARCH_MAX]
        filters["scheme"] = form.cleaned_data.get("scheme") or ""
        filters["status"] = form.cleaned_data.get("status") or ""
        centre = form.cleaned_data.get("centre")
        if centre is not None:
            authorized = get_authorized_centre_ids(request.user)
            if centre.pk in authorized:
                filters["centre_id"] = centre.pk
        raw_size = form.cleaned_data.get("page_size") or str(DEFAULT_PAGE_SIZE)
        try:
            size = int(raw_size)
        except (TypeError, ValueError):
            size = DEFAULT_PAGE_SIZE
        if size not in PAGE_SIZE_CHOICES:
            size = DEFAULT_PAGE_SIZE
        filters["page_size"] = size
    return form, filters


def filtered_agreements(user, filters: dict):
    qs = get_scoped_agreements(user)
    q = filters.get("q") or ""
    if q:
        qs = qs.filter(
            Q(agreement_number__icontains=q)
            | Q(faculty__name__icontains=q)
            | Q(faculty_name_snapshot__icontains=q)
            | Q(course__name__icontains=q)
            | Q(course_name_snapshot__icontains=q)
            | Q(centre__name__icontains=q)
            | Q(centre_name_snapshot__icontains=q)
        )
    scheme = filters.get("scheme") or ""
    if scheme in FacultyCompensationAgreement.Scheme.values:
        qs = qs.filter(scheme=scheme)
    status = filters.get("status") or ""
    if status in FacultyCompensationAgreement.Status.values:
        qs = qs.filter(status=status)
    centre_id = filters.get("centre_id")
    if centre_id:
        qs = qs.filter(centre_id=centre_id)
    return qs.distinct()


def filters_querystring(filters: dict) -> str:
    params = {}
    if filters.get("q"):
        params["q"] = filters["q"]
    if filters.get("scheme"):
        params["scheme"] = filters["scheme"]
    if filters.get("status"):
        params["status"] = filters["status"]
    if filters.get("centre_id"):
        params["centre"] = filters["centre_id"]
    if filters.get("page_size") and filters["page_size"] != DEFAULT_PAGE_SIZE:
        params["page_size"] = filters["page_size"]
    return urlencode(params)


def has_active_filters(filters: dict) -> bool:
    return bool(
        filters.get("q")
        or filters.get("scheme")
        or filters.get("status")
        or filters.get("centre_id")
    )
