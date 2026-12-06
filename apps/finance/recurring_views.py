"""Recurring expense workspace views (P018-B5)."""

from __future__ import annotations

from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.permissions import (
    can_create_recurring_expenses,
    can_generate_recurring_expense,
    can_manage_recurring_expense_config,
    can_skip_recurring_occurrence,
    can_view_recurring_expenses,
    expense_permission_flags,
    role_required,
)

from .expense_payments import derive_payment_status
from .fee_followups import business_today
from .forms_recurring import (
    RecurringExpenseFilterForm,
    RecurringExpenseForm,
    RecurringGenerateForm,
    RecurringReasonForm,
)
from .models import RecurringExpense, RecurringExpenseOccurrence
from .recurring_expenses import (
    DueClassification,
    can_access_recurring_expense,
    create_recurring_expense,
    find_virtual_occurrence,
    generate_expense_from_occurrence,
    list_eligible_virtual_occurrences,
    list_schedule_with_materialized,
    pause_recurring_expense,
    resume_recurring_expense,
    revise_recurring_expense,
    recurring_summary_stats,
    schedule_preview_for_form,
    skip_recurring_occurrence,
    template_due_classification,
)
from .recurring_listing import (
    DEFAULT_PAGE_SIZE,
    filter_by_due_classification,
    filtered_recurring_expenses,
    filters_querystring,
    has_active_filters,
    parse_recurring_filters,
)


def _get_recurring_or_404(user, pk: int) -> RecurringExpense:
    recurring = get_object_or_404(
        RecurringExpense.objects.select_related("centre", "category"),
        pk=pk,
    )
    if not can_access_recurring_expense(user, recurring):
        raise Http404("Recurring expense not found.")
    return recurring


def _list_context(request, filters, page_obj, stats):
    list_url = reverse("recurring_expense_list")
    qs = filters_querystring(filters)

    def card_url(due=None, status=None):
        params = []
        if due:
            params.append(f"due={due}")
        if status:
            params.append(f"status={status}")
        if qs and not due and not status:
            return f"{list_url}?{qs}"
        suffix = "&".join(params)
        return f"{list_url}?{suffix}" if suffix else list_url

    return {
        **expense_permission_flags(request.user),
        "stats": stats,
        "page_obj": page_obj,
        "filters": filters,
        "filter_form": RecurringExpenseFilterForm(
            initial={
                "q": filters.get("q") or "",
                "status": filters.get("status") or "",
                "frequency": filters.get("frequency") or "",
                "due": filters.get("due") or "",
                "centre": filters.get("centre"),
                "category": filters.get("category"),
                "page_size": filters.get("page_size") or DEFAULT_PAGE_SIZE,
            },
            user=request.user,
        ),
        "has_active_filters": has_active_filters(filters),
        "filters_qs": qs,
        "summary_cards": [
            {
                "key": "active",
                "label": "Active templates",
                "value": stats["active_templates"],
                "hint": "Planning templates in force",
                "icon": "bi-arrow-repeat",
                "tone": "info",
                "url": card_url(status="ACTIVE"),
                "money": False,
            },
            {
                "key": "due_today",
                "label": "Due today",
                "value": stats["due_today"],
                "hint": "Eligible occurrences",
                "icon": "bi-calendar-event",
                "tone": "warning",
                "url": card_url(due="DUE_TODAY"),
                "money": False,
            },
            {
                "key": "overdue",
                "label": "Overdue occurrences",
                "value": stats["overdue"],
                "hint": "Ungenerated past dues",
                "icon": "bi-exclamation-triangle",
                "tone": "danger",
                "url": card_url(due="OVERDUE"),
                "money": False,
            },
            {
                "key": "upcoming",
                "label": "Upcoming — 30 days",
                "value": stats["upcoming_30"],
                "hint": "Eligible upcoming periods",
                "icon": "bi-calendar-week",
                "tone": "primary",
                "url": card_url(due="UPCOMING"),
                "money": False,
            },
            {
                "key": "generated_month",
                "label": "Generated this month",
                "value": stats["generated_this_month"],
                "hint": "Linked draft/posted expenses",
                "icon": "bi-check2-square",
                "tone": "success",
                "url": list_url,
                "money": False,
            },
            {
                "key": "paused",
                "label": "Paused templates",
                "value": stats["paused_templates"],
                "hint": "No new eligible periods",
                "icon": "bi-pause-circle",
                "tone": "secondary",
                "url": card_url(status="PAUSED"),
                "money": False,
            },
        ],
        "DueClassification": DueClassification,
        "template_due_classification": template_due_classification,
    }


