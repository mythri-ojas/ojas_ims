"""Expense category master views (P018-B1)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.pagination import paginate_queryset
from common.permissions import (
    can_manage_expense_categories,
    can_view_expense_categories,
    expense_category_permission_flags,
    role_required,
)

from .expense_categories import (
    create_expense_category,
    deactivate_expense_category,
    expense_category_summary_stats,
    reactivate_expense_category,
    update_expense_category,
)
from .expense_category_listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    filtered_expense_categories,
    filters_querystring,
    has_active_filters,
    parse_expense_category_filters,
)
from .forms_expense_categories import ExpenseCategoryForm
from .models import ExpenseCategory


def _list_context(request, form, *, show_create_modal=False):
    filter_form, filters = parse_expense_category_filters(request)
    queryset = filtered_expense_categories(filters)
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    stats = expense_category_summary_stats()
    list_url = reverse("expense_category_list")
    context = {
        "page_title": "Expense Categories",
        "categories": page_obj.object_list,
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
                "label": "Total Categories",
                "value": stats["total"] or 0,
                "hint": "All categories",
                "url": list_url,
                "icon": "bi-tags",
                "tone": "primary",
            },
            {
                "key": "active",
                "label": "Active Categories",
                "value": stats["active_count"] or 0,
                "hint": "Available for new expenses",
                "url": f"{list_url}?status=active",
                "icon": "bi-check-circle",
                "tone": "success",
            },
            {
                "key": "inactive",
                "label": "Inactive Categories",
                "value": stats["inactive_count"] or 0,
                "hint": "Preserved for history",
                "url": f"{list_url}?status=inactive",
                "icon": "bi-pause-circle",
                "tone": "neutral",
            },
        ],
        "empty_kind": _empty_kind(filters, stats, page_obj.paginator.count),
    }
    context.update(expense_category_permission_flags(request.user))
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
@role_required(
    can_view_expense_categories,
    message="You do not have permission to view expense categories.",
)
def expense_category_list(request):
    return render(
        request,
        "finance/expense_category_list.html",
        _list_context(request, ExpenseCategoryForm(), show_create_modal=False),
    )


@login_required
@role_required(
    can_manage_expense_categories,
    message="You do not have permission to create expense categories.",
)
@require_http_methods(["GET", "POST"])
def expense_category_create(request):
    if request.method == "POST":
        form = ExpenseCategoryForm(request.POST)
        if form.is_valid():
            try:
                category = create_expense_category(
                    actor=request.user,
                    name=form.cleaned_data["name"],
                    code=form.cleaned_data.get("code"),
                    description=form.cleaned_data.get("description", ""),
                )
            except ValidationError as exc:
                if hasattr(exc, "error_dict"):
                    for field, errors in exc.error_dict.items():
                        for error in errors:
                            form.add_error(field if field in form.fields else None, error)
                else:
                    form.add_error(None, exc)
            else:
                messages.success(
                    request, f"Expense category “{category.name}” created."
                )
                return redirect("expense_category_list")
    else:
        form = ExpenseCategoryForm()

    return render(
        request,
        "finance/expense_category_list.html",
        _list_context(
            request,
            form,
            show_create_modal=True,
        ),
        status=400 if request.method == "POST" else 200,
    )


@login_required
@role_required(
    can_manage_expense_categories,
    message="You do not have permission to edit expense categories.",
)
@require_http_methods(["GET", "POST"])
def expense_category_update(request, pk):
    category = get_object_or_404(ExpenseCategory, pk=pk)
    if request.method == "POST":
        form = ExpenseCategoryForm(request.POST, instance=category)
        if form.is_valid():
            try:
                update_expense_category(
                    category,
                    actor=request.user,
                    name=form.cleaned_data["name"],
                    code=form.cleaned_data.get("code"),
                    description=form.cleaned_data.get("description", ""),
                )
            except ValidationError as exc:
                if hasattr(exc, "error_dict"):
                    for field, errors in exc.error_dict.items():
                        for error in errors:
                            form.add_error(field if field in form.fields else None, error)
                else:
                    form.add_error(None, exc)
            else:
                messages.success(
                    request, f"Expense category “{category.name}” updated."
                )
                return redirect("expense_category_list")
    else:
        form = ExpenseCategoryForm(instance=category)

    context = {
        "page_title": "Edit Expense Category",
        "form": form,
        "category": category,
        "is_edit": True,
    }
    context.update(expense_category_permission_flags(request.user))
    return render(
        request,
        "finance/expense_category_form.html",
        context,
        status=400 if request.method == "POST" and form.errors else 200,
    )


@login_required
@role_required(
    can_manage_expense_categories,
    message="You do not have permission to deactivate expense categories.",
)
@require_http_methods(["GET", "POST"])
def expense_category_deactivate(request, pk):
    category = get_object_or_404(ExpenseCategory, pk=pk)
    if request.method == "POST":
        deactivate_expense_category(category, actor=request.user)
        messages.success(
            request,
            f"Expense category “{category.name}” deactivated. History is preserved.",
        )
        return redirect("expense_category_list")
    context = {
        "page_title": "Deactivate Expense Category",
        "category": category,
        "action": "deactivate",
    }
    context.update(expense_category_permission_flags(request.user))
    return render(request, "finance/expense_category_confirm.html", context)


@login_required
@role_required(
    can_manage_expense_categories,
    message="You do not have permission to reactivate expense categories.",
)
@require_http_methods(["GET", "POST"])
def expense_category_reactivate(request, pk):
    category = get_object_or_404(ExpenseCategory, pk=pk)
    if request.method == "POST":
        reactivate_expense_category(category, actor=request.user)
        messages.success(
            request, f"Expense category “{category.name}” reactivated."
        )
        return redirect("expense_category_list")
    context = {
        "page_title": "Reactivate Expense Category",
        "category": category,
        "action": "reactivate",
    }
    context.update(expense_category_permission_flags(request.user))
    return render(request, "finance/expense_category_confirm.html", context)
