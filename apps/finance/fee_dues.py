"""Fee Dues outstanding listing helpers (P017-B1 / B2.5).

Uses existing annotate_financials / payment_status_for definitions.
Due-date / overdue classification lives in fee_installments.py.
"""

from __future__ import annotations

from decimal import Decimal
from urllib.parse import urlencode

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce

from apps.admissions.models import Admission
from apps.batches.models import Batch
from apps.courses.models import Course
from common.choices import AdmissionPaymentStatus, AdmissionStatus

from .forms import FeeDuesFilterForm
from .fee_installments import (
    DUE_CATEGORY_ALL,
    DUE_CATEGORY_CHOICES,
    DUE_CATEGORY_DUE_TODAY,
    DUE_CATEGORY_OVERDUE,
    DUE_CATEGORY_REVIEW,
    DUE_CATEGORY_UNSCHEDULED,
    DUE_CATEGORY_UPCOMING,
)
from .services import ZERO, annotate_financials, quantize_money

DUE_CATEGORY_VALUES = {value for value, _label in DUE_CATEGORY_CHOICES}

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20

SORT_OUTSTANDING_DESC = "outstanding_desc"
SORT_OUTSTANDING_ASC = "outstanding_asc"
SORT_STUDENT = "student"
SORT_ADMISSION_LATEST = "admission_latest"
SORT_ADMISSION_OLDEST = "admission_oldest"
SORT_OVERDUE_OLDEST = "overdue_oldest"

SORT_CHOICES = (
    (SORT_OUTSTANDING_DESC, "Outstanding (high to low)"),
    (SORT_OUTSTANDING_ASC, "Outstanding (low to high)"),
    (SORT_STUDENT, "Student name"),
    (SORT_ADMISSION_LATEST, "Latest admission"),
    (SORT_ADMISSION_OLDEST, "Oldest admission"),
    (SORT_OVERDUE_OLDEST, "Oldest overdue due date"),
)

DEFAULT_SORT = SORT_OUTSTANDING_DESC

PAYMENT_STATUS_FILTER_CHOICES = (
    ("", "All payment statuses"),
    (AdmissionPaymentStatus.UNPAID, "Unpaid"),
    (AdmissionPaymentStatus.PARTIALLY_PAID, "Partially Paid"),
)

SORT_ORDER_MAP = {
    SORT_OUTSTANDING_DESC: ("-annotated_outstanding", "-id"),
    SORT_OUTSTANDING_ASC: ("annotated_outstanding", "id"),
    SORT_STUDENT: ("student_name", "id"),
    SORT_ADMISSION_LATEST: ("-admission_date", "-id"),
    SORT_ADMISSION_OLDEST: ("admission_date", "id"),
    # overdue_oldest is applied in Python after due breakdowns are attached.
    SORT_OVERDUE_OLDEST: ("-annotated_outstanding", "id"),
}


def pending_fee_base_queryset():
    """ACTIVE admissions with positive outstanding (agreed_fee > valid paid)."""
    return annotate_financials(
        Admission.objects.filter(status=AdmissionStatus.ACTIVE).select_related(
            "course", "batch", "batch__course"
        )
    ).annotate(
        annotated_outstanding=F("agreed_fee") - F("annotated_total_paid"),
    ).filter(
        annotated_outstanding__gt=ZERO,
    )


def review_required_schedule_queryset():
    """Admissions whose current ACTIVE schedule requires financial review.

    Includes zero-outstanding Fully Paid admissions (RC13 / BD-Z1 visibility).
    Distinct from pending-fee KPI population.
    """
    from common.choices import FeeScheduleStatus

    from .models import FeeSchedule

    admission_ids = (
        FeeSchedule.objects.filter(
            status=FeeScheduleStatus.ACTIVE,
            review_required=True,
        )
        .values_list("admission_id", flat=True)
        .distinct()
    )
    return annotate_financials(
        Admission.objects.filter(pk__in=admission_ids).select_related(
            "course", "batch", "batch__course"
        )
    ).annotate(
        annotated_outstanding=F("agreed_fee") - F("annotated_total_paid"),
    )


