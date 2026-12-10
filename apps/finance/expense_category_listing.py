"""Expense category list filters and query helpers (P018-B1)."""

from urllib.parse import urlencode

from django.db.models import Q
from django.db.models.functions import Lower

from .expense_categories import SEARCH_MAX_LENGTH, expense_category_queryset
from .forms_expense_categories import ExpenseCategoryListFilterForm

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20
STATUS_VALUES = {"", "active", "inactive"}


def _normalize_raw_get(request):
    raw = {
        "q": request.GET.get("q", ""),
        "status": request.GET.get("status", ""),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    if raw["status"] not in STATUS_VALUES:
        raw["status"] = ""
    try:
        page_size = int(raw["page_size"])
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE
    if page_size not in PAGE_SIZE_CHOICES:
        raw["page_size"] = str(DEFAULT_PAGE_SIZE)
    return raw


def parse_expense_category_filters(request):
    raw = _normalize_raw_get(request)
    form = ExpenseCategoryListFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}
    q = cleaned.get("q", (raw["q"] or "").strip()) if is_valid else (raw["q"] or "").strip()
    if len(q) > SEARCH_MAX_LENGTH:
        q = q[:SEARCH_MAX_LENGTH]
    filters = {
        "q": q,
        "status": cleaned.get("status", raw["status"]) if is_valid else raw["status"],
        "page_size": (
            cleaned.get("page_size", DEFAULT_PAGE_SIZE)
            if is_valid
            else DEFAULT_PAGE_SIZE
        ),
    }
    if filters["status"] not in STATUS_VALUES:
        filters["status"] = ""
    return form, filters


def apply_expense_category_filters(queryset, filters):
    search = (filters.get("q") or "").strip()
    status = filters.get("status") or ""
    if search:
        queryset = queryset.filter(
            Q(name__icontains=search) | Q(code__icontains=search)
        )
    if status == "active":
        queryset = queryset.filter(is_active=True)
    elif status == "inactive":
        queryset = queryset.filter(is_active=False)
    return queryset.order_by(Lower("name"), "id")


def filters_querystring(filters):
    items = []
    for key in ("q", "status", "page_size"):
        value = filters.get(key, "")
        if value in ("", None):
            continue
        if key == "page_size" and int(value) == DEFAULT_PAGE_SIZE:
            continue
        items.append((key, value))
    return urlencode(items)


def has_active_filters(filters):
    return bool(filters.get("q") or filters.get("status"))


def filtered_expense_categories(filters):
    return apply_expense_category_filters(expense_category_queryset(), filters)
