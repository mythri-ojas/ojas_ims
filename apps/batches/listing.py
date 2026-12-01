"""Batch list filters, summary counts, and queryset helpers."""

from urllib.parse import urlencode

from django.db.models import Count, Q

from apps.courses.models import Course
from apps.faculty.models import Faculty
from common.choices import BatchStatus

from .forms import BatchListFilterForm
from .models import Batch

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20


def batch_summary_stats():
    return Batch.objects.aggregate(
        total=Count("id"),
        scheduled_count=Count("id", filter=Q(status=BatchStatus.SCHEDULED)),
        ongoing_count=Count("id", filter=Q(status=BatchStatus.ONGOING)),
        completed_count=Count("id", filter=Q(status=BatchStatus.COMPLETED)),
    )


def _normalize_raw_get(request):
    raw = {
        "q": request.GET.get("q", ""),
        "status": request.GET.get("status", ""),
        "course": request.GET.get("course", ""),
        "faculty": request.GET.get("faculty", ""),
        "start_from": request.GET.get("start_from", ""),
        "start_to": request.GET.get("start_to", ""),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    status = (raw["status"] or "").upper()
    # Accept lower-case filter aliases from dashboard links.
    aliases = {
        "scheduled": BatchStatus.SCHEDULED,
        "ongoing": BatchStatus.ONGOING,
        "completed": BatchStatus.COMPLETED,
        "cancelled": BatchStatus.CANCELLED,
    }
    if status in aliases:
        raw["status"] = aliases[status]
    elif raw["status"] and raw["status"] not in dict(BatchStatus.choices):
        raw["status"] = ""

    for key, model in (("course", Course), ("faculty", Faculty)):
        value = (raw[key] or "").strip()
        if value and not value.isdigit():
            raw[key] = ""
        elif value and not model.objects.filter(pk=int(value)).exists():
            raw[key] = ""

    try:
        page_size = int(raw["page_size"])
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE
    if page_size not in PAGE_SIZE_CHOICES:
        raw["page_size"] = str(DEFAULT_PAGE_SIZE)
    return raw


def parse_batch_filters(request):
    raw = _normalize_raw_get(request)
    form = BatchListFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}

    def _pk(obj):
        return str(obj.pk) if obj else ""

    if is_valid:
        filters = {
            "q": cleaned.get("q", ""),
            "status": cleaned.get("status", ""),
            "course": _pk(cleaned.get("course")),
            "faculty": _pk(cleaned.get("faculty")),
            "start_from": cleaned.get("start_from") or "",
            "start_to": cleaned.get("start_to") or "",
            "page_size": cleaned.get("page_size", DEFAULT_PAGE_SIZE),
        }
        if filters["start_from"]:
            filters["start_from"] = filters["start_from"].isoformat()
        if filters["start_to"]:
            filters["start_to"] = filters["start_to"].isoformat()
    else:
        filters = {
            "q": (raw["q"] or "").strip(),
            "status": raw["status"],
            "course": raw["course"],
            "faculty": raw["faculty"],
            "start_from": raw["start_from"],
            "start_to": raw["start_to"],
            "page_size": DEFAULT_PAGE_SIZE,
        }
    return form, filters


def apply_batch_filters(queryset, filters):
    search = filters.get("q") or ""
    status = filters.get("status") or ""
    course_id = filters.get("course") or ""
    faculty_id = filters.get("faculty") or ""
    start_from = filters.get("start_from") or ""
    start_to = filters.get("start_to") or ""

    if search:
        queryset = queryset.filter(
            Q(batch_number__icontains=search)
            | Q(course__name__icontains=search)
            | Q(faculty__name__icontains=search)
        )
    if status:
        queryset = queryset.filter(status=status)
    if str(course_id).isdigit():
        queryset = queryset.filter(course_id=int(course_id))
    if str(faculty_id).isdigit():
        queryset = queryset.filter(faculty_id=int(faculty_id))
    if start_from:
        queryset = queryset.filter(start_date__gte=start_from)
    if start_to:
        queryset = queryset.filter(start_date__lte=start_to)
    return queryset.order_by("-start_date", "-id").distinct()


def filters_querystring(filters):
    items = []
    for key in ("q", "status", "course", "faculty", "start_from", "start_to", "page_size"):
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
        or filters.get("faculty")
        or filters.get("start_from")
        or filters.get("start_to")
    )