def integrity_exception_queryset():
    """ACTIVE admissions where valid paid exceeds agreed fee (do not clamp)."""
    return annotate_financials(
        Admission.objects.filter(status=AdmissionStatus.ACTIVE)
    ).annotate(
        annotated_outstanding=F("agreed_fee") - F("annotated_total_paid"),
    ).filter(
        annotated_outstanding__lt=ZERO,
    )


def cancelled_with_outstanding_queryset():
    """Cancelled admissions with unexpected positive outstanding (diagnostic)."""
    return annotate_financials(
        Admission.objects.filter(status=AdmissionStatus.CANCELLED)
    ).annotate(
        annotated_outstanding=F("agreed_fee") - F("annotated_total_paid"),
    ).filter(
        annotated_outstanding__gt=ZERO,
    )


def aggregate_pending_summary(queryset):
    """Sum agreed / paid / outstanding and count for a pending-fee queryset."""
    stats = queryset.aggregate(
        pending_count=Count("id"),
        total_agreed=Coalesce(Sum("agreed_fee"), ZERO),
        total_paid=Coalesce(Sum("annotated_total_paid"), ZERO),
    )
    total_agreed = quantize_money(stats["total_agreed"] or ZERO)
    total_paid = quantize_money(stats["total_paid"] or ZERO)
    return {
        "pending_count": stats["pending_count"] or 0,
        "total_agreed": total_agreed,
        "total_paid": total_paid,
        "total_outstanding": quantize_money(total_agreed - total_paid),
    }


def _normalize_raw_get(request):
    raw = {
        "q": request.GET.get("q", ""),
        "course": request.GET.get("course", ""),
        "batch": request.GET.get("batch", ""),
        "payment_status": request.GET.get("payment_status", ""),
        "due_category": (request.GET.get("due_category", "") or "").strip().lower(),
        "date_from": request.GET.get("date_from", ""),
        "date_to": request.GET.get("date_to", ""),
        "sort": request.GET.get("sort", DEFAULT_SORT),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    if raw["due_category"] not in DUE_CATEGORY_VALUES:
        raw["due_category"] = DUE_CATEGORY_ALL

    payment_status = (raw["payment_status"] or "").upper()
    aliases = {
        "unpaid": AdmissionPaymentStatus.UNPAID,
        "partially_paid": AdmissionPaymentStatus.PARTIALLY_PAID,
        "partial": AdmissionPaymentStatus.PARTIALLY_PAID,
    }
    if payment_status in aliases:
        raw["payment_status"] = aliases[payment_status]
    elif raw["payment_status"] and raw["payment_status"] not in {
        AdmissionPaymentStatus.UNPAID,
        AdmissionPaymentStatus.PARTIALLY_PAID,
    }:
        raw["payment_status"] = ""

    for key, model in (("course", Course), ("batch", Batch)):
        value = (raw[key] or "").strip()
        if value and not value.isdigit():
            raw[key] = ""
        elif value and not model.objects.filter(pk=int(value)).exists():
            raw[key] = ""

    sort = (raw["sort"] or "").strip()
    if sort not in SORT_ORDER_MAP:
        raw["sort"] = DEFAULT_SORT

    # OD18: overdue category defaults to oldest unpaid overdue due date when the
    # caller did not explicitly choose a sort query param.
    if (
        raw["due_category"] == DUE_CATEGORY_OVERDUE
        and "sort" not in request.GET
    ):
        raw["sort"] = SORT_OVERDUE_OLDEST

    try:
        page_size = int(raw["page_size"])
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE
    if page_size not in PAGE_SIZE_CHOICES:
        raw["page_size"] = str(DEFAULT_PAGE_SIZE)
    return raw


def parse_fee_dues_filters(request):
    raw = _normalize_raw_get(request)
    form = FeeDuesFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}

    def _pk(obj):
        return str(obj.pk) if obj else ""

    if is_valid:
        due_category = (cleaned.get("due_category") or DUE_CATEGORY_ALL).strip().lower()
        if due_category not in DUE_CATEGORY_VALUES:
            due_category = DUE_CATEGORY_ALL
        filters = {
            "q": cleaned.get("q", ""),
            "course": _pk(cleaned.get("course")),
            "batch": _pk(cleaned.get("batch")),
            "payment_status": cleaned.get("payment_status", ""),
            "due_category": due_category,
            "date_from": cleaned.get("date_from"),
            "date_to": cleaned.get("date_to"),
            "sort": cleaned.get("sort") or DEFAULT_SORT,
            "page_size": cleaned.get("page_size") or DEFAULT_PAGE_SIZE,
        }
    else:
        filters = {
            "q": "",
            "course": "",
            "batch": "",
            "payment_status": "",
            "due_category": DUE_CATEGORY_ALL,
            "date_from": None,
            "date_to": None,
            "sort": DEFAULT_SORT,
            "page_size": DEFAULT_PAGE_SIZE,
        }
    if filters["sort"] not in SORT_ORDER_MAP:
        filters["sort"] = DEFAULT_SORT
    return form, filters


