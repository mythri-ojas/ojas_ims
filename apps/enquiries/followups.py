"""Enquiry follow-up workspace helpers.

Classification reuses the enquiry row's ``next_follow_up_at`` (one outstanding
schedule per enquiry). History rows in ``EnquiryFollowUp`` are completed
interactions and are not counted as outstanding.

``due`` matches the P007 dashboard KPI (datetime ``<= now``). ``today``,
``overdue``, and ``upcoming`` use inclusive local-date buckets so same-day
future times appear under Today while remaining outside ``due`` until that
time passes. Documented in ENQUIRY_MANAGEMENT_SPECIFICATION / C21.
"""

from datetime import datetime, time
from urllib.parse import urlencode

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.courses.models import Course
from common.choices import EnquiryStatus

from .models import TERMINAL_ENQUIRY_STATUSES, Enquiry, EnquiryFollowUp

User = get_user_model()

CATEGORY_CHOICES = (
    ("", "All scheduled"),
    ("due", "Due now (today or earlier)"),
    ("today", "Today"),
    ("overdue", "Overdue (before today)"),
    ("upcoming", "Upcoming"),
    ("unscheduled", "Unscheduled"),
)
CATEGORY_VALUES = {value for value, _label in CATEGORY_CHOICES}

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20

STATUS_VALUES = {value for value, _label in EnquiryStatus.choices}


def local_day_bounds(day=None):
    """Return timezone-aware [start, end] for a local calendar day."""
    day = day or timezone.localdate()
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(day, time.min), tz)
    end = timezone.make_aware(datetime.combine(day, time.max), tz)
    return start, end


def outstanding_scheduled_queryset():
    """Open enquiries with a next follow-up scheduled (one row per enquiry)."""
    return (
        Enquiry.objects.filter(next_follow_up_at__isnull=False)
        .exclude(status__in=TERMINAL_ENQUIRY_STATUSES)
        .select_related("course", "assigned_to", "created_by")
    )


def due_follow_up_queryset():
    """P007 / C18 definition: scheduled at or before now, non-terminal."""
    return Enquiry.objects.overdue_follow_ups()


def unscheduled_queryset():
    """Non-terminal enquiries without a next follow-up timestamp."""
    return (
        Enquiry.objects.filter(next_follow_up_at__isnull=True)
        .exclude(status__in=TERMINAL_ENQUIRY_STATUSES)
        .select_related("course", "assigned_to", "created_by")
    )


def follow_up_summary_stats():
    """Overall authorized counts for summary cards (not filter-scoped)."""
    start, end = local_day_bounds()
    base = outstanding_scheduled_queryset()
    return {
        "today_count": base.filter(
            next_follow_up_at__gte=start,
            next_follow_up_at__lte=end,
        ).count(),
        "overdue_count": base.filter(next_follow_up_at__lt=start).count(),
        "upcoming_count": base.filter(next_follow_up_at__gt=end).count(),
        "due_count": due_follow_up_queryset().count(),
    }


def queryset_for_category(category):
    start, end = local_day_bounds()
    if category == "due":
        return due_follow_up_queryset()
    if category == "today":
        return outstanding_scheduled_queryset().filter(
            next_follow_up_at__gte=start,
            next_follow_up_at__lte=end,
        ).order_by("next_follow_up_at", "id")
    if category == "overdue":
        return outstanding_scheduled_queryset().filter(
            next_follow_up_at__lt=start,
        ).order_by("next_follow_up_at", "id")
    if category == "upcoming":
        return outstanding_scheduled_queryset().filter(
            next_follow_up_at__gt=end,
        ).order_by("next_follow_up_at", "id")
    if category == "unscheduled":
        return unscheduled_queryset().order_by("-updated_at", "-id")
    return outstanding_scheduled_queryset().order_by("next_follow_up_at", "id")


class FollowUpListFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=150)
    category = forms.ChoiceField(
        required=False,
        choices=CATEGORY_CHOICES,
    )
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses")] + list(EnquiryStatus.choices),
    )
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    assigned_to = forms.ModelChoiceField(
        required=False,
        queryset=User.objects.none(),
        empty_label="All assignees",
    )
    date_from = forms.DateField(required=False, input_formats=["%Y-%m-%d"])
    date_to = forms.DateField(required=False, input_formats=["%Y-%m-%d"])
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[(str(size), str(size)) for size in PAGE_SIZE_CHOICES],
        coerce=int,
        empty_value=DEFAULT_PAGE_SIZE,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_fu_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name")
        self.fields["course"].label_from_instance = self._course_label
        self.fields["assigned_to"].queryset = (
            User.objects.filter(is_active=True)
            .order_by("first_name", "username")
        )
        self.fields["assigned_to"].label_from_instance = self._user_label
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Name, mobile, or enquiry ID",
                "autocomplete": "off",
            }
        )
        for name in ("category", "status", "course", "assigned_to", "page_size"):
            self.fields[name].widget.attrs["class"] = "form-select"
        for name in ("date_from", "date_to"):
            self.fields[name].widget.attrs.update(
                {"class": "form-control", "type": "date"}
            )
        self.fields["page_size"].initial = DEFAULT_PAGE_SIZE

    @staticmethod
    def _course_label(course):
        if course.is_active:
            return course.name
        return f"{course.name} (inactive)"

    @staticmethod
    def _user_label(user):
        name = (user.get_full_name() or "").strip()
        return name or user.username

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_category(self):
        category = self.cleaned_data.get("category") or ""
        if category not in CATEGORY_VALUES:
            return ""
        return category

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
        "category": request.GET.get("category", ""),
        "status": request.GET.get("status", ""),
        "course": request.GET.get("course", ""),
        "assigned_to": request.GET.get("assigned_to", ""),
        "date_from": (request.GET.get("date_from") or "").strip(),
        "date_to": (request.GET.get("date_to") or "").strip(),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    if raw["category"] not in CATEGORY_VALUES:
        raw["category"] = ""
    if raw["status"] not in STATUS_VALUES:
        raw["status"] = ""
    try:
        page_size = int(raw["page_size"])
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE
    if page_size not in PAGE_SIZE_CHOICES:
        raw["page_size"] = str(DEFAULT_PAGE_SIZE)
    for key in ("date_from", "date_to"):
        if raw[key] and parse_date(raw[key]) is None:
            raw[key] = ""
    for key in ("course", "assigned_to"):
        value = (raw[key] or "").strip()
        if value and not value.isdigit():
            raw[key] = ""
        elif value:
            model = Course if key == "course" else User
            if not model.objects.filter(pk=int(value)).exists():
                raw[key] = ""
            else:
                raw[key] = value
    return raw


