"""Faculty Master list filters, summary counts, and queryset helpers."""

from urllib.parse import urlencode

from django.db.models import Count, Q

from apps.courses.models import Course

from .forms import FacultyListFilterForm
from .models import Faculty

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20
STATUS_VALUES = {"", "active", "inactive"}


def faculty_summary_stats():
    return Faculty.objects.aggregate(
        total=Count("id"),
        active_count=Count("id", filter=Q(is_active=True)),
        inactive_count=Count("id", filter=Q(is_active=False)),
    )


def _normalize_raw_get(request):
    raw = {
        "q": request.GET.get("q", ""),
        "status": request.GET.get("status", ""),
        "course": request.GET.get("course", ""),
        "faculty_type": request.GET.get("faculty_type", ""),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    if raw["status"] not in STATUS_VALUES:
        raw["status"] = ""
    course_raw = (raw["course"] or "").strip()
    if course_raw and not course_raw.isdigit():
        raw["course"] = ""
    elif course_raw and not Course.objects.filter(pk=int(course_raw)).exists():
        raw["course"] = ""
    try:
        page_size = int(raw["page_size"])
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE
    if page_size not in PAGE_SIZE_CHOICES:
        raw["page_size"] = str(DEFAULT_PAGE_SIZE)
    return raw


def parse_faculty_filters(request):
    raw = _normalize_raw_get(request)
    form = FacultyListFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}

    def _pk(obj):
        return str(obj.pk) if obj else ""

    if is_valid:
        filters = {
            "q": cleaned.get("q", ""),
            "status": cleaned.get("status", ""),
            "course": _pk(cleaned.get("course")),
            "faculty_type": cleaned.get("faculty_type", ""),
            "page_size": cleaned.get("page_size", DEFAULT_PAGE_SIZE),
        }
    else:
        filters = {
            "q": (raw["q"] or "").strip(),
            "status": raw["status"],
            "course": raw["course"],
            "faculty_type": raw.get("faculty_type", ""),
            "page_size": DEFAULT_PAGE_SIZE,
        }
    if filters["status"] not in STATUS_VALUES:
        filters["status"] = ""
    return form, filters


def apply_faculty_filters(queryset, filters):
    search = filters.get("q") or ""
    status = filters.get("status") or ""
    course_id = filters.get("course") or ""
    faculty_type = filters.get("faculty_type") or ""

    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(mobile__icontains=search)
            | Q(email__icontains=search)
        )
    if status == "active":
        queryset = queryset.filter(is_active=True)
    elif status == "inactive":
        queryset = queryset.filter(is_active=False)
    if str(course_id).isdigit():
        queryset = queryset.filter(courses__pk=int(course_id))
    if faculty_type:
        queryset = queryset.filter(faculty_type=faculty_type)
    return queryset.order_by("name", "id").distinct()


def filters_querystring(filters):
    items = []
    for key in ("q", "status", "course", "faculty_type", "page_size"):
        value = filters.get(key, "")
        if value in ("", None):
            continue
        if key == "page_size" and int(value) == DEFAULT_PAGE_SIZE:
            continue
        items.append((key, value))
    return urlencode(items)


def has_active_filters(filters):
    return bool(
        filters.get("q")
        or filters.get("status")
        or filters.get("course")
        or filters.get("faculty_type")
    )
