"""Views for faculty compensation payouts (P019-B4)."""

import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.pagination import paginate_queryset
from common.permissions import (
    can_record_faculty_compensation_payouts,
    can_reverse_faculty_compensation_payouts,
    can_view_faculty_compensation_payouts,
    faculty_compensation_payout_permission_flags,
    role_required,
)

from .faculty_compensation_entitlements import get_scoped_entitlements
from .faculty_compensation_payout_listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    filtered_payouts,
    filters_querystring,
    has_active_filters,
    parse_payout_filters,
)
from .faculty_compensation_payouts import (
    get_scoped_payouts,
    outstanding_balance,
    record_faculty_payout,
    reverse_faculty_payout,
    settlement_summary,
    valid_paid_total,
)
from .forms_faculty_compensation_payouts import (
    FacultyCompensationPayoutForm,
    FacultyCompensationPayoutReverseForm,
)
from .models import FacultyCompensationEntitlement, FacultyCompensationPayout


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


def _scoped_entitlement_or_404(request, pk):
    return get_object_or_404(get_scoped_entitlements(request.user), pk=pk)


def _scoped_payout_or_404(request, pk):
    return get_object_or_404(get_scoped_payouts(request.user), pk=pk)


@login_required
@role_required(can_view_faculty_compensation_payouts)
@require_http_methods(["GET"])
def faculty_compensation_payout_list(request):
    filter_form, filters = parse_payout_filters(request)
    queryset = filtered_payouts(request.user, filters)
    page_obj = paginate_queryset(
        request, queryset, per_page=filters.get("page_size") or DEFAULT_PAGE_SIZE
    )
    qs = get_scoped_payouts(request.user)
    stats = qs.aggregate(
        total=Count("id"),
        posted=Count("id", filter=Q(status=FacultyCompensationPayout.Status.POSTED)),
        reversed=Count(
            "id", filter=Q(status=FacultyCompensationPayout.Status.REVERSED)
        ),
        posted_amount=Sum(
            "amount", filter=Q(status=FacultyCompensationPayout.Status.POSTED)
        ),
    )
    list_url = reverse("faculty_compensation_payout_list")
    context = {
        "page_title": "Faculty Payouts",
        "payouts": page_obj.object_list,
        "page_obj": page_obj,
        "filter_form": filter_form,
        "list_query": filters_querystring(filters),
        "has_active_filters": has_active_filters(filters),
        "page_size_choices": PAGE_SIZE_CHOICES,
        "summary_cards": [
            {
                "label": "Total Payouts",
                "value": stats["total"] or 0,
                "hint": "Including reversed",
                "url": list_url,
                "icon": "bi-cash-stack",
                "tone": "primary",
            },
            {
                "label": "Posted",
                "value": stats["posted"] or 0,
                "hint": "Valid settlements",
                "url": f"{list_url}?status=POSTED",
                "icon": "bi-check2-circle",
                "tone": "success",
            },
            {
                "label": "Reversed",
                "value": stats["reversed"] or 0,
                "hint": "Excluded from paid",
                "url": f"{list_url}?status=REVERSED",
                "icon": "bi-arrow-counterclockwise",
                "tone": "neutral",
            },
            {
                "label": "Posted Amount",
                "value": f"₹{stats['posted_amount'] or 0}",
                "hint": "Not an expense payment",
                "url": f"{list_url}?status=POSTED",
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
    context.update(faculty_compensation_payout_permission_flags(request.user))
    return render(request, "finance/faculty_compensation_payout_list.html", context)


@login_required
@role_required(can_view_faculty_compensation_payouts)
@require_http_methods(["GET"])
def faculty_compensation_payout_detail(request, pk):
    row = _scoped_payout_or_404(request, pk)
    summary = settlement_summary(row.entitlement)
    context = {
        "page_title": "Faculty Payout",
        "payout": row,
        "summary": summary,
        "can_reverse_this_payout": (
            can_reverse_faculty_compensation_payouts(request.user)
            and row.status == FacultyCompensationPayout.Status.POSTED
        ),
    }
    context.update(faculty_compensation_payout_permission_flags(request.user))
    return render(request, "finance/faculty_compensation_payout_detail.html", context)


@login_required
@role_required(can_record_faculty_compensation_payouts)
@require_http_methods(["GET", "POST"])
def faculty_compensation_payout_create(request, entitlement_pk):
    entitlement = _scoped_entitlement_or_404(request, entitlement_pk)
    if entitlement.approval_status != FacultyCompensationEntitlement.ApprovalStatus.APPROVED:
        messages.error(request, "Only approved entitlements can receive payouts.")
        return redirect("faculty_compensation_entitlement_detail", pk=entitlement.pk)
    outstanding = outstanding_balance(entitlement)
    if outstanding is not None and outstanding <= 0:
        messages.error(request, "This entitlement is already fully settled.")
        return redirect("faculty_compensation_entitlement_detail", pk=entitlement.pk)

    from .faculty_compensation_agreements import business_today

    initial = {
        "payment_date": business_today(),
        "idempotency_key": uuid.uuid4().hex,
    }
    form = FacultyCompensationPayoutForm(
        request.POST or None,
        initial=None if request.method == "POST" else initial,
    )
    if request.method == "POST" and form.is_valid():
        try:
            payout = record_faculty_payout(
                actor=request.user,
                entitlement=entitlement,
                amount=form.cleaned_data["amount"],
                mode=form.cleaned_data["mode"],
                payment_date=form.cleaned_data["payment_date"],
                transaction_reference=form.cleaned_data.get("transaction_reference") or "",
                remarks=form.cleaned_data.get("remarks") or "",
                backdate_reason=form.cleaned_data.get("backdate_reason") or "",
                idempotency_key=form.cleaned_data.get("idempotency_key") or None,
            )
            messages.success(
                request,
                f"Payout {payout.payout_number} recorded for ₹{payout.amount}.",
            )
            return redirect("faculty_compensation_payout_detail", pk=payout.pk)
        except ValidationError as exc:
            _apply_form_errors(form, exc)
    summary = settlement_summary(entitlement)
    context = {
        "page_title": "Record Faculty Payout",
        "form": form,
        "entitlement": entitlement,
        "summary": summary,
        "valid_paid": valid_paid_total(entitlement),
        "outstanding": outstanding,
    }
    context.update(faculty_compensation_payout_permission_flags(request.user))
    return render(request, "finance/faculty_compensation_payout_form.html", context)


@login_required
@role_required(can_reverse_faculty_compensation_payouts)
@require_http_methods(["GET", "POST"])
def faculty_compensation_payout_reverse(request, pk):
    payout = _scoped_payout_or_404(request, pk)
    if payout.status != FacultyCompensationPayout.Status.POSTED:
        messages.error(request, "Only posted payouts can be reversed.")
        return redirect("faculty_compensation_payout_detail", pk=payout.pk)
    form = FacultyCompensationPayoutReverseForm(request.POST or None)
    summary = settlement_summary(payout.entitlement)
    expected_outstanding = None
    if summary["outstanding"] is not None:
        expected_outstanding = summary["outstanding"] + payout.amount
    if request.method == "POST" and form.is_valid():
        try:
            reverse_faculty_payout(
                actor=request.user,
                payout=payout,
                reason=form.cleaned_data["reason"],
            )
            messages.success(
                request,
                f"Payout {payout.payout_number} reversed. This does not recover cash automatically.",
            )
            return redirect("faculty_compensation_payout_detail", pk=payout.pk)
        except ValidationError as exc:
            _apply_form_errors(form, exc)
    context = {
        "page_title": "Reverse Faculty Payout",
        "form": form,
        "payout": payout,
        "summary": summary,
        "expected_outstanding": expected_outstanding,
    }
    context.update(faculty_compensation_payout_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_payout_reverse.html", context
    )
