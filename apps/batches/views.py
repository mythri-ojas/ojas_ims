from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.courses.models import Course
from apps.faculty.models import Faculty
from common.choices import BatchStatus
from common.pagination import paginate_queryset
from common.permissions import (
    batch_permission_flags,
    can_cancel_batches,
    can_manage_batches,
    can_view_batches,
    role_required,
)

from .forms import BatchForm
from .listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    apply_batch_filters,
    batch_summary_stats,
    filters_querystring,
    has_active_filters,
    parse_batch_filters,
)
from .models import Batch
from .services import can_transition, save_new_batch


def _batch_list_context(request):
    filter_form, filters = parse_batch_filters(request)
    queryset = apply_batch_filters(
        Batch.objects.select_related("course", "faculty"),
        filters,
    )
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    stats = batch_summary_stats()
    list_url = reverse("batch_list")
    context = {
        "page_title": "Batch Management",
        "batches": page_obj.object_list,
        "page_obj": page_obj,
        "filter_form": filter_form,
        "filters": filters,
        "list_query": filters_querystring(filters),
        "has_active_filters": has_active_filters(filters),
        "result_count": page_obj.paginator.count,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "stats": stats,
        "summary_cards": [
            {
                "key": "total",
                "label": "Total Batches",
                "value": stats["total"] or 0,
                "hint": "All batches",
                "url": list_url,
                "icon": "bi-calendar3",
                "tone": "primary",
            },
            {
                "key": "scheduled",
                "label": "Scheduled Batches",
                "value": stats["scheduled_count"] or 0,
                "hint": "Not started",
                "url": f"{list_url}?status=scheduled",
                "icon": "bi-clock-history",
                "tone": "info",
            },
            {
                "key": "ongoing",
                "label": "Ongoing Batches",
                "value": stats["ongoing_count"] or 0,
                "hint": "In progress",
                "url": f"{list_url}?status=ongoing",
                "icon": "bi-play-circle",
                "tone": "success",
            },
            {
                "key": "completed",
                "label": "Completed Batches",
                "value": stats["completed_count"] or 0,
                "hint": "Finished",
                "url": f"{list_url}?status=completed",
                "icon": "bi-check2-circle",
                "tone": "neutral",
            },
        ],
    }
    context.update(batch_permission_flags(request.user))
    return context


@login_required
@role_required(can_view_batches, message="You do not have permission to view batches.")
def batch_list(request):
    return render(request, "batches/batch_list.html", _batch_list_context(request))


@login_required
@role_required(can_manage_batches, message="You do not have permission to create batches.")
@require_http_methods(["GET", "POST"])
def batch_create(request):
    if request.method == "POST":
        form = BatchForm(request.POST)
        if form.is_valid():
            batch = form.save(commit=False)
            batch.status = BatchStatus.SCHEDULED
            batch.created_by = request.user
            batch.updated_by = request.user
            batch = save_new_batch(batch)
            messages.success(
                request,
                f"Batch “{batch.batch_number}” created.",
            )
            return redirect("batch_list")
    else:
        form = BatchForm(initial={"status": BatchStatus.SCHEDULED})

    context = {
        "page_title": "Start New Batch",
        "form": form,
        "is_edit": False,
        "batch": None,
        "number_preview": form.cleaned_data.get("number_preview")
        if form.is_bound and form.is_valid()
        else "",
        "eligible_faculty_url": reverse("batch_eligible_faculty"),
    }
    context.update(batch_permission_flags(request.user))
    return render(
        request,
        "batches/batch_form.html",
        context,
        status=400 if request.method == "POST" else 200,
    )


@login_required
@role_required(can_manage_batches, message="You do not have permission to edit batches.")
@require_http_methods(["GET", "POST"])
def batch_update(request, pk):
    batch = get_object_or_404(
        Batch.objects.select_related("course", "faculty"),
        pk=pk,
    )
    original_number = batch.batch_number
    original_status = batch.status
    if request.method == "POST":
        form = BatchForm(request.POST, instance=batch)
        if form.is_valid():
            with transaction.atomic():
                updated = form.save(commit=False)
                updated.batch_number = original_number
                updated.status = original_status  # status via dedicated actions
                updated.updated_by = request.user
                updated.save()
            messages.success(request, f"Batch “{original_number}” updated.")
            return redirect("batch_list")
    else:
        form = BatchForm(instance=batch)

    context = {
        "page_title": "Edit Batch",
        "form": form,
        "is_edit": True,
        "batch": batch,
        "number_preview": batch.batch_number,
        "eligible_faculty_url": reverse("batch_eligible_faculty"),
    }
    context.update(batch_permission_flags(request.user))
    return render(request, "batches/batch_form.html", context)


@login_required
@role_required(can_view_batches, message="You do not have permission to view batches.")
@require_GET
def batch_eligible_faculty(request):
    course_id = request.GET.get("course", "").strip()
    if not course_id.isdigit():
        return JsonResponse({"faculty": []})
    course = Course.objects.filter(pk=int(course_id), is_active=True).first()
    if not course:
        return JsonResponse({"faculty": []})
    faculty_rows = (
        Faculty.objects.filter(is_active=True, courses=course)
        .order_by("name", "id")
        .values("id", "name")
    )
    return JsonResponse({"faculty": list(faculty_rows)})


def _set_status(request, pk, new_status, *, success_message):
    batch = get_object_or_404(Batch, pk=pk)
    if not can_transition(batch.status, new_status):
        messages.error(
            request,
            f"Cannot change batch {batch.batch_number} from "
            f"{batch.get_status_display()} to {dict(BatchStatus.choices).get(new_status)}.",
        )
        return redirect("batch_list")
    if new_status == BatchStatus.CANCELLED and not can_cancel_batches(request.user):
        messages.error(request, "You do not have permission to cancel batches.")
        raise_permission = True
    else:
        raise_permission = False
    if raise_permission:
        from django.core.exceptions import PermissionDenied

        raise PermissionDenied("You do not have permission to cancel batches.")

    batch.status = new_status
    batch.updated_by = request.user
    batch.save(update_fields=["status", "updated_at", "updated_by"])
    messages.success(request, success_message.format(number=batch.batch_number))
    next_url = request.POST.get("next") or reverse("batch_list")
    if not next_url.startswith("/"):
        next_url = reverse("batch_list")
    return redirect(next_url)


@login_required
@role_required(can_manage_batches, message="You do not have permission to change batch status.")
@require_POST
def batch_mark_ongoing(request, pk):
    return _set_status(
        request,
        pk,
        BatchStatus.ONGOING,
        success_message="Batch “{number}” is now ongoing.",
    )


@login_required
@role_required(can_manage_batches, message="You do not have permission to change batch status.")
@require_POST
def batch_mark_completed(request, pk):
    return _set_status(
        request,
        pk,
        BatchStatus.COMPLETED,
        success_message="Batch “{number}” is completed.",
    )


@login_required
@role_required(can_cancel_batches, message="You do not have permission to cancel batches.")
@require_POST
def batch_cancel(request, pk):
    return _set_status(
        request,
        pk,
        BatchStatus.CANCELLED,
        success_message="Batch “{number}” was cancelled.",
    )