@role_required(can_view_recurring_expenses)
@require_http_methods(["GET"])
def recurring_expense_list(request):
    try:
        filters = parse_recurring_filters(request.GET, request.user)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("recurring_expense_list")

    qs = filtered_recurring_expenses(request.user, filters)
    due = filters.get("due") or ""
    if due:
        rows = filter_by_due_classification(request.user, qs, due)
        paginator = Paginator(rows, filters["page_size"])
        page_obj = paginator.get_page(request.GET.get("page"))
    else:
        paginator = Paginator(qs, filters["page_size"])
        page_obj = paginator.get_page(request.GET.get("page"))

    stats = recurring_summary_stats(request.user)
    context = _list_context(request, filters, page_obj, stats)
    # Annotate due class for visible rows
    rows_out = []
    for item in page_obj.object_list:
        rows_out.append(
            {
                "obj": item,
                "due_class": template_due_classification(item),
            }
        )
    context["rows"] = rows_out
    return render(request, "finance/recurring_expense_list.html", context)


@role_required(can_create_recurring_expenses)
@require_http_methods(["GET", "POST"])
def recurring_expense_create(request):
    preview = []
    if request.method == "POST":
        form = RecurringExpenseForm(request.POST, user=request.user)
        if form.is_valid():
            centre, category, data, _reason = form.service_payload()
            try:
                preview = schedule_preview_for_form(
                    start_date=data["start_date"],
                    schedule_anchor_date=data["schedule_anchor_date"],
                    frequency=data["frequency"],
                    custom_interval_days=data.get("custom_interval_days"),
                    end_date=data.get("end_date"),
                    count=6,
                )
                recurring = create_recurring_expense(
                    actor=request.user,
                    centre=centre,
                    category=category,
                    **data,
                )
                messages.success(
                    request,
                    f"Recurring template {recurring.recurring_number} created.",
                )
                return redirect("recurring_expense_detail", pk=recurring.pk)
            except ValidationError as exc:
                if hasattr(exc, "message_dict"):
                    for field, errs in exc.message_dict.items():
                        for err in errs:
                            if field in form.fields:
                                form.add_error(field, err)
                            else:
                                form.add_error(None, err)
                else:
                    form.add_error(None, exc)
        elif form.is_bound:
            cleaned = form.data
            try:
                from datetime import date as date_cls

                start = cleaned.get("start_date")
                anchor = cleaned.get("schedule_anchor_date") or start
                freq = cleaned.get("frequency")
                if start and anchor and freq:
                    preview = schedule_preview_for_form(
                        start_date=date_cls.fromisoformat(start),
                        schedule_anchor_date=date_cls.fromisoformat(anchor),
                        frequency=freq,
                        custom_interval_days=int(cleaned["custom_interval_days"])
                        if cleaned.get("custom_interval_days")
                        else None,
                        end_date=date_cls.fromisoformat(cleaned["end_date"])
                        if cleaned.get("end_date")
                        else None,
                        count=6,
                    )
            except (TypeError, ValueError, ValidationError):
                preview = []
    else:
        form = RecurringExpenseForm(user=request.user)

    return render(
        request,
        "finance/recurring_expense_form.html",
        {
            **expense_permission_flags(request.user),
            "form": form,
            "is_edit": False,
            "preview_dates": preview,
            "page_title": "New recurring expense",
        },
    )


