"""Recurring expense register filters and pagination helpers (P018-B5)."""

from __future__ import annotations

from urllib.parse import urlencode

from django.db.models import Q

from apps.core.centre_memberships import get_authorized_centres
from apps.core.models import Centre

from .models import ExpenseCategory, RecurringExpense
from .recurring_expenses import (
    DueClassification,
    get_scoped_recurring_expenses,
    list_eligible_virtual_occurrences,
    template_due_classification,
)

DEFAULT_PAGE_SIZE = 20
PAGE_SIZE_CHOICES = (10, 20, 50)


def parse_recurring_filters(get_data, user) -> dict:
    q = (get_data.get("q") or "").strip()
    status = (get_data.get("status") or "").strip().upper()
    frequency = (get_data.get("frequency") or "").strip().upper()
    due = (get_data.get("due") or "").strip().upper()
    page_size_raw = get_data.get("page_size") or DEFAULT_PAGE_SIZE
    try:
        page_size = int(page_size_raw)
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE
    if page_size not in PAGE_SIZE_CHOICES:
        page_size = DEFAULT_PAGE_SIZE

    centre = None
    centre_id = (get_data.get("centre") or "").strip()
    if centre_id:
        try:
            centre = get_authorized_centres(user).get(pk=int(centre_id))
        except (Centre.DoesNotExist, TypeError, ValueError):
            raise ValueError("Unauthorized or invalid centre filter.")

    category = None
    category_id = (get_data.get("category") or "").strip()
    if category_id:
        try:
            category = ExpenseCategory.objects.get(pk=int(category_id))
        except (ExpenseCategory.DoesNotExist, TypeError, ValueError):
            raise ValueError("Invalid category filter.")

    if status and status not in RecurringExpense.Status.values:
        status = ""
    if frequency and frequency not in RecurringExpense.Frequency.values:
        frequency = ""
    if due and due not in {
        DueClassification.OVERDUE,
        DueClassification.DUE_TODAY,
        DueClassification.UPCOMING,
    }:
        due = ""

    return {
        "q": q,
        "status": status,
        "frequency": frequency,
        "due": due,
        "centre": centre,
        "category": category,
        "page_size": page_size,
    }


def apply_recurring_filters(qs, filters: dict):
    q = filters.get("q") or ""
    if q:
        qs = qs.filter(
            Q(recurring_number__icontains=q)
            | Q(title__icontains=q)
            | Q(vendor_name__icontains=q)
        )
    if filters.get("status"):
        qs = qs.filter(status=filters["status"])
    if filters.get("frequency"):
        qs = qs.filter(frequency=filters["frequency"])
    if filters.get("centre") is not None:
        qs = qs.filter(centre=filters["centre"])
    if filters.get("category") is not None:
        qs = qs.filter(category=filters["category"])
    return qs.order_by("next_due_date", "recurring_number", "id")


def filtered_recurring_expenses(user, filters: dict):
    return apply_recurring_filters(get_scoped_recurring_expenses(user), filters)


def filter_by_due_classification(user, qs, due: str):
    """Apply due classification by evaluating eligible occurrences (bounded)."""
    if not due:
        return list(qs)
    matched = []
    for recurring in qs.prefetch_related("occurrences", "change_history"):
        items = list_eligible_virtual_occurrences(recurring)
        if due == DueClassification.OVERDUE and any(
            i.due_classification == DueClassification.OVERDUE for i in items
        ):
            matched.append(recurring)
        elif due == DueClassification.DUE_TODAY and any(
            i.due_classification == DueClassification.DUE_TODAY for i in items
        ):
            matched.append(recurring)
        elif due == DueClassification.UPCOMING and any(
            i.due_classification == DueClassification.UPCOMING for i in items
        ):
            matched.append(recurring)
        elif not items and due == template_due_classification(recurring):
            matched.append(recurring)
    return matched


def filters_querystring(filters: dict, *, exclude: set[str] | None = None) -> str:
    exclude = exclude or set()
    params = []
    mapping = {
        "q": filters.get("q") or "",
        "status": filters.get("status") or "",
        "frequency": filters.get("frequency") or "",
        "due": filters.get("due") or "",
        "page_size": filters.get("page_size") or DEFAULT_PAGE_SIZE,
    }
    centre = filters.get("centre")
    category = filters.get("category")
    if centre is not None:
        mapping["centre"] = centre.pk
    if category is not None:
        mapping["category"] = category.pk
    for key, value in mapping.items():
        if key in exclude:
            continue
        if value in ("", None):
            continue
        params.append((key, value))
    return urlencode(params)


def has_active_filters(filters: dict) -> bool:
    return bool(
        filters.get("q")
        or filters.get("status")
        or filters.get("frequency")
        or filters.get("due")
        or filters.get("centre")
        or filters.get("category")
        or (filters.get("page_size") not in (None, DEFAULT_PAGE_SIZE))
    )
