"""Enquiry listing filters, sorting, summary counts, and queryset helpers.

Preferred timing and multi-course filters are intentionally omitted while B2
remains open. Summary cards use overall authorized counts; the table result
count reflects the active filtered queryset.
"""

from datetime import datetime, time
from urllib.parse import urlencode

from django import forms
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.courses.models import Course
from common.choices import EnquiryStatus

from .models import Enquiry

SORT_CHOICES = (
    ("latest", "Latest first"),
    ("oldest", "Oldest first"),
    ("name_asc", "Name A–Z"),
    ("name_desc", "Name Z–A"),
)
SORT_ORDERS = {
    "latest": ("-created_at", "-id"),
    "oldest": ("created_at", "id"),
    "name_asc": ("candidate_name", "id"),
    "name_desc": ("-candidate_name", "id"),
}
DEFAULT_SORT = "latest"

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20

STATUS_VALUES = {value for value, _label in EnquiryStatus.choices}


class EnquiryListFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=150)
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses")] + list(EnquiryStatus.choices),
    )
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    date_from = forms.DateField(required=False, input_formats=["%Y-%m-%d"])
    date_to = forms.DateField(required=False, input_formats=["%Y-%m-%d"])
    sort = forms.ChoiceField(required=False, choices=SORT_CHOICES)
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[(str(size), str(size)) for size in PAGE_SIZE_CHOICES],
        coerce=int,
        empty_value=DEFAULT_PAGE_SIZE,
    )

    def __init__(self, *args, **kwargs):
        # Avoid colliding with New Enquiry modal field ids (id_status, id_course, …).
        kwargs.setdefault("auto_id", "id_filter_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name")
        self.fields["course"].label_from_instance = self._course_label
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Name, mobile, or enquiry ID",
                "autocomplete": "off",
            }
        )
        for name in ("status", "course", "sort", "page_size"):
            self.fields[name].widget.attrs["class"] = "form-select"
        for name in ("date_from", "date_to"):
            self.fields[name].widget.attrs.update(
                {"class": "form-control", "type": "date"}
            )
        self.fields["sort"].initial = DEFAULT_SORT
        self.fields["page_size"].initial = DEFAULT_PAGE_SIZE

    @staticmethod
    def _course_label(course):
        if course.is_active:
            return course.name
        return f"{course.name} (inactive)"

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_sort(self):
        sort = self.cleaned_data.get("sort") or DEFAULT_SORT
        if sort not in SORT_ORDERS:
            return DEFAULT_SORT
        return sort

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or DEFAULT_PAGE_SIZE
        if page_size not in PAGE_SIZE_CHOICES:
            return DEFAULT_PAGE_SIZE
        return page_size

    def clean(self):
        cleaned = super().clean()
        date_from = cleaned.get("date_from")
        date_to = cleaned.get("date_to")
        if date_from and date_to and date_from > date_to:
            self.add_error(
                "date_to",
                "To date must be on or after the from date.",
            )
        return cleaned


