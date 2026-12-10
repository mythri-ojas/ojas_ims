from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from common.pagination import paginate_queryset
from common.permissions import (
    can_manage_courses,
    can_view_courses,
    course_permission_flags,
    role_required,
)

from .forms import CourseForm
from .listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    apply_course_filters,
    course_summary_stats,
    filters_querystring,
    has_active_filters,
    parse_course_filters,
)
from .models import Course


def _course_list_context(request, form, *, show_create_modal=False):
    filter_form, filters = parse_course_filters(request)
    queryset = apply_course_filters(Course.objects.all(), filters)
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    stats = course_summary_stats()
    course_list_url = reverse("course_list")
    context = {
        "page_title": "Course Master",
        "courses": page_obj.object_list,
        "page_obj": page_obj,
        "form": form,
        "filter_form": filter_form,
        "filters": filters,
        "list_query": filters_querystring(filters),
        "has_active_filters": has_active_filters(filters),
        "result_count": page_obj.paginator.count,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "show_create_modal": show_create_modal,
        "stats": stats,
        "summary_cards": [
            {
                "key": "total",
                "label": "Total Courses",
                "value": stats["total"] or 0,
                "hint": "All courses",
                "url": course_list_url,
                "icon": "bi-journal-bookmark",
                "tone": "primary",
            },
            {
                "key": "active",
                "label": "Active Courses",
                "value": stats["active_count"] or 0,
                "hint": "Available for new enquiries",
                "url": f"{course_list_url}?status=active",
                "icon": "bi-check-circle",
                "tone": "success",
            },
            {
                "key": "inactive",
                "label": "Inactive Courses",
                "value": stats["inactive_count"] or 0,
                "hint": "Hidden from new selection",
                "url": f"{course_list_url}?status=inactive",
                "icon": "bi-pause-circle",
                "tone": "neutral",
            },
        ],
    }
    context.update(course_permission_flags(request.user))
    return context


@login_required
@role_required(
    can_view_courses,
    message="You do not have permission to view courses.",
)
def course_list(request):
    return render(
        request,
        "courses/course_list.html",
        _course_list_context(
            request,
            CourseForm(user=request.user),
            show_create_modal=False,
        ),
    )


@login_required
@role_required(
    can_manage_courses,
    message="You do not have permission to create courses.",
)
@require_http_methods(["GET", "POST"])
def course_create(request):
    if request.method == "POST":
        form = CourseForm(request.POST, user=request.user)
        if form.is_valid():
            course = form.save()
            messages.success(request, f"Course “{course.name}” created.")
            return redirect("course_list")
    else:
        form = CourseForm(user=request.user)

    return render(
        request,
        "courses/course_list.html",
        _course_list_context(
            request,
            form,
            show_create_modal=request.method == "POST",
        ),
        status=400 if request.method == "POST" else 200,
    )


@login_required
@role_required(
    can_manage_courses,
    message="You do not have permission to edit courses.",
)
@require_http_methods(["GET", "POST"])
def course_update(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == "POST":
        form = CourseForm(request.POST, instance=course, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"Course “{course.name}” updated.")
            return redirect("course_list")
    else:
        form = CourseForm(instance=course, user=request.user)

    context = {
        "page_title": "Edit Course",
        "form": form,
        "course": course,
        "is_edit": True,
    }
    context.update(course_permission_flags(request.user))
    return render(request, "courses/course_form.html", context)


@login_required
@role_required(
    can_manage_courses,
    message="You do not have permission to change course status.",
)
@require_POST
def course_toggle_active(request, pk):
    course = get_object_or_404(Course, pk=pk)
    course.is_active = not course.is_active
    course.save(update_fields=["is_active", "updated_at"])
    if course.is_active:
        messages.success(request, f"Course “{course.name}” is now active.")
    else:
        messages.success(
            request,
            f"Course “{course.name}” is now inactive. Existing enquiries remain unchanged.",
        )
    next_url = request.POST.get("next") or reverse("course_list")
    if not next_url.startswith("/"):
        next_url = reverse("course_list")
    return redirect(next_url)
