"""Expense workspace views (P018-B2)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.pagination import paginate_queryset
from common.permissions import (
    can_access_expense,
    can_approve_expenses,
    can_cancel_expense,
    can_create_expenses,
    can_decide_expense,
    can_edit_expense_draft,
    can_reopen_rejected_expense,
    can_submit_expenses,
    can_view_expenses,
    can_withdraw_expense,
    expense_permission_flags,
    role_required,
)

from .expense_listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    filtered_expenses,
    filters_querystring,
    has_active_filters,
    parse_expense_filters,
)
from .expense_approvals import (
    approve_expense,
    cancel_approved_expense,
    expense_approval_summary_stats,
    get_pending_approvals,
    reject_expense,
    reopen_rejected_expense,
    withdraw_expense,
)
from .expenses import (
    add_expense_attachment,
    create_expense_draft,
    expense_summary_stats,
    get_scoped_expenses,
    soft_remove_attachment,
    submit_expense,
    update_expense_draft,
)
from .forms_expenses import (
    ExpenseAttachmentForm,
    ExpenseDecisionForm,
    ExpenseDraftForm,
    ExpenseReasonForm,
)
from .models import Expense, ExpenseAttachment


def _expense_instance_to_initial(expense: Expense) -> dict:
    return {
        "centre": expense.centre_id,
        "category": expense.category_id,
        "title": expense.title,
        "description": expense.description,
        "expense_date": expense.expense_date,
        "due_date": expense.due_date,
        "vendor_name": expense.vendor_name,
        "vendor_contact": expense.vendor_contact,
        "vendor_phone": expense.vendor_phone,
        "vendor_email": expense.vendor_email,
        "amount": expense.amount,
        "supplier_gstin": expense.supplier_gstin,
        "invoice_number": expense.invoice_number,
        "invoice_date": expense.invoice_date,
        "taxable_amount": expense.taxable_amount,
        "cgst_amount": expense.cgst_amount,
        "sgst_amount": expense.sgst_amount,
        "igst_amount": expense.igst_amount,
        "other_charges": expense.other_charges,
        "invoice_total": expense.invoice_total,
        "documents_available": expense.documents_available,
        "missing_document_reason": expense.missing_document_reason,
        "backdated_reason": expense.backdated_reason,
        "funding_classification": expense.funding_classification,
        "is_capital": expense.is_capital,
        "incurred_by": expense.incurred_by_id,
    }


def _list_context(request):
    filter_form, filters = parse_expense_filters(request)
    queryset = filtered_expenses(request.user, filters)
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    stats = expense_summary_stats(request.user)
    approval_stats = expense_approval_summary_stats(request.user)
    list_url = reverse("expense_list")
    pending_url = reverse("expense_pending_list")
    context = {
        "page_title": "Expenses",
        "expenses": page_obj.object_list,
        "page_obj": page_obj,
        "filter_form": filter_form,
        "filters": filters,
        "list_query": filters_querystring(filters),
        "has_active_filters": has_active_filters(filters),
        "result_count": page_obj.paginator.count,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "stats": stats,
        "approval_stats": approval_stats,
        "pending_approvals_url": pending_url,
        "summary_cards": [
            {
                "key": "total",
                "label": "Total expenses",
                "value": stats["total"] or 0,
                "hint": "In your centres",
                "url": list_url,
                "icon": "bi-receipt",
                "tone": "primary",
            },
            {
                "key": "draft",
                "label": "Drafts",
                "value": stats["draft_count"] or 0,
                "hint": "Not yet submitted",
                "url": f"{list_url}?status=DRAFT",
                "icon": "bi-pencil-square",
                "tone": "neutral",
            },
            {
                "key": "pending",
                "label": "Pending approval",
                "value": stats["pending_count"] or 0,
                "hint": "Awaiting approval",
                "url": f"{list_url}?status=PENDING_APPROVAL",
                "icon": "bi-hourglass-split",
                "tone": "warning",
            },
            {
                "key": "pending_amount",
                "label": "Pending amount",
                "value": approval_stats["pending_amount"],
                "hint": "Submitted, not approved",
                "url": pending_url,
                "icon": "bi-currency-rupee",
                "tone": "warning",
                "money": True,
            },
            {
                "key": "approved",
                "label": "Approved",
                "value": approval_stats["approved_count"] or 0,
                "hint": "Awaiting payment (B4)",
                "url": f"{list_url}?status=APPROVED",
                "icon": "bi-check-circle",
                "tone": "success",
            },
            {
                "key": "rejected",
                "label": "Rejected",
                "value": approval_stats["rejected_count"] or 0,
                "hint": "May reopen to draft",
                "url": f"{list_url}?status=REJECTED",
                "icon": "bi-x-circle",
                "tone": "danger",
            },
        ],
    }
    context.update(expense_permission_flags(request.user))
    return context


@login_required
@role_required(can_view_expenses, message="You do not have permission to view expenses.")
def expense_list(request):
    return render(request, "finance/expense_list.html", _list_context(request))


@login_required
@role_required(
    can_approve_expenses,
    message="You do not have permission to view pending expense approvals.",
)
def expense_pending_list(request):
    queryset = get_pending_approvals(request.user)
    page_size = DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    approval_stats = expense_approval_summary_stats(request.user)
    context = {
        "page_title": "Pending expense approvals",
        "expenses": page_obj.object_list,
        "page_obj": page_obj,
        "result_count": page_obj.paginator.count,
        "approval_stats": approval_stats,
    }
    context.update(expense_permission_flags(request.user))
    return render(request, "finance/expense_pending_list.html", context)


@login_required
@role_required(can_create_expenses, message="You do not have permission to create expenses.")
@require_http_methods(["GET", "POST"])
def expense_create(request):
    if request.method == "POST":
        form = ExpenseDraftForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                centre, category, data = form.service_payload()
                expense = create_expense_draft(
                    actor=request.user, centre=centre, category=category, **data
                )
                messages.success(request, "Expense draft saved.")
                return redirect("expense_detail", pk=expense.pk)
            except ValidationError as exc:
                if hasattr(exc, "message_dict"):
                    form.add_error(None, exc)
                else:
                    form.add_error(None, exc.messages if hasattr(exc, "messages") else str(exc))
    else:
        form = ExpenseDraftForm(user=request.user)
    context = {
        "page_title": "New expense",
        "form": form,
        "is_edit": False,
        "expense": None,
    }
    context.update(expense_permission_flags(request.user))
    return render(request, "finance/expense_form.html", context)


@login_required
@role_required(can_view_expenses, message="You do not have permission to view expenses.")
def expense_detail(request, pk):
    expense = get_object_or_404(
        get_scoped_expenses(request.user).prefetch_related("approval_history"),
        pk=pk,
    )
    attachment_form = ExpenseAttachmentForm()
    history = expense.approval_history.select_related("actor").order_by("acted_at", "id")
    context = {
        "page_title": expense.title,
        "expense": expense,
        "attachments": expense.attachments.filter(is_active=True),
        "attachment_form": attachment_form,
        "approval_history": history,
        "decision_form": ExpenseDecisionForm(),
        "reason_form": ExpenseReasonForm(),
        "can_edit": can_edit_expense_draft(request.user, expense),
        "can_submit": can_submit_expenses(request.user)
        and expense.approval_status == Expense.ApprovalStatus.DRAFT
        and can_edit_expense_draft(request.user, expense),
        "can_approve": can_decide_expense(request.user, expense),
        "can_reject": can_decide_expense(request.user, expense),
        "can_withdraw": can_withdraw_expense(request.user, expense),
        "can_reopen": can_reopen_rejected_expense(request.user, expense),
        "can_cancel": can_cancel_expense(request.user, expense),
    }
    context.update(expense_permission_flags(request.user))
    return render(request, "finance/expense_detail.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def expense_edit(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if not can_edit_expense_draft(request.user, expense):
        messages.error(request, "You cannot edit this expense.")
        raise PermissionDenied("You cannot edit this expense.")
    if request.method == "POST":
        form = ExpenseDraftForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                centre, category, data = form.service_payload()
                update_expense_draft(
                    actor=request.user,
                    expense=expense,
                    centre=centre,
                    category=category,
                    **data,
                )
                messages.success(request, "Draft updated.")
                return redirect("expense_detail", pk=expense.pk)
            except ValidationError as exc:
                if hasattr(exc, "error_dict"):
                    for field, errs in exc.error_dict.items():
                        if field in form.fields:
                            for err in errs:
                                form.add_error(field, err)
                        else:
                            form.add_error(None, errs)
                elif hasattr(exc, "message_dict"):
                    for field, errs in exc.message_dict.items():
                        if field in form.fields:
                            for err in errs:
                                form.add_error(field, err)
                        else:
                            form.add_error(None, errs)
                else:
                    form.add_error(None, exc)
    else:
        form = ExpenseDraftForm(initial=_expense_instance_to_initial(expense), user=request.user)
    context = {
        "page_title": f"Edit — {expense.title}",
        "form": form,
        "is_edit": True,
        "expense": expense,
    }
    context.update(expense_permission_flags(request.user))
    return render(request, "finance/expense_form.html", context)


@login_required
@require_http_methods(["POST"])
def expense_submit(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if not can_submit_expenses(request.user) or not can_access_expense(request.user, expense):
        messages.error(request, "You cannot submit this expense.")
        raise PermissionDenied("You cannot submit this expense.")
    try:
        submit_expense(actor=request.user, expense=expense)
        messages.success(request, "Expense submitted for approval.")
    except ValidationError as exc:
        if hasattr(exc, "message_dict"):
            for msgs in exc.message_dict.values():
                for msg in msgs:
                    messages.error(request, msg)
        else:
            messages.error(request, str(exc))
    return redirect("expense_detail", pk=pk)


@login_required
@require_http_methods(["POST"])
def expense_attachment_upload(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if not can_edit_expense_draft(request.user, expense):
        messages.error(request, "You cannot upload attachments for this expense.")
        raise PermissionDenied("You cannot upload attachments for this expense.")
    form = ExpenseAttachmentForm(request.POST, request.FILES)
    if form.is_valid():
        try:
            add_expense_attachment(
                actor=request.user,
                expense=expense,
                upload=form.cleaned_data["file"],
                document_type=form.cleaned_data["document_type"],
            )
            messages.success(request, "Attachment uploaded.")
        except ValidationError as exc:
            if hasattr(exc, "message_dict"):
                for msgs in exc.message_dict.values():
                    for msg in msgs:
                        messages.error(request, msg)
            else:
                messages.error(request, str(exc))
    else:
        messages.error(request, "Invalid attachment upload.")
    return redirect("expense_detail", pk=pk)


@login_required
def expense_attachment_download(request, pk, attachment_id):
    expense = get_object_or_404(get_scoped_expenses(request.user), pk=pk)
    attachment = get_object_or_404(
        ExpenseAttachment,
        pk=attachment_id,
        expense_id=expense.pk,
        is_active=True,
    )
    if not attachment.file:
        raise Http404
    return FileResponse(
        attachment.file.open("rb"),
        as_attachment=True,
        filename=attachment.original_filename,
        content_type=attachment.content_type,
    )


@login_required
@require_http_methods(["POST"])
def expense_attachment_remove(request, pk, attachment_id):
    expense = get_object_or_404(Expense, pk=pk)
    attachment = get_object_or_404(ExpenseAttachment, pk=attachment_id, expense_id=expense.pk)
    if not can_edit_expense_draft(request.user, expense):
        messages.error(request, "You cannot remove attachments from this expense.")
        raise PermissionDenied("You cannot remove attachments from this expense.")
    try:
        soft_remove_attachment(actor=request.user, attachment=attachment)
        messages.success(request, "Attachment removed.")
    except ValidationError as exc:
        messages.error(request, str(exc))
    return redirect("expense_detail", pk=pk)


def _validation_messages(request, exc: ValidationError):
    if hasattr(exc, "message_dict"):
        for msgs in exc.message_dict.values():
            for msg in msgs:
                messages.error(request, msg)
    elif hasattr(exc, "messages"):
        for msg in exc.messages:
            messages.error(request, msg)
    else:
        messages.error(request, str(exc))


@login_required
@require_http_methods(["POST"])
def expense_approve(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if not can_decide_expense(request.user, expense):
        messages.error(request, "You cannot approve this expense.")
        raise PermissionDenied("You cannot approve this expense.")
    form = ExpenseDecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Could not approve: check the form.")
        return redirect("expense_detail", pk=pk)
    try:
        idempotency_key = (request.POST.get("idempotency_key") or "").strip() or None
        approve_expense(
            actor=request.user,
            expense=expense,
            remarks=form.cleaned_data.get("remarks") or "",
            idempotency_key=idempotency_key,
        )
        messages.success(request, "Expense approved.")
    except ValidationError as exc:
        _validation_messages(request, exc)
    return redirect("expense_detail", pk=pk)


@login_required
@require_http_methods(["POST"])
def expense_reject(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if not can_decide_expense(request.user, expense):
        messages.error(request, "You cannot reject this expense.")
        raise PermissionDenied("You cannot reject this expense.")
    form = ExpenseReasonForm(request.POST)
    if not form.is_valid():
        messages.error(request, "A rejection reason is required.")
        return redirect("expense_detail", pk=pk)
    try:
        idempotency_key = (request.POST.get("idempotency_key") or "").strip() or None
        reject_expense(
            actor=request.user,
            expense=expense,
            reason=form.cleaned_data["reason"],
            idempotency_key=idempotency_key,
        )
        messages.success(request, "Expense rejected.")
    except ValidationError as exc:
        _validation_messages(request, exc)
    return redirect("expense_detail", pk=pk)


@login_required
@require_http_methods(["POST"])
def expense_withdraw(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if not can_withdraw_expense(request.user, expense):
        messages.error(request, "You cannot withdraw this expense.")
        raise PermissionDenied("You cannot withdraw this expense.")
    form = ExpenseReasonForm(request.POST)
    if not form.is_valid():
        messages.error(request, "A withdrawal reason is required.")
        return redirect("expense_detail", pk=pk)
    try:
        withdraw_expense(
            actor=request.user,
            expense=expense,
            reason=form.cleaned_data["reason"],
        )
        messages.success(request, "Expense withdrawn to draft.")
    except ValidationError as exc:
        _validation_messages(request, exc)
    return redirect("expense_detail", pk=pk)


@login_required
@require_http_methods(["POST"])
def expense_reopen(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if not can_reopen_rejected_expense(request.user, expense):
        messages.error(request, "You cannot reopen this expense.")
        raise PermissionDenied("You cannot reopen this expense.")
    form = ExpenseReasonForm(request.POST, require_reason=False)
    if form.is_valid():
        reason = form.cleaned_data.get("reason") or ""
    else:
        reason = ""
    try:
        reopen_rejected_expense(
            actor=request.user,
            expense=expense,
            reason=reason,
        )
        messages.success(request, "Expense reopened to draft.")
    except ValidationError as exc:
        _validation_messages(request, exc)
    return redirect("expense_detail", pk=pk)


@login_required
@require_http_methods(["POST"])
def expense_cancel(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if not can_cancel_expense(request.user, expense):
        messages.error(request, "You cannot cancel this expense.")
        raise PermissionDenied("You cannot cancel this expense.")
    form = ExpenseReasonForm(request.POST)
    if not form.is_valid():
        messages.error(request, "A cancellation reason is required.")
        return redirect("expense_detail", pk=pk)
    try:
        cancel_approved_expense(
            actor=request.user,
            expense=expense,
            reason=form.cleaned_data["reason"],
        )
        messages.success(request, "Approved expense cancelled.")
    except ValidationError as exc:
        _validation_messages(request, exc)
    return redirect("expense_detail", pk=pk)
