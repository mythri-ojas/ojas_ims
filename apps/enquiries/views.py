from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.choices import EnquiryStatus
from common.pagination import paginate_queryset
from common.permissions import (
    can_manage_enquiries,
    can_view_enquiries,
    enquiry_permission_flags,
    role_required,
)

from .followups import (
    DEFAULT_PAGE_SIZE as FOLLOWUP_PAGE_SIZE,
    PAGE_SIZE_CHOICES as FOLLOWUP_PAGE_SIZE_CHOICES,
    apply_followup_filters,
    filters_querystring as followup_filters_querystring,
    follow_up_summary_stats,
    has_active_followup_filters,
    latest_remarks_map,
    parse_followup_filters,
    queryset_for_category,
)
from .forms import EnquiryFollowUpForm, EnquiryForm
from .listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    SORT_CHOICES,
    apply_enquiry_filters,
    base_enquiry_queryset,
    enquiry_summary_stats,
    filters_querystring,
    has_active_filters,
    parse_list_filters,
)
from .models import TERMINAL_ENQUIRY_STATUSES, Enquiry


TERMINAL_STATUSES = set(TERMINAL_ENQUIRY_STATUSES)


def _enquiry_list_context(request, form, *, show_create_modal=False):
    filter_form, filters = parse_list_filters(request)
    queryset = apply_enquiry_filters(base_enquiry_queryset(), filters)
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    list_query = filters_querystring(filters)
    enquiry_list_url = reverse("enquiry_list")
    stats = enquiry_summary_stats()
    context = {
        "page_title": "Enquiry Management",
        "enquiries": page_obj.object_list,
        "page_obj": page_obj,
        "form": form,
        "filter_form": filter_form,
        "show_create_modal": show_create_modal,
        "stats": stats,
        "filters": filters,
        "list_query": list_query,
        "has_active_filters": has_active_filters(filters),
        "status_choices": EnquiryStatus.choices,
        "sort_choices": SORT_CHOICES,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "result_count": page_obj.paginator.count,
        "summary_cards": [
            {
                "key": "total",
                "label": "Total Enquiries",
                "value": stats["total"] or 0,
                "hint": "All enquiries",
                "url": enquiry_list_url,
                "icon": "bi-people",
                "tone": "primary",
            },
            {
                "key": "new",
                "label": "New Enquiries",
                "value": stats["new_count"] or 0,
                "hint": "Status: New",
                "url": f"{enquiry_list_url}?status={EnquiryStatus.NEW}",
                "icon": "bi-person-plus",
                "tone": "info",
            },
            {
                "key": "interested",
                "label": "Interested",
                "value": stats["interested_count"] or 0,
                "hint": "Status: Interested",
                "url": f"{enquiry_list_url}?status={EnquiryStatus.INTERESTED}",
                "icon": "bi-hand-thumbs-up",
                "tone": "success",
            },
            {
                "key": "follow_up",
                "label": "Follow-up",
                "value": stats["follow_up_count"] or 0,
                "hint": "Status: Follow-up",
                "url": f"{enquiry_list_url}?status={EnquiryStatus.FOLLOW_UP}",
                "icon": "bi-telephone",
                "tone": "warning",
            },
        ],
    }
    context.update(enquiry_permission_flags(request.user))
    return context


def _apply_follow_up_to_enquiry(enquiry, follow_up):
    enquiry.status = follow_up.status_after
    if follow_up.status_after in TERMINAL_STATUSES and not follow_up.next_follow_up_at:
        enquiry.next_follow_up_at = None
        enquiry.next_follow_up_action = ""
    else:
        enquiry.next_follow_up_at = follow_up.next_follow_up_at
        enquiry.next_follow_up_action = follow_up.next_follow_up_action
    enquiry.save(
        update_fields=[
            "status",
            "next_follow_up_at",
            "next_follow_up_action",
            "updated_at",
        ]
    )


@login_required
@role_required(
    can_view_enquiries,
    message="You do not have permission to view enquiries.",
)
def enquiry_list(request):
    return render(
        request,
        "enquiries/enquiry_list.html",
        _enquiry_list_context(
            request,
            EnquiryForm(user=request.user),
            show_create_modal=False,
        ),
    )


