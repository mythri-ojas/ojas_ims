"""Expense list filters and query helpers (P018-B2 / extended P018-B6)."""

from urllib.parse import urlencode

from django.db.models import DecimalField, Exists, F, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from .expense_categories import SEARCH_MAX_LENGTH
from .expenses import get_scoped_expenses
from .forms_expense_reports import AdvancedExpenseFilterForm
from .forms_expenses import ExpenseListFilterForm
from .models import Expense, ExpensePayment, RecurringExpenseOccurrence

PAGE_SIZE_CHOICES = (10, 20, 50)
DEFAULT_PAGE_SIZE = 20


def _normalize_raw_get(request):
    raw = {
        "q": request.GET.get("q", ""),
        "status": request.GET.get("status", ""),
        "payment_status": request.GET.get("payment_status", ""),
        "centre": request.GET.get("centre", ""),
        "category": request.GET.get("category", ""),
        "funding_classification": request.GET.get("funding_classification", ""),
        "vendor": request.GET.get("vendor", ""),
        "expense_date_from": request.GET.get("expense_date_from", ""),
        "expense_date_to": request.GET.get("expense_date_to", ""),
        "payment_mode": request.GET.get("payment_mode", ""),
        "origin": request.GET.get("origin", ""),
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
    # Prefer advanced form; fall back fields remain compatible with ExpenseListFilterForm.
    form = AdvancedExpenseFilterForm(data=raw, user=request.user)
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
    category = cleaned.get("category") if is_valid else None
    filters = {
        "q": q,
        "status": cleaned.get("status", raw["status"]) if is_valid else raw["status"],
        "payment_status": (
            cleaned.get("payment_status", raw.get("payment_status", ""))
            if is_valid
            else raw.get("payment_status", "")
        ),
        "centre": centre,
        "category": category,
        "funding_classification": (
            cleaned.get("funding_classification", raw.get("funding_classification", ""))
            if is_valid
            else raw.get("funding_classification", "")
        ),
        "vendor": (
            cleaned.get("vendor", raw.get("vendor", ""))
            if is_valid
            else raw.get("vendor", "")
        ),
        "expense_date_from": cleaned.get("expense_date_from") if is_valid else None,
        "expense_date_to": cleaned.get("expense_date_to") if is_valid else None,
        "payment_mode": (
            cleaned.get("payment_mode", raw.get("payment_mode", ""))
            if is_valid
            else raw.get("payment_mode", "")
        ),
        "origin": (
            cleaned.get("origin", raw.get("origin", ""))
            if is_valid
            else raw.get("origin", "")
        ),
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


def _annotate_paid_amount(queryset):
    paid_subq = (
        ExpensePayment.objects.filter(
            expense_id=OuterRef("pk"),
            status=ExpensePayment.Status.POSTED,
        )
        .values("expense_id")
        .annotate(total=Sum("amount"))
        .values("total")[:1]
    )
    return queryset.annotate(
        paid_amount=Coalesce(
            Subquery(paid_subq),
            Value(0),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    )


def apply_expense_filters(queryset, filters):
    search = (filters.get("q") or "").strip()
    status = filters.get("status") or ""
    payment_status = (filters.get("payment_status") or "").strip()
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
    category = filters.get("category")
    if category is not None:
        queryset = queryset.filter(category_id=category.pk)
    classification = (filters.get("funding_classification") or "").strip()
    if classification:
        queryset = queryset.filter(funding_classification=classification)
    vendor = (filters.get("vendor") or "").strip()
    if vendor:
        queryset = queryset.filter(vendor_name__icontains=vendor)
    if filters.get("expense_date_from"):
        queryset = queryset.filter(expense_date__gte=filters["expense_date_from"])
    if filters.get("expense_date_to"):
        queryset = queryset.filter(expense_date__lte=filters["expense_date_to"])
    origin = (filters.get("origin") or "").strip().upper()
    if origin == "RECURRING":
        queryset = queryset.filter(
            Exists(
                RecurringExpenseOccurrence.objects.filter(
                    expense_id=OuterRef("pk"),
                    status=RecurringExpenseOccurrence.Status.GENERATED,
                )
            )
        )
    elif origin == "NON_RECURRING":
        queryset = queryset.filter(
            ~Exists(
                RecurringExpenseOccurrence.objects.filter(
                    expense_id=OuterRef("pk"),
                    status=RecurringExpenseOccurrence.Status.GENERATED,
                )
            )
        )
    payment_mode = (filters.get("payment_mode") or "").strip()
    if payment_mode:
        queryset = queryset.filter(
            Exists(
                ExpensePayment.objects.filter(
                    expense_id=OuterRef("pk"),
                    status=ExpensePayment.Status.POSTED,
                    mode=payment_mode,
                )
            )
        )
    if payment_status:
        queryset = _annotate_paid_amount(queryset)
        approved = Expense.ApprovalStatus.APPROVED
        if payment_status == "UNPAID":
            queryset = queryset.filter(approval_status=approved, paid_amount=0)
        elif payment_status == "PARTIALLY_PAID":
            queryset = queryset.filter(approval_status=approved).filter(
                paid_amount__gt=0,
                paid_amount__lt=F("amount"),
            )
        elif payment_status == "FULLY_PAID":
            queryset = queryset.filter(
                approval_status=approved, paid_amount__gte=F("amount")
            )
    return queryset.order_by("-expense_date", "-id")


def filters_querystring(filters):
    items = []
    for key in (
        "q",
        "status",
        "payment_status",
        "funding_classification",
        "vendor",
        "payment_mode",
        "origin",
        "page_size",
    ):
        value = filters.get(key, "")
        if value in ("", None):
            continue
        if key == "page_size" and int(value) == DEFAULT_PAGE_SIZE:
            continue
        items.append((key, value))
    for key in ("expense_date_from", "expense_date_to"):
        value = filters.get(key)
        if value:
            items.append((key, value.isoformat()))
    centre = filters.get("centre")
    if centre:
        items.append(("centre", str(centre.pk)))
    category = filters.get("category")
    if category:
        items.append(("category", str(category.pk)))
    return urlencode(items)


def has_active_filters(filters):
    return bool(
        filters.get("q")
        or filters.get("status")
        or filters.get("payment_status")
        or filters.get("centre")
        or filters.get("category")
        or filters.get("funding_classification")
        or filters.get("vendor")
        or filters.get("expense_date_from")
        or filters.get("expense_date_to")
        or filters.get("payment_mode")
        or filters.get("origin")
    )


def filtered_expenses(user, filters):
    return apply_expense_filters(get_scoped_expenses(user), filters)
