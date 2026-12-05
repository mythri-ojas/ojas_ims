"""Expense list filters and query helpers (P018-B2)."""

from urllib.parse import urlencode

from django.db.models import Q

from .expense_categories import SEARCH_MAX_LENGTH
from .expenses import get_scoped_expenses
from .forms_expenses import ExpenseListFilterForm

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20


def _normalize_raw_get(request):
    raw = {
        "q": request.GET.get("q", ""),
        "status": request.GET.get("status", ""),
        "centre": request.GET.get("centre", ""),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    try:
        page_size = int(raw["page_size"])
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE
    if page_size not in PAGE_SIZE_CHOICES:
        raw["page_size"] = str(DEFAULT_PAGE_SIZE)
    return raw


def parse_expense_filters(request):
    raw = _normalize_raw_get(request)
    form = ExpenseListFilterForm(data=raw, user=request.user)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}
    q = cleaned.get("q", (raw["q"] or "").strip()) if is_valid else (raw["q"] or "").strip()
    if len(q) > SEARCH_MAX_LENGTH:
        q = q[:SEARCH_MAX_LENGTH]
    centre = cleaned.get("centre") if is_valid else None
    if not is_valid and raw.get("centre"):
        try:
            centre_id = int(raw["centre"])
            from apps.core.centre_memberships import get_authorized_centre_ids

            if centre_id in get_authorized_centre_ids(request.user):
                from apps.core.models import Centre

                centre = Centre.objects.filter(pk=centre_id).first()
        except (TypeError, ValueError):
            centre = None
    filters = {
        "q": q,
        "status": cleaned.get("status", raw["status"]) if is_valid else raw["status"],
        "centre": centre,
        "page_size": (
            cleaned.get("page_size", DEFAULT_PAGE_SIZE)
            if is_valid
            else DEFAULT_PAGE_SIZE
        ),
    }
    if isinstance(filters["page_size"], str):
        try:
            filters["page_size"] = int(filters["page_size"])
        except ValueError:
            filters["page_size"] = DEFAULT_PAGE_SIZE
    return form, filters


def apply_expense_filters(queryset, filters):
    search = (filters.get("q") or "").strip()
    status = filters.get("status") or ""
    centre = filters.get("centre")
    if search:
        queryset = queryset.filter(
            Q(title__icontains=search)
            | Q(vendor_name__icontains=search)
            | Q(expense_number__icontains=search)
        )
    if status:
        queryset = queryset.filter(approval_status=status)
    if centre:
        queryset = queryset.filter(centre_id=centre.pk)
    return queryset.order_by("-expense_date", "-id")


def filters_querystring(filters):
    items = []
    for key in ("q", "status", "page_size"):
        value = filters.get(key, "")
        if value in ("", None):
            continue
        if key == "page_size" and int(value) == DEFAULT_PAGE_SIZE:
            continue
        items.append((key, value))
    centre = filters.get("centre")
    if centre:
        items.append(("centre", str(centre.pk)))
    return urlencode(items)


def has_active_filters(filters):
    return bool(filters.get("q") or filters.get("status") or filters.get("centre"))


def filtered_expenses(user, filters):
    return apply_expense_filters(get_scoped_expenses(user), filters)