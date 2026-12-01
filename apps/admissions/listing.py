"""Admission list filters, summary counts, and queryset helpers."""

from urllib.parse import urlencode

from django.db.models import Count, Q
from django.utils import timezone

from apps.batches.models import Batch
from apps.courses.models import Course
from common.choices import AdmissionStatus

from .forms import AdmissionListFilterForm
from .models import Admission

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20


def admission_summary_stats():
    today = timezone.localdate()
    return Admission.objects.aggregate(
        total=Count("id"),
        active_count=Count("id", filter=Q(status=AdmissionStatus.ACTIVE)),
        cancelled_count=Count("id", filter=Q(status=AdmissionStatus.CANCELLED)),
        today_count=Count(
            "id",
            filter=Q(admission_date=today, status=AdmissionStatus.ACTIVE),
        ),
    )


def _normalize_raw_get(request):
    raw = {
        "q": request.GET.get("q", ""),
        "status": request.GET.get("status", ""),
        "course": request.GET.get("course", ""),
        "batch": request.GET.get("batch", ""),
        "date_from": request.GET.get("date_from", ""),
        "date_to": request.GET.get("date_to", ""),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    status = (raw["status"] or "").upper()
    aliases = {
        "active": AdmissionStatus.ACTIVE,
        "cancelled": AdmissionStatus.CANCELLED,
    }
    if status in aliases:
        raw["status"] = aliases[status]
    elif raw["status"] and raw["status"] not in dict(AdmissionStatus.choices):
        raw["status"] = ""

    for key, model in (("course", Course), ("batch", Batch)):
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


def parse_admission_filters(request):
    raw = _normalize_raw_get(request)
    form = AdmissionListFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}

    def _pk(obj):
        return str(obj.pk) if obj else ""

    if is_valid:
        filters = {
            "q": cleaned.get("q", ""),
            "status": cleaned.get("status", ""),
            "course": _pk(cleaned.get("course")),
            "batch": _pk(cleaned.get("batch")),
            "date_from": cleaned.get("date_from"),
            "date_to": cleaned.get("date_to"),
            "page_size": cleaned.get("page_size") or DEFAULT_PAGE_SIZE,
        }
    else:
        filters = {
            "q": "",
            "status": "",
            "course": "",
            "batch": "",
            "date_from": None,
            "date_to": None,
            "page_size": DEFAULT_PAGE_SIZE,
        }
    return form, filters


def apply_admission_filters(queryset, filters):
    search = filters.get("q") or ""
    if search:
        queryset = queryset.filter(
            Q(admission_number__icontains=search)
            | Q(student_name__icontains=search)
            | Q(mobile__icontains=search)
        )
    status = filters.get("status") or ""
    if status:
        queryset = queryset.filter(status=status)
    course = filters.get("course") or ""
    if course:
        queryset = queryset.filter(course_id=int(course))
    batch = filters.get("batch") or ""
    if batch:
        queryset = queryset.filter(batch_id=int(batch))
    date_from = filters.get("date_from")
    if date_from:
        queryset = queryset.filter(admission_date__gte=date_from)
    date_to = filters.get("date_to")
    if date_to:
        queryset = queryset.filter(admission_date__lte=date_to)
    return queryset


def filters_querystring(filters):
    params = {}
    if filters.get("q"):
        params["q"] = filters["q"]
    if filters.get("status"):
        params["status"] = filters["status"]
    if filters.get("course"):
        params["course"] = filters["course"]
    if filters.get("batch"):
        params["batch"] = filters["batch"]
    if filters.get("date_from"):
        params["date_from"] = filters["date_from"].isoformat()
    if filters.get("date_to"):
        params["date_to"] = filters["date_to"].isoformat()
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    if page_size != DEFAULT_PAGE_SIZE:
        params["page_size"] = str(page_size)
    return urlencode(params)


def has_active_filters(filters):
    return bool(
        filters.get("q")
        or filters.get("status")
        or filters.get("course")
        or filters.get("batch")
        or filters.get("date_from")
        or filters.get("date_to")
        or (filters.get("page_size") and filters["page_size"] != DEFAULT_PAGE_SIZE)
    )
