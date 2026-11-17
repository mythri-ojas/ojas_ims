from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.courses.models import Course
from common.choices import EnquiryStatus
from common.pagination import paginate_queryset
from common.permissions import (
    can_manage_enquiries,
    can_view_enquiries,
    enquiry_permission_flags,
    role_required,
)

from .forms import EnquiryFollowUpForm, EnquiryForm
from .models import TERMINAL_ENQUIRY_STATUSES, Enquiry


TERMINAL_STATUSES = set(TERMINAL_ENQUIRY_STATUSES)


def _enquiry_summary_stats():
    stats = Enquiry.objects.aggregate(
        total=Count("id"),
        new_count=Count("id", filter=Q(status=EnquiryStatus.NEW)),
        interested_count=Count("id", filter=Q(status=EnquiryStatus.INTERESTED)),
        converted_count=Count("id", filter=Q(status=EnquiryStatus.CONVERTED)),
    )
    stats["followups_due"] = Enquiry.objects.overdue_follow_ups().count()
    total = stats["total"] or 0
    converted = stats["converted_count"] or 0
    stats["conversion_rate"] = round((converted / total) * 100) if total else 0
    return stats


def _filtered_enquiries(request):
    queryset = Enquiry.objects.select_related(
        "course",
        "assigned_to",
        "created_by",
    )

    search = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    course_id = request.GET.get("course", "").strip()

    if search:
        queryset = queryset.filter(
            Q(candidate_name__icontains=search)
            | Q(mobile__icontains=search)
            | Q(enquiry_code__icontains=search)
        )
    if status:
        queryset = queryset.filter(status=status)
    if course_id.isdigit():
        queryset = queryset.filter(course_id=int(course_id))

    filters = {
        "q": search,
        "status": status,
        "course": course_id,
    }
    return queryset, filters


def _enquiry_list_context(request, form, *, show_create_modal=False):
    queryset, filters = _filtered_enquiries(request)
    page_obj = paginate_queryset(request, queryset)
    context = {
        "page_title": "Enquiries",
        "enquiries": page_obj.object_list,
        "page_obj": page_obj,
        "form": form,
        "show_create_modal": show_create_modal,
        "stats": _enquiry_summary_stats(),
        "filters": filters,
        "status_choices": EnquiryStatus.choices,
        "courses": Course.objects.filter(is_active=True).order_by("name"),
        "result_count": page_obj.paginator.count,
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
    context = {
        "page_title": "Enquiry Details",
        "enquiry": enquiry,
        "follow_ups": follow_ups,
        "followup_form": followup_form,
        "show_followup_modal": False,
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
