"""Course Master list filters, summary counts, and queryset helpers.

Uses only existing Course fields (name, is_active). Fee, code, duration, and
category remain deferred under B3 until an approved schema change.
"""

from urllib.parse import urlencode

from django.db.models import Count, Q

from .forms import CourseListFilterForm
from .models import Course

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20
STATUS_VALUES = {"", "active", "inactive"}


def course_summary_stats():
    return Course.objects.aggregate(
        total=Count("id"),
        active_count=Count("id", filter=Q(is_active=True)),
        inactive_count=Count("id", filter=Q(is_active=False)),
    )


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


def parse_course_filters(request):
    raw = _normalize_raw_get(request)
    form = CourseListFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}
    filters = {
        "q": cleaned.get("q", (raw["q"] or "").strip()) if is_valid else (raw["q"] or "").strip(),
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


def apply_course_filters(queryset, filters):
    search = filters.get("q") or ""
    status = filters.get("status") or ""
    if search:
        queryset = queryset.filter(name__icontains=search)
    if status == "active":
        queryset = queryset.filter(is_active=True)
    elif status == "inactive":
        queryset = queryset.filter(is_active=False)
    return queryset.order_by("name", "id")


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