@role_required(can_view_recurring_expenses)
@require_http_methods(["GET"])
def recurring_expense_detail(request, pk: int):
    recurring = _get_recurring_or_404(request.user, pk)

    today = business_today()
    outstanding = list_eligible_virtual_occurrences(
        recurring, today=today, upcoming_days=90, include_overdue=True
    )
    history_occ = list(
        recurring.occurrences.select_related(
            "expense", "generated_by", "skipped_by"
        ).order_by("-due_date", "-id")[:50]
    )
    for occ in history_occ:
        if occ.expense_id:
            occ.payment_status_display = derive_payment_status(occ.expense)
        else:
            occ.payment_status_display = "—"
    change_history = list(
        recurring.change_history.select_related("actor").order_by("-acted_at", "-id")[:50]
    )
    schedule = list_schedule_with_materialized(
        recurring, today=today, until_date=today + timedelta(days=365)
    )[:24]

    return render(
        request,
        "finance/recurring_expense_detail.html",
        {
            **expense_permission_flags(request.user),
            "recurring": recurring,
            "due_class": template_due_classification(recurring, today=today),
            "outstanding": outstanding,
            "history_occ": history_occ,
            "change_history": change_history,
            "schedule": schedule,
            "can_edit": can_manage_recurring_expense_config(request.user),
            "can_pause": (
                can_manage_recurring_expense_config(request.user)
                and recurring.status == RecurringExpense.Status.ACTIVE
            ),
            "can_resume": (
                can_manage_recurring_expense_config(request.user)
                and recurring.status == RecurringExpense.Status.PAUSED
            ),
            "can_generate": can_generate_recurring_expense(request.user),
            "can_skip": can_skip_recurring_occurrence(request.user),
            "DueClassification": DueClassification,
            "OccurrenceStatus": RecurringExpenseOccurrence.Status,
        },
    )


