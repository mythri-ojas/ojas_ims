from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from common.pagination import paginate_queryset
from common.permissions import (
    can_manage_faculty,
    can_view_faculty,
    faculty_permission_flags,
    role_required,
)

from .forms import FacultyForm
from .listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    apply_faculty_filters,
    faculty_summary_stats,
    filters_querystring,
    has_active_filters,
    parse_faculty_filters,
)
from .models import Faculty


def _faculty_list_context(request):
    filter_form, filters = parse_faculty_filters(request)
    queryset = apply_faculty_filters(
        Faculty.objects.prefetch_related("courses"),
        filters,
    )
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    stats = faculty_summary_stats()
    faculty_list_url = reverse("faculty_list")
    context = {
        "page_title": "Faculty Master",
        "faculties": page_obj.object_list,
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
                "label": "Total Faculty",
                "value": stats["total"] or 0,
                "hint": "All trainers",
                "url": faculty_list_url,
                "icon": "bi-people",
                "tone": "primary",
            },
            {
                "key": "active",
                "label": "Active Faculty",
                "value": stats["active_count"] or 0,
                "hint": "Available for new batches",
                "url": f"{faculty_list_url}?status=active",
                "icon": "bi-check-circle",
                "tone": "success",
            },
            {
                "key": "inactive",
                "label": "Inactive Faculty",
                "value": stats["inactive_count"] or 0,
                "hint": "Hidden from new allocation",
                "url": f"{faculty_list_url}?status=inactive",
                "icon": "bi-pause-circle",
                "tone": "neutral",
            },
        ],
    }
    context.update(faculty_permission_flags(request.user))
    return context


def _save_faculty(form, *, user, creating):
    with transaction.atomic():
        faculty = form.save(commit=False)
        if creating:
            faculty.created_by = user
        faculty.updated_by = user
        faculty.save()
        form.save_m2m()
    return faculty


@login_required
@role_required(
    can_view_faculty,
    message="You do not have permission to view faculty.",
)
def faculty_list(request):
    return render(request, "faculty/faculty_list.html", _faculty_list_context(request))


@login_required
@role_required(
    can_manage_faculty,
    message="You do not have permission to create faculty.",
)
@require_http_methods(["GET", "POST"])
def faculty_create(request):
    if request.method == "POST":
        form = FacultyForm(request.POST)
        if form.is_valid():
            faculty = _save_faculty(form, user=request.user, creating=True)
            messages.success(request, f"Faculty “{faculty.name}” created.")
            return redirect("faculty_list")
    else:
        form = FacultyForm(initial={"is_active": True})

    context = {
        "page_title": "Add Faculty",
        "form": form,
        "is_edit": False,
        "faculty": None,
    }
    context.update(faculty_permission_flags(request.user))
    return render(
        request,
        "faculty/faculty_form.html",
        context,
        status=400 if request.method == "POST" else 200,
    )


@login_required
@role_required(
    can_manage_faculty,
    message="You do not have permission to edit faculty.",
)
@require_http_methods(["GET", "POST"])
def faculty_update(request, pk):
    faculty = get_object_or_404(
        Faculty.objects.prefetch_related("courses"),
        pk=pk,
    )
    if request.method == "POST":
        form = FacultyForm(request.POST, instance=faculty)
        if form.is_valid():
            faculty = _save_faculty(form, user=request.user, creating=False)
            messages.success(request, f"Faculty “{faculty.name}” updated.")
            return redirect("faculty_list")
    else:
        form = FacultyForm(instance=faculty)

    context = {
        "page_title": "Edit Faculty",
        "form": form,
        "faculty": faculty,
        "is_edit": True,
    }
    context.update(faculty_permission_flags(request.user))
    return render(request, "faculty/faculty_form.html", context)


@login_required
@role_required(
    can_manage_faculty,
    message="You do not have permission to change faculty status.",
)
@require_POST
def faculty_toggle_active(request, pk):
    faculty = get_object_or_404(Faculty, pk=pk)
    faculty.is_active = not faculty.is_active
    faculty.updated_by = request.user
    faculty.save(update_fields=["is_active", "updated_at", "updated_by"])
    if faculty.is_active:
        messages.success(request, f"Faculty “{faculty.name}” is now active.")
    else:
        messages.success(
            request,
            f"Faculty “{faculty.name}” is now inactive. Existing records remain unchanged.",
        )
    next_url = request.POST.get("next") or reverse("faculty_list")
    if not next_url.startswith("/"):
        next_url = reverse("faculty_list")
    return redirect(next_url)
