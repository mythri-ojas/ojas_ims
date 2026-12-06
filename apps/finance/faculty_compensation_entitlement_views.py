"""Views for faculty compensation entitlements (P019-B2)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.pagination import paginate_queryset
from common.permissions import (
    can_approve_faculty_compensation_entitlements,
    can_cancel_faculty_compensation_entitlements,
    can_decide_faculty_compensation_entitlement,
    can_draft_faculty_compensation_entitlements,
    can_record_faculty_compensation_payouts,
    can_reopen_faculty_compensation_entitlement,
    can_view_faculty_compensation_entitlements,
    faculty_compensation_entitlement_permission_flags,
    role_required,
)

from .faculty_compensation_entitlement_listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    filtered_entitlements,
    filters_querystring,
    has_active_filters,
    parse_entitlement_filters,
)
from .faculty_compensation_entitlements import (
    approve_entitlement,
    cancel_approved_entitlement,
    create_entitlement_draft,
    get_scoped_entitlements,
    reject_entitlement,
    reopen_rejected_entitlement,
    revise_entitlement_draft,
    submit_entitlement,
    withdraw_entitlement,
)
from .faculty_compensation_payouts import (
    has_posted_payouts,
    settlement_summary,
)
from .forms_faculty_compensation_entitlements import FacultyCompensationEntitlementForm
from .models import FacultyCompensationEntitlement


def _apply_form_errors(form, exc: ValidationError):
    if hasattr(exc, "message_dict"):
        for field, msgs in exc.message_dict.items():
            if field in form.fields:
                for msg in msgs:
                    form.add_error(field, msg)
            else:
                form.add_error(None, msgs if isinstance(msgs, str) else "; ".join(msgs))
    else:
        form.add_error(None, exc.messages if hasattr(exc, "messages") else str(exc))


def _summary(user):
    qs = get_scoped_entitlements(user)
    return qs.aggregate(
        total=Count("id"),
        draft=Count(
            "id", filter=Q(approval_status=FacultyCompensationEntitlement.ApprovalStatus.DRAFT)
        ),
        pending=Count(
            "id",
            filter=Q(
                approval_status=FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL
            ),
        ),
        approved=Count(
            "id",
            filter=Q(
                approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
            ),
        ),
        pending_amount=Sum(
            "calculated_amount",
            filter=Q(
                approval_status=FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL
            ),
        ),
        approved_amount=Sum(
            "calculated_amount",
            filter=Q(
                approval_status=FacultyCompensationEntitlement.ApprovalStatus.APPROVED
            ),
        ),
    )


@login_required
@role_required(can_view_faculty_compensation_entitlements)
@require_http_methods(["GET"])
def faculty_compensation_entitlement_list(request):
    filter_form, filters = parse_entitlement_filters(request)
    queryset = filtered_entitlements(request.user, filters)
    page_obj = paginate_queryset(
        request, queryset, per_page=filters.get("page_size") or DEFAULT_PAGE_SIZE
    )
    stats = _summary(request.user)
    list_url = reverse("faculty_compensation_entitlement_list")
    context = {
        "page_title": "Faculty Entitlements",
        "entitlements": page_obj.object_list,
        "page_obj": page_obj,
        "filter_form": filter_form,
        "list_query": filters_querystring(filters),
        "has_active_filters": has_active_filters(filters),
        "page_size_choices": PAGE_SIZE_CHOICES,
        "stats": stats,
        "summary_cards": [
            {
                "label": "Total Entitlements",
                "value": stats["total"] or 0,
                "hint": "Authorized centres",
                "url": list_url,
                "icon": "bi-journal-text",
                "tone": "primary",
            },
            {
                "label": "Drafts",
                "value": stats["draft"] or 0,
                "hint": "Editable",
                "url": f"{list_url}?status=DRAFT",
                "icon": "bi-pencil",
                "tone": "neutral",
            },
            {
                "label": "Pending Approval",
                "value": stats["pending"] or 0,
                "hint": "Submitted obligations",
                "url": f"{list_url}?status=PENDING_APPROVAL",
                "icon": "bi-hourglass-split",
                "tone": "success",
            },
            {
                "label": "Approved",
                "value": stats["approved"] or 0,
                "hint": "Eligible for payout later",
                "url": f"{list_url}?status=APPROVED",
                "icon": "bi-check2-circle",
                "tone": "success",
            },
            {
                "label": "Approved Amount",
                "value": f"₹{stats['approved_amount'] or 0}",
                "hint": "Obligation only — not a payout",
                "url": f"{list_url}?status=APPROVED",
                "icon": "bi-currency-rupee",
                "tone": "neutral",
            },
        ],
        "empty_kind": (
            None
            if page_obj.paginator.count
            else ("search" if has_active_filters(filters) else "empty")
        ),
    }
    context.update(faculty_compensation_entitlement_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_entitlement_list.html", context
    )


@login_required
@role_required(can_draft_faculty_compensation_entitlements)
@require_http_methods(["GET", "POST"])
def faculty_compensation_entitlement_create(request):
    form = FacultyCompensationEntitlementForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            row = create_entitlement_draft(
                actor=request.user,
                agreement=form.cleaned_data["agreement"],
                period_start=form.cleaned_data["period_start"],
                period_end=form.cleaned_data["period_end"],
                batch=form.cleaned_data.get("batch"),
                notes=form.cleaned_data.get("notes") or "",
            )
            messages.success(
                request,
                f"Entitlement draft saved for ₹{row.calculated_amount}. Submit when ready.",
            )
            return redirect("faculty_compensation_entitlement_detail", pk=row.pk)
        except ValidationError as exc:
            _apply_form_errors(form, exc)
    context = {
        "page_title": "Draft Faculty Entitlement",
        "form": form,
        "mode": "create",
    }
    context.update(faculty_compensation_entitlement_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_entitlement_form.html", context
    )


def _scoped_or_404(request, pk):
    return get_object_or_404(get_scoped_entitlements(request.user), pk=pk)


@login_required
@role_required(can_view_faculty_compensation_entitlements)
@require_http_methods(["GET"])
def faculty_compensation_entitlement_detail(request, pk):
    row = _scoped_or_404(request, pk)
    history = row.approval_history.select_related("actor").all()
    payouts = row.payouts.select_related("recorded_by", "reversed_by").all()
    summary = settlement_summary(row)
    can_pay = (
        can_record_faculty_compensation_payouts(request.user)
        and row.approval_status == FacultyCompensationEntitlement.ApprovalStatus.APPROVED
        and summary.get("outstanding") is not None
        and summary["outstanding"] > 0
    )
    context = {
        "page_title": "Faculty Entitlement",
        "entitlement": row,
        "history": history,
        "payouts": payouts,
        "settlement": summary,
        "can_record_payout": can_pay,
        "can_decide_this_entitlement": can_decide_faculty_compensation_entitlement(
            request.user, row
        ),
        "can_reopen_this_entitlement": can_reopen_faculty_compensation_entitlement(
            request.user, row
        ),
        "can_cancel_this_entitlement": (
            can_cancel_faculty_compensation_entitlements(request.user)
            and row.approval_status
            == FacultyCompensationEntitlement.ApprovalStatus.APPROVED
            and not has_posted_payouts(row)
        ),
    }
    context.update(faculty_compensation_entitlement_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_entitlement_detail.html", context
    )


@login_required
@role_required(can_draft_faculty_compensation_entitlements)
@require_http_methods(["GET", "POST"])
def faculty_compensation_entitlement_revise(request, pk):
    row = _scoped_or_404(request, pk)
    if row.approval_status != FacultyCompensationEntitlement.ApprovalStatus.DRAFT:
        messages.error(request, "Only draft entitlements can be revised.")
        return redirect("faculty_compensation_entitlement_detail", pk=row.pk)
    form = FacultyCompensationEntitlementForm(
        request.POST or None, user=request.user, instance=row
    )
    if request.method == "POST" and form.is_valid():
        try:
            revise_entitlement_draft(
                actor=request.user,
                entitlement=row,
                period_start=form.cleaned_data["period_start"],
                period_end=form.cleaned_data["period_end"],
                batch=form.cleaned_data.get("batch"),
                notes=form.cleaned_data.get("notes") or "",
            )
            messages.success(request, "Entitlement draft updated.")
            return redirect("faculty_compensation_entitlement_detail", pk=row.pk)
        except ValidationError as exc:
            _apply_form_errors(form, exc)
    context = {
        "page_title": "Revise Faculty Entitlement",
        "form": form,
        "entitlement": row,
        "mode": "revise",
    }
    context.update(faculty_compensation_entitlement_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_entitlement_form.html", context
    )


@login_required
@role_required(can_draft_faculty_compensation_entitlements)
@require_http_methods(["POST"])
def faculty_compensation_entitlement_submit(request, pk):
    row = _scoped_or_404(request, pk)
    try:
        submit_entitlement(
            actor=request.user,
            entitlement=row,
            reason=request.POST.get("reason", ""),
        )
        messages.success(request, "Entitlement submitted for approval.")
    except ValidationError as exc:
        messages.error(
            request, "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        )
    return redirect("faculty_compensation_entitlement_detail", pk=pk)


@login_required
@role_required(can_draft_faculty_compensation_entitlements)
@require_http_methods(["POST"])
def faculty_compensation_entitlement_withdraw(request, pk):
    row = _scoped_or_404(request, pk)
    try:
        withdraw_entitlement(
            actor=request.user,
            entitlement=row,
            reason=request.POST.get("reason", ""),
        )
        messages.success(request, "Entitlement withdrawn to draft.")
    except ValidationError as exc:
        messages.error(
            request, "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        )
    return redirect("faculty_compensation_entitlement_detail", pk=pk)


@login_required
@role_required(can_approve_faculty_compensation_entitlements)
@require_http_methods(["POST"])
def faculty_compensation_entitlement_approve(request, pk):
    row = _scoped_or_404(request, pk)
    try:
        approve_entitlement(
            actor=request.user,
            entitlement=row,
            reason=request.POST.get("reason", ""),
            idempotency_key=request.POST.get("idempotency_key") or None,
        )
        messages.success(request, "Entitlement approved. Payouts are a later phase.")
    except ValidationError as exc:
        messages.error(
            request, "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        )
    return redirect("faculty_compensation_entitlement_detail", pk=pk)


@login_required
@role_required(can_approve_faculty_compensation_entitlements)
@require_http_methods(["POST"])
def faculty_compensation_entitlement_reject(request, pk):
    row = _scoped_or_404(request, pk)
    try:
        reject_entitlement(
            actor=request.user,
            entitlement=row,
            reason=request.POST.get("reason", ""),
            idempotency_key=request.POST.get("idempotency_key") or None,
        )
        messages.success(request, "Entitlement rejected.")
    except ValidationError as exc:
        messages.error(
            request, "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        )
    return redirect("faculty_compensation_entitlement_detail", pk=pk)


@login_required
@role_required(can_draft_faculty_compensation_entitlements)
@require_http_methods(["POST"])
def faculty_compensation_entitlement_reopen(request, pk):
    row = _scoped_or_404(request, pk)
    try:
        reopen_rejected_entitlement(
            actor=request.user,
            entitlement=row,
            reason=request.POST.get("reason", ""),
        )
        messages.success(request, "Entitlement reopened to draft.")
    except ValidationError as exc:
        messages.error(
            request, "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        )
    return redirect("faculty_compensation_entitlement_detail", pk=pk)


@login_required
@role_required(can_cancel_faculty_compensation_entitlements)
@require_http_methods(["POST"])
def faculty_compensation_entitlement_cancel(request, pk):
    row = _scoped_or_404(request, pk)
    try:
        cancel_approved_entitlement(
            actor=request.user,
            entitlement=row,
            reason=request.POST.get("reason", ""),
        )
        messages.success(request, "Approved entitlement cancelled.")
    except ValidationError as exc:
        messages.error(
            request, "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc)
        )
    return redirect("faculty_compensation_entitlement_detail", pk=pk)