def _normalize_raw_get(request):
    raw = {
        "q": request.GET.get("q", ""),
        "status": request.GET.get("status", ""),
        "course": request.GET.get("course", ""),
        "date_from": (request.GET.get("date_from") or "").strip(),
        "date_to": (request.GET.get("date_to") or "").strip(),
        "sort": request.GET.get("sort", DEFAULT_SORT) or DEFAULT_SORT,
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    if raw["status"] not in STATUS_VALUES:
        raw["status"] = ""
    if raw["sort"] not in SORT_ORDERS:
        raw["sort"] = DEFAULT_SORT
    try:
        page_size = int(raw["page_size"])
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE
    if page_size not in PAGE_SIZE_CHOICES:
        raw["page_size"] = str(DEFAULT_PAGE_SIZE)
    for key in ("date_from", "date_to"):
        if raw[key] and parse_date(raw[key]) is None:
            raw[key] = ""
    # Invalid course ids are cleared so ModelChoiceField does not fail the form.
    course_raw = (raw["course"] or "").strip()
    if course_raw and not course_raw.isdigit():
        raw["course"] = ""
    elif course_raw and not Course.objects.filter(pk=int(course_raw)).exists():
        raw["course"] = ""
    return raw


def parse_list_filters(request):
    """Validate GET filters and return (form, normalized filter dict)."""
    raw = _normalize_raw_get(request)
    form = EnquiryListFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}

    if is_valid:
        course = cleaned.get("course")
        filters = {
            "q": cleaned.get("q", ""),
            "status": cleaned.get("status", ""),
            "course": str(course.pk) if course else "",
            "date_from": (
                cleaned["date_from"].isoformat() if cleaned.get("date_from") else ""
            ),
            "date_to": cleaned["date_to"].isoformat() if cleaned.get("date_to") else "",
            "sort": cleaned.get("sort", DEFAULT_SORT),
            "page_size": cleaned.get("page_size", DEFAULT_PAGE_SIZE),
            "_apply_dates": True,
        }
    else:
        # Keep usable fields when only the date range is invalid.
        course = form.cleaned_data.get("course") if "course" in form.cleaned_data else None
        filters = {
            "q": form.cleaned_data.get("q", (raw["q"] or "").strip()),
            "status": form.cleaned_data.get("status", raw["status"]),
            "course": str(course.pk) if course else "",
            "date_from": raw["date_from"],
            "date_to": raw["date_to"],
            "sort": form.cleaned_data.get("sort", DEFAULT_SORT),
            "page_size": form.cleaned_data.get("page_size", DEFAULT_PAGE_SIZE),
            "_apply_dates": False,
        }
    return form, filters


def enquiry_summary_stats():
    """Overall enquiry counts for summary cards (not filter-scoped)."""
    return Enquiry.objects.aggregate(
        total=Count("id"),
        new_count=Count("id", filter=Q(status=EnquiryStatus.NEW)),
        interested_count=Count("id", filter=Q(status=EnquiryStatus.INTERESTED)),
        follow_up_count=Count("id", filter=Q(status=EnquiryStatus.FOLLOW_UP)),
    )


def base_enquiry_queryset():
    return Enquiry.objects.select_related(
        "course",
        "assigned_to",
        "created_by",
    )


def apply_enquiry_filters(queryset, filters):
    search = filters.get("q") or ""
    status = filters.get("status") or ""
    course_id = filters.get("course") or ""
    date_from = filters.get("date_from") or ""
    date_to = filters.get("date_to") or ""
    apply_dates = filters.get("_apply_dates", True)

    if search:
        queryset = queryset.filter(
            Q(candidate_name__icontains=search)
            | Q(mobile__icontains=search)
            | Q(enquiry_code__icontains=search)
        )
    if status in STATUS_VALUES:
        queryset = queryset.filter(status=status)
    if str(course_id).isdigit():
        queryset = queryset.filter(course_id=int(course_id))

    if apply_dates:
        tz = timezone.get_current_timezone()
        from_date = parse_date(date_from) if date_from else None
        to_date = parse_date(date_to) if date_to else None
        if from_date:
            start = timezone.make_aware(datetime.combine(from_date, time.min), tz)
            queryset = queryset.filter(created_at__gte=start)
        if to_date:
            end = timezone.make_aware(datetime.combine(to_date, time.max), tz)
            queryset = queryset.filter(created_at__lte=end)

    sort_key = filters.get("sort") or DEFAULT_SORT
    order = SORT_ORDERS.get(sort_key, SORT_ORDERS[DEFAULT_SORT])
    return queryset.order_by(*order)


def filters_querystring(filters, *, exclude=None):
    exclude = set(exclude or ())
    exclude.update({"_apply_dates"})
    items = []
    for key in ("q", "status", "course", "date_from", "date_to", "sort", "page_size"):
        if key in exclude:
            continue
        value = filters.get(key, "")
        if value in ("", None):
            continue
        if key == "page_size" and int(value) == DEFAULT_PAGE_SIZE:
            continue
        if key == "sort" and value == DEFAULT_SORT:
            continue
        items.append((key, value))
    return urlencode(items)


def has_active_filters(filters):
    return any(
        [
            filters.get("q"),
            filters.get("status"),
            filters.get("course"),
            filters.get("date_from"),
            filters.get("date_to"),
        ]
    )
