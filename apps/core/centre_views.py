"""Centre master views (P018-CF-B1)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.pagination import paginate_queryset
from common.permissions import (
    can_manage_centres,
    can_view_centres,
    centre_permission_flags,
    role_required,
)

from .centre_listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    filtered_centres,
    filters_querystring,
    has_active_filters,
    parse_centre_filters,
)
from .centres import (
    centre_summary_stats,
    create_centre,
    deactivate_centre,
    reactivate_centre,
    update_centre,
)
from .forms_centres import CentreForm
from .models import Centre


def _list_context(request, form, *, show_create_modal=False):
    filter_form, filters = parse_centre_filters(request)
    queryset = filtered_centres(filters)
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    stats = centre_summary_stats()
    list_url = reverse("centre_list")
    context = {
        "page_title": "Centres",
        "centres": page_obj.object_list,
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
                "label": "Total Centres",
                "value": stats["total"] or 0,
                "hint": "All centres",
                "url": list_url,
                "icon": "bi-building",
                "tone": "primary",
            },
            {
                "key": "active",
                "label": "Active Centres",
                "value": stats["active_count"] or 0,
                "hint": "Available for operations",
                "url": f"{list_url}?status=active",
                "icon": "bi-check-circle",
                "tone": "success",
            },
            {
                "key": "inactive",
                "label": "Inactive Centres",
                "value": stats["inactive_count"] or 0,
                "hint": "Preserved for history",
                "url": f"{list_url}?status=inactive",
                "icon": "bi-pause-circle",
                "tone": "neutral",
            },
        ],
        "empty_kind": _empty_kind(filters, stats, page_obj.paginator.count),
    }
    context.update(centre_permission_flags(request.user))
    return context


def _empty_kind(filters, stats, result_count):
    if result_count:
        return None
    status = filters.get("status") or ""
    if filters.get("q"):
        return "search"
    if status == "active":
        return "active"
    if status == "inactive":
        return "inactive"
    if (stats.get("total") or 0) == 0:
        return "none"
    return "search"


@login_required
@role_required(can_view_centres, message="You do not have permission to view centres.")
def centre_list(request):
    return render(
        request,
        "core/centre_list.html",
        _list_context(request, CentreForm(), show_create_modal=False),
    )


@login_required
@role_required(can_manage_centres, message="You do not have permission to create centres.")
@require_http_methods(["GET", "POST"])
def centre_create(request):
    if request.method == "POST":
        form = CentreForm(request.POST)
        if form.is_valid():
            try:
                centre = create_centre(actor=request.user, **form.cleaned_data)
            except ValidationError as exc:
                if hasattr(exc, "error_dict"):
                    for field, errors in exc.error_dict.items():
                        for error in errors:
                            form.add_error(field if field in form.fields else None, error)
                else:
                    form.add_error(None, exc)
            else:
                messages.success(request, f"Centre “{centre.name}” created.")
                return redirect("centre_list")
    else:
        form = CentreForm()
    return render(
        request,
        "core/centre_list.html",
        _list_context(request, form, show_create_modal=True),
        status=400 if request.method == "POST" else 200,
    )


@login_required
@role_required(can_manage_centres, message="You do not have permission to edit centres.")
@require_http_methods(["GET", "POST"])
def centre_update(request, pk):
    centre = get_object_or_404(Centre, pk=pk)
    if request.method == "POST":
        form = CentreForm(request.POST, instance=centre)
        if form.is_valid():
            try:
                update_centre(centre, actor=request.user, **form.cleaned_data)
            except ValidationError as exc:
                if hasattr(exc, "error_dict"):
                    for field, errors in exc.error_dict.items():
                        for error in errors:
                            form.add_error(field if field in form.fields else None, error)
                else:
                    form.add_error(None, exc)
            else:
                messages.success(request, f"Centre “{centre.name}” updated.")
                return redirect("centre_detail", pk=centre.pk)
    else:
        form = CentreForm(instance=centre)
    context = {
        "page_title": "Edit Centre",
        "form": form,
        "centre": centre,
        "is_edit": True,
    }
    context.update(centre_permission_flags(request.user))
    return render(
        request,
        "core/centre_form.html",
        context,
        status=400 if request.method == "POST" and form.errors else 200,
    )


@login_required
@role_required(can_view_centres, message="You do not have permission to view centres.")
def centre_detail(request, pk):
    centre = get_object_or_404(Centre, pk=pk)
    context = {
        "page_title": centre.name,
        "centre": centre,
        "memberships": [],
        "membership_manage_ready": False,
    }
    context.update(centre_permission_flags(request.user))
    # Membership list filled after CF-B2 when the related manager exists.
    if hasattr(centre, "memberships"):
        context["membership_manage_ready"] = True
        context["memberships"] = list(
            centre.memberships.select_related("user", "assigned_by").order_by(
                "-is_active", "user__username"
            )
        )
    return render(request, "core/centre_detail.html", context)


@login_required
@role_required(
    can_manage_centres, message="You do not have permission to deactivate centres."
)
@require_http_methods(["GET", "POST"])
def centre_deactivate(request, pk):
    centre = get_object_or_404(Centre, pk=pk)
    if request.method == "POST":
        deactivate_centre(centre, actor=request.user)
        messages.success(
            request,
            f"Centre “{centre.name}” deactivated. History is preserved.",
        )
        return redirect("centre_list")
    context = {
        "page_title": "Deactivate Centre",
        "centre": centre,
        "action": "deactivate",
    }
    context.update(centre_permission_flags(request.user))
    return render(request, "core/centre_confirm.html", context)


@login_required
@role_required(
    can_manage_centres, message="You do not have permission to reactivate centres."
)
@require_http_methods(["GET", "POST"])
def centre_reactivate(request, pk):
    centre = get_object_or_404(Centre, pk=pk)
    if request.method == "POST":
        reactivate_centre(centre, actor=request.user)
        messages.success(request, f"Centre “{centre.name}” reactivated.")
        return redirect("centre_list")
    context = {
        "page_title": "Reactivate Centre",
        "centre": centre,
        "action": "reactivate",
    }
    context.update(centre_permission_flags(request.user))
    return render(request, "core/centre_confirm.html", context)