@role_required(can_manage_recurring_expense_config)
@require_http_methods(["GET", "POST"])
def recurring_expense_edit(request, pk: int):
    recurring = _get_recurring_or_404(request.user, pk)
    if recurring.status == RecurringExpense.Status.RETIRED:
        messages.error(request, "Retired templates cannot be edited.")
        return redirect("recurring_expense_detail", pk=pk)

    initial = {
        "centre": recurring.centre_id,
        "category": recurring.category_id,
        "title": recurring.title,
        "description": recurring.description,
        "vendor_name": recurring.vendor_name,
        "vendor_contact": recurring.vendor_contact,
        "amount_type": recurring.amount_type,
        "expected_amount": recurring.expected_amount,
        "frequency": recurring.frequency,
        "custom_interval_days": recurring.custom_interval_days,
        "schedule_anchor_date": recurring.schedule_anchor_date,
        "start_date": recurring.start_date,
        "end_date": recurring.end_date,
    }
    if request.method == "POST":
        form = RecurringExpenseForm(
            request.POST, user=request.user, is_edit=True, initial=initial
        )
        if form.is_valid():
            _centre, category, data, reason = form.service_payload()
            try:
                revise_recurring_expense(
                    actor=request.user,
                    recurring=recurring,
                    reason=reason or "Configuration updated",
                    category=category,
                    **data,
                )
                messages.success(request, "Recurring template updated.")
                return redirect("recurring_expense_detail", pk=pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    else:
        form = RecurringExpenseForm(
            user=request.user, is_edit=True, initial=initial
        )
    return render(
        request,
        "finance/recurring_expense_form.html",
        {
            **expense_permission_flags(request.user),
            "form": form,
            "is_edit": True,
            "recurring": recurring,
            "preview_dates": [],
            "page_title": f"Edit {recurring.recurring_number}",
        },
    )


@role_required(can_manage_recurring_expense_config)
@require_http_methods(["GET", "POST"])
def recurring_expense_pause(request, pk: int):
    recurring = _get_recurring_or_404(request.user, pk)
    if request.method == "POST":
        form = RecurringReasonForm(request.POST)
        if form.is_valid():
            try:
                pause_recurring_expense(
                    actor=request.user,
                    recurring=recurring,
                    reason=form.cleaned_data["reason"],
                )
                messages.success(request, "Template paused.")
                return redirect("recurring_expense_detail", pk=pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    else:
        form = RecurringReasonForm()
    return render(
        request,
        "finance/recurring_expense_reason.html",
        {
            **expense_permission_flags(request.user),
            "form": form,
            "recurring": recurring,
            "action_label": "Pause template",
            "action_url": reverse("recurring_expense_pause", kwargs={"pk": pk}),
        },
    )


@role_required(can_manage_recurring_expense_config)
@require_http_methods(["GET", "POST"])
def recurring_expense_resume(request, pk: int):
    recurring = _get_recurring_or_404(request.user, pk)
    if request.method == "POST":
        form = RecurringReasonForm(request.POST)
        if form.is_valid():
            try:
                resume_recurring_expense(
                    actor=request.user,
                    recurring=recurring,
                    reason=form.cleaned_data["reason"],
                )
                messages.success(request, "Template resumed.")
                return redirect("recurring_expense_detail", pk=pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    else:
        form = RecurringReasonForm()
    return render(
        request,
        "finance/recurring_expense_reason.html",
        {
            **expense_permission_flags(request.user),
            "form": form,
            "recurring": recurring,
            "action_label": "Resume template",
            "action_url": reverse("recurring_expense_resume", kwargs={"pk": pk}),
        },
    )


@role_required(can_skip_recurring_occurrence)
@require_http_methods(["GET", "POST"])
def recurring_occurrence_skip(request, pk: int):
    recurring = _get_recurring_or_404(request.user, pk)
    period_key = request.GET.get("period_key") or request.POST.get("period_key")
    series_index = request.GET.get("series_index") or request.POST.get("series_index")
    series_index_int = int(series_index) if series_index not in (None, "") else None
    if request.method == "POST":
        form = RecurringReasonForm(request.POST)
        if form.is_valid():
            try:
                skip_recurring_occurrence(
                    actor=request.user,
                    recurring=recurring,
                    reason=form.cleaned_data["reason"],
                    period_key=period_key or None,
                    series_index=series_index_int,
                )
                messages.success(request, "Occurrence skipped.")
                return redirect("recurring_expense_detail", pk=pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    else:
        form = RecurringReasonForm()
    return render(
        request,
        "finance/recurring_expense_reason.html",
        {
            **expense_permission_flags(request.user),
            "form": form,
            "recurring": recurring,
            "action_label": "Skip occurrence",
            "action_url": reverse("recurring_occurrence_skip", kwargs={"pk": pk}),
            "hidden_fields": {
                "period_key": period_key or "",
                "series_index": series_index or "",
            },
        },
    )


@role_required(can_generate_recurring_expense)
@require_http_methods(["GET", "POST"])
def recurring_occurrence_generate(request, pk: int):
    recurring = _get_recurring_or_404(request.user, pk)
    period_key = request.GET.get("period_key") or request.POST.get("period_key")
    series_index = request.GET.get("series_index") or request.POST.get("series_index")
    series_index_int = int(series_index) if series_index not in (None, "") else None

    try:
        virtual = find_virtual_occurrence(
            recurring, period_key=period_key or None, series_index=series_index_int
        )
    except ValidationError as exc:
        messages.error(request, str(exc))
        return redirect("recurring_expense_detail", pk=pk)

    if request.method == "POST":
        form = RecurringGenerateForm(
            request.POST,
            amount_type=recurring.amount_type,
            expected_amount=recurring.expected_amount,
        )
        if form.is_valid():
            try:
                _occ, expense = generate_expense_from_occurrence(
                    actor=request.user,
                    recurring=recurring,
                    period_key=period_key or None,
                    series_index=series_index_int,
                    actual_amount=form.cleaned_data.get("actual_amount"),
                    amount_deviation_reason=form.cleaned_data.get(
                        "amount_deviation_reason"
                    )
                    or "",
                    expense_date=form.cleaned_data.get("expense_date"),
                    description=form.cleaned_data.get("description") or "",
                )
                messages.success(
                    request,
                    f"Draft expense created for period {virtual.period_key}.",
                )
                return redirect("expense_detail", pk=expense.pk)
            except ValidationError as exc:
                form.add_error(None, exc)
    else:
        form = RecurringGenerateForm(
            amount_type=recurring.amount_type,
            expected_amount=recurring.expected_amount,
        )

    return render(
        request,
        "finance/recurring_occurrence_generate.html",
        {
            **expense_permission_flags(request.user),
            "form": form,
            "recurring": recurring,
            "virtual": virtual,
            "period_key": period_key or virtual.period_key,
            "series_index": series_index_int
            if series_index_int is not None
            else virtual.series_index,
        },
    )