@login_required
@role_required(
    can_view_enquiries,
    message="You do not have permission to view enquiries.",
)
def enquiry_followup_list(request):
    filter_form, filters = parse_followup_filters(request)
    queryset = apply_followup_filters(
        queryset_for_category(filters.get("category") or ""),
        filters,
    )
    page_size = filters.get("page_size") or FOLLOWUP_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    enquiry_ids = [row.pk for row in page_obj.object_list]
    remarks_map = latest_remarks_map(enquiry_ids)
    for row in page_obj.object_list:
        row.latest_followup_remarks = remarks_map.get(row.pk, "")

    stats = follow_up_summary_stats()
    followup_list_url = reverse("enquiry_followup_list")
    list_query = followup_filters_querystring(filters)
    context = {
        "page_title": "Enquiry Follow-ups",
        "enquiries": page_obj.object_list,
        "page_obj": page_obj,
        "filter_form": filter_form,
        "filters": filters,
        "list_query": list_query,
        "has_active_filters": has_active_followup_filters(filters),
        "result_count": page_obj.paginator.count,
        "page_size_choices": FOLLOWUP_PAGE_SIZE_CHOICES,
        "stats": stats,
        "summary_cards": [
            {
                "key": "today",
                "label": "Today's Follow-ups",
                "value": stats["today_count"],
                "hint": "Scheduled for today",
                "url": f"{followup_list_url}?category=today",
                "icon": "bi-calendar-day",
                "tone": "info",
            },
            {
                "key": "overdue",
                "label": "Overdue Follow-ups",
                "value": stats["overdue_count"],
                "hint": "Scheduled before today",
                "url": f"{followup_list_url}?category=overdue",
                "icon": "bi-exclamation-triangle",
                "tone": "warning",
            },
            {
                "key": "upcoming",
                "label": "Upcoming Follow-ups",
                "value": stats["upcoming_count"],
                "hint": "Scheduled after today",
                "url": f"{followup_list_url}?category=upcoming",
                "icon": "bi-calendar-event",
                "tone": "success",
            },
        ],
        "due_count": stats["due_count"],
        "due_url": f"{followup_list_url}?category=due",
        "enquiry_list_url": reverse("enquiry_list"),
    }
    context.update(enquiry_permission_flags(request.user))
    return render(request, "enquiries/enquiry_followup_list.html", context)


@login_required
@role_required(
    can_manage_enquiries,
    message="You do not have permission to create enquiries.",
)
@require_http_methods(["GET", "POST"])
def enquiry_create(request):
    if request.method == "POST":
        form = EnquiryForm(request.POST, user=request.user)
        if form.is_valid():
            enquiry = form.save(commit=False)
            enquiry.created_by = request.user
            if not enquiry.assigned_to_id:
                enquiry.assigned_to = request.user
            enquiry.save()
            messages.success(
                request,
                f"Enquiry {enquiry.enquiry_code} created for {enquiry.candidate_name}.",
            )
            return redirect("enquiry_list")
    else:
        form = EnquiryForm(user=request.user)

    return render(
        request,
        "enquiries/enquiry_list.html",
        _enquiry_list_context(
            request,
            form,
            show_create_modal=request.method == "POST",
        ),
        status=400 if request.method == "POST" else 200,
    )


@login_required
@role_required(
    can_manage_enquiries,
    message="You do not have permission to edit enquiries.",
)
@require_http_methods(["GET", "POST"])
def enquiry_update(request, pk):
    enquiry = get_object_or_404(
        Enquiry.objects.select_related("course", "assigned_to"),
        pk=pk,
    )
    if request.method == "POST":
        form = EnquiryForm(request.POST, instance=enquiry, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                f"Enquiry {enquiry.enquiry_code} updated.",
            )
            return redirect("enquiry_detail", pk=enquiry.pk)
    else:
        form = EnquiryForm(instance=enquiry, user=request.user)

    context = {
        "page_title": "Edit Enquiry",
        "form": form,
        "enquiry": enquiry,
        "is_edit": True,
    }
    context.update(enquiry_permission_flags(request.user))
    return render(request, "enquiries/enquiry_form.html", context)


@login_required
@role_required(
    can_view_enquiries,
    message="You do not have permission to view enquiries.",
)
def enquiry_detail(request, pk):
    enquiry = get_object_or_404(
        Enquiry.objects.select_related("course", "assigned_to", "created_by"),
        pk=pk,
    )
    follow_ups = enquiry.follow_ups.select_related("created_by")
    followup_form = EnquiryFollowUpForm(enquiry=enquiry, user=request.user)
    open_followup = request.GET.get("record_followup") == "1"
    context = {
        "page_title": "Enquiry Details",
        "enquiry": enquiry,
        "follow_ups": follow_ups,
        "followup_form": followup_form,
        "show_followup_modal": open_followup,
    }
    context.update(enquiry_permission_flags(request.user))
    return render(request, "enquiries/enquiry_detail.html", context)


@login_required
@role_required(
    can_manage_enquiries,
    message="You do not have permission to add follow-ups.",
)
@require_http_methods(["POST"])
def enquiry_followup_create(request, pk):
    enquiry = get_object_or_404(
        Enquiry.objects.select_related("course", "assigned_to", "created_by"),
        pk=pk,
    )
    form = EnquiryFollowUpForm(request.POST, enquiry=enquiry, user=request.user)
    if form.is_valid():
        with transaction.atomic():
            follow_up = form.save(commit=False)
            follow_up.enquiry = enquiry
            follow_up.created_by = request.user
            follow_up.save()
            _apply_follow_up_to_enquiry(enquiry, follow_up)
        messages.success(
            request,
            f"Follow-up saved. Status is now {enquiry.get_status_display()}.",
        )
        return redirect("enquiry_detail", pk=enquiry.pk)

    follow_ups = enquiry.follow_ups.select_related("created_by")
    context = {
        "page_title": "Enquiry Details",
        "enquiry": enquiry,
        "follow_ups": follow_ups,
        "followup_form": form,
        "show_followup_modal": True,
    }
    context.update(enquiry_permission_flags(request.user))
    return render(
        request,
        "enquiries/enquiry_detail.html",
        context,
        status=400,
    )