def parse_followup_filters(request):
    raw = _normalize_raw_get(request)
    form = FollowUpListFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}

    def _pk(obj):
        return str(obj.pk) if obj else ""

    if is_valid:
        filters = {
            "q": cleaned.get("q", ""),
            "category": cleaned.get("category", ""),
            "status": cleaned.get("status", ""),
            "course": _pk(cleaned.get("course")),
            "assigned_to": _pk(cleaned.get("assigned_to")),
            "date_from": (
                cleaned["date_from"].isoformat() if cleaned.get("date_from") else ""
            ),
            "date_to": cleaned["date_to"].isoformat() if cleaned.get("date_to") else "",
            "page_size": cleaned.get("page_size", DEFAULT_PAGE_SIZE),
            "_apply_dates": True,
        }
    else:
        course = (
            form.cleaned_data.get("course") if "course" in form.cleaned_data else None
        )
        assigned = (
            form.cleaned_data.get("assigned_to")
            if "assigned_to" in form.cleaned_data
            else None
        )
        filters = {
            "q": form.cleaned_data.get("q", (raw["q"] or "").strip()),
            "category": form.cleaned_data.get("category", raw["category"]),
            "status": form.cleaned_data.get("status", raw["status"]),
            "course": _pk(course),
            "assigned_to": _pk(assigned),
            "date_from": raw["date_from"],
            "date_to": raw["date_to"],
            "page_size": form.cleaned_data.get("page_size", DEFAULT_PAGE_SIZE),
            "_apply_dates": False,
        }
    return form, filters


def apply_followup_filters(queryset, filters):
    search = filters.get("q") or ""
    status = filters.get("status") or ""
    course_id = filters.get("course") or ""
    assigned_id = filters.get("assigned_to") or ""
    date_from = filters.get("date_from") or ""
    date_to = filters.get("date_to") or ""
    apply_dates = filters.get("_apply_dates", True)
    category = filters.get("category") or ""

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
    if str(assigned_id).isdigit():
        queryset = queryset.filter(assigned_to_id=int(assigned_id))

    # Date range applies to next_follow_up_at for scheduled categories only.
    if apply_dates and category != "unscheduled":
        tz = timezone.get_current_timezone()
        from_date = parse_date(date_from) if date_from else None
        to_date = parse_date(date_to) if date_to else None
        if from_date:
            start = timezone.make_aware(datetime.combine(from_date, time.min), tz)
            queryset = queryset.filter(next_follow_up_at__gte=start)
        if to_date:
            end = timezone.make_aware(datetime.combine(to_date, time.max), tz)
            queryset = queryset.filter(next_follow_up_at__lte=end)

    return queryset


def filters_querystring(filters, *, exclude=None):
    exclude = set(exclude or ())
    exclude.update({"_apply_dates"})
    items = []
    for key in (
        "q",
        "category",
        "status",
        "course",
        "assigned_to",
        "date_from",
        "date_to",
        "page_size",
    ):
        if key in exclude:
            continue
        value = filters.get(key, "")
        if value in ("", None):
            continue
        if key == "page_size" and int(value) == DEFAULT_PAGE_SIZE:
            continue
        items.append((key, value))
    return urlencode(items)


def has_active_followup_filters(filters):
    return any(
        [
            filters.get("q"),
            filters.get("category"),
            filters.get("status"),
            filters.get("course"),
            filters.get("assigned_to"),
            filters.get("date_from"),
            filters.get("date_to"),
        ]
    )


def latest_remarks_map(enquiry_ids):
    """Map enquiry_id → latest follow-up remarks (one query, no N+1)."""
    if not enquiry_ids:
        return {}
    latest = {}
    for row in (
        EnquiryFollowUp.objects.filter(enquiry_id__in=enquiry_ids)
        .order_by("enquiry_id", "-created_at", "-id")
        .only("enquiry_id", "remarks", "created_at")
    ):
        if row.enquiry_id not in latest:
            latest[row.enquiry_id] = row.remarks
    return latest