def apply_fee_dues_filters(queryset, filters):
    search = filters.get("q") or ""
    if search:
        queryset = queryset.filter(
            Q(admission_number__icontains=search)
            | Q(student_name__icontains=search)
            | Q(mobile__icontains=search)
            | Q(email__icontains=search)
            | Q(batch__batch_number__icontains=search)
        )
    course = filters.get("course") or ""
    if course:
        queryset = queryset.filter(course_id=int(course))
    batch = filters.get("batch") or ""
    if batch:
        queryset = queryset.filter(batch_id=int(batch))
    payment_status = filters.get("payment_status") or ""
    if payment_status == AdmissionPaymentStatus.UNPAID:
        queryset = queryset.filter(annotated_total_paid__lte=ZERO)
    elif payment_status == AdmissionPaymentStatus.PARTIALLY_PAID:
        queryset = queryset.filter(annotated_total_paid__gt=ZERO)
    date_from = filters.get("date_from")
    if date_from:
        queryset = queryset.filter(admission_date__gte=date_from)
    date_to = filters.get("date_to")
    if date_to:
        queryset = queryset.filter(admission_date__lte=date_to)
    return queryset


def apply_fee_dues_sort(queryset, filters):
    sort = filters.get("sort") or DEFAULT_SORT
    order = SORT_ORDER_MAP.get(sort, SORT_ORDER_MAP[DEFAULT_SORT])
    return queryset.order_by(*order)


def filters_querystring(filters):
    params = {}
    if filters.get("q"):
        params["q"] = filters["q"]
    if filters.get("course"):
        params["course"] = filters["course"]
    if filters.get("batch"):
        params["batch"] = filters["batch"]
    if filters.get("payment_status"):
        params["payment_status"] = filters["payment_status"]
    due_category = filters.get("due_category") or DUE_CATEGORY_ALL
    if due_category != DUE_CATEGORY_ALL:
        params["due_category"] = due_category
    if filters.get("date_from"):
        params["date_from"] = filters["date_from"].isoformat()
    if filters.get("date_to"):
        params["date_to"] = filters["date_to"].isoformat()
    sort = filters.get("sort") or DEFAULT_SORT
    if sort != DEFAULT_SORT:
        params["sort"] = sort
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    if page_size != DEFAULT_PAGE_SIZE:
        params["page_size"] = str(page_size)
    return urlencode(params)


def has_active_filters(filters):
    return bool(
        filters.get("q")
        or filters.get("course")
        or filters.get("batch")
        or filters.get("payment_status")
        or (
            filters.get("due_category")
            and filters["due_category"] != DUE_CATEGORY_ALL
        )
        or filters.get("date_from")
        or filters.get("date_to")
        or (filters.get("sort") and filters["sort"] != DEFAULT_SORT)
        or (filters.get("page_size") and filters["page_size"] != DEFAULT_PAGE_SIZE)
    )


def money_display(value: Decimal) -> Decimal:
    return quantize_money(value or ZERO)
