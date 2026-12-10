"""Views for faculty compensation agreement configuration (P019-B1)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from common.pagination import paginate_queryset
from common.permissions import (
    can_manage_faculty_compensation_agreements,
    can_view_faculty_compensation_agreements,
    faculty_compensation_agreement_permission_flags,
    role_required,
)

from .faculty_compensation_agreements import (
    activate_agreement,
    agreement_summary_stats,
    create_agreement,
    deactivate_agreement,
    get_scoped_agreements,
    revise_agreement,
)
from .faculty_compensation_listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    filtered_agreements,
    filters_querystring,
    has_active_filters,
    parse_agreement_filters,
)
from .forms_faculty_compensation import FacultyCompensationAgreementForm
from .models import FacultyCompensationAgreement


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


def _summary_cards(stats, list_url: str):
    return [
        {
            "key": "total",
            "label": "Total Configurations",
            "value": stats["total"],
            "hint": "Authorized centres only",
            "url": list_url,
            "icon": "bi-sliders",
            "tone": "primary",
        },
        {
            "key": "active",
            "label": "Active Configurations",
            "value": stats["active_count"],
            "hint": "Currently applicable",
            "url": f"{list_url}?status=ACTIVE",
            "icon": "bi-check-circle",
            "tone": "success",
        },
        {
            "key": "fixed",
            "label": "Active Fixed",
            "value": stats["active_fixed"],
            "hint": "Count of FIXED configs — not payable totals",
            "url": f"{list_url}?status=ACTIVE&scheme=FIXED",
            "icon": "bi-currency-rupee",
            "tone": "neutral",
        },
        {
            "key": "percent",
            "label": "Active Percentage",
            "value": stats["active_percent"],
            "hint": "Count of PERCENT configs — rates are not summed",
            "url": f"{list_url}?status=ACTIVE&scheme=PERCENT_COLLECTIONS",
            "icon": "bi-percent",
            "tone": "neutral",
        },
    ]


@login_required
@role_required(can_view_faculty_compensation_agreements)
@require_http_methods(["GET"])
def faculty_compensation_agreement_list(request):
    filter_form, filters = parse_agreement_filters(request)
    queryset = filtered_agreements(request.user, filters)
    page_obj = paginate_queryset(
        request, queryset, per_page=filters.get("page_size") or DEFAULT_PAGE_SIZE
    )
    stats = agreement_summary_stats(request.user)
    list_url = reverse("faculty_compensation_agreement_list")
    context = {
        "page_title": "Faculty Compensation",
        "agreements": page_obj.object_list,
        "page_obj": page_obj,
        "filter_form": filter_form,
        "filters": filters,
        "list_query": filters_querystring(filters),
        "has_active_filters": has_active_filters(filters),
        "result_count": page_obj.paginator.count,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "stats": stats,
        "summary_cards": _summary_cards(stats, list_url),
        "empty_kind": (
            None
            if page_obj.paginator.count
            else ("search" if has_active_filters(filters) else "empty")
        ),
    }
    context.update(faculty_compensation_agreement_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_agreement_list.html", context
    )


@login_required
@role_required(can_manage_faculty_compensation_agreements)
@require_http_methods(["GET", "POST"])
def faculty_compensation_agreement_create(request):
    form = FacultyCompensationAgreementForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            agreement = create_agreement(
                actor=request.user,
                faculty=form.cleaned_data["faculty"],
                centre=form.cleaned_data["centre"],
                course=form.cleaned_data["course"],
                scheme=form.cleaned_data["scheme"],
                fixed_amount=form.cleaned_data.get("fixed_amount"),
                percent_rate=form.cleaned_data.get("percent_rate"),
                effective_from=form.cleaned_data["effective_from"],
                effective_to=form.cleaned_data.get("effective_to"),
                notes=form.cleaned_data.get("notes") or "",
            )
            messages.success(
                request,
                "Compensation configuration saved as draft. Activate when ready.",
            )
            return redirect("faculty_compensation_agreement_detail", pk=agreement.pk)
        except ValidationError as exc:
            _apply_form_errors(form, exc)
    context = {
        "page_title": "Add Compensation Configuration",
        "form": form,
        "mode": "create",
    }
    context.update(faculty_compensation_agreement_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_agreement_form.html", context
    )


def _get_scoped_agreement_or_404(request, pk):
    return get_object_or_404(get_scoped_agreements(request.user), pk=pk)


@login_required
@role_required(can_view_faculty_compensation_agreements)
@require_http_methods(["GET"])
def faculty_compensation_agreement_detail(request, pk):
    agreement = _get_scoped_agreement_or_404(request, pk)
    history = agreement.change_history.select_related("actor").all()
    context = {
        "page_title": "Compensation Configuration",
        "agreement": agreement,
        "history": history,
    }
    context.update(faculty_compensation_agreement_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_agreement_detail.html", context
    )


@login_required
@role_required(can_manage_faculty_compensation_agreements)
@require_http_methods(["GET", "POST"])
def faculty_compensation_agreement_revise(request, pk):
    agreement = _get_scoped_agreement_or_404(request, pk)
    if agreement.status not in (
        FacultyCompensationAgreement.Status.DRAFT,
        FacultyCompensationAgreement.Status.ACTIVE,
    ):
        messages.error(request, "This configuration cannot be revised.")
        return redirect("faculty_compensation_agreement_detail", pk=agreement.pk)
    form = FacultyCompensationAgreementForm(
        request.POST or None, user=request.user, instance=agreement
    )
    if request.method == "POST" and form.is_valid():
        try:
            revise_agreement(
                actor=request.user,
                agreement=agreement,
                scheme=form.cleaned_data["scheme"],
                fixed_amount=form.cleaned_data.get("fixed_amount"),
                percent_rate=form.cleaned_data.get("percent_rate"),
                effective_from=form.cleaned_data["effective_from"],
                effective_to=form.cleaned_data.get("effective_to"),
                notes=form.cleaned_data.get("notes") or "",
                reason=form.cleaned_data.get("reason") or "",
            )
            messages.success(request, "Compensation configuration updated.")
            return redirect("faculty_compensation_agreement_detail", pk=agreement.pk)
        except ValidationError as exc:
            _apply_form_errors(form, exc)
    context = {
        "page_title": "Revise Compensation Configuration",
        "form": form,
        "agreement": agreement,
        "mode": "revise",
    }
    context.update(faculty_compensation_agreement_permission_flags(request.user))
    return render(
        request, "finance/faculty_compensation_agreement_form.html", context
    )


@login_required
@role_required(can_manage_faculty_compensation_agreements)
@require_http_methods(["POST"])
def faculty_compensation_agreement_activate(request, pk):
    agreement = _get_scoped_agreement_or_404(request, pk)
    try:
        activate_agreement(
            actor=request.user,
            agreement=agreement,
            reason=request.POST.get("reason", ""),
        )
        messages.success(request, "Compensation configuration activated.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc))
    return redirect("faculty_compensation_agreement_detail", pk=pk)


@login_required
@role_required(can_manage_faculty_compensation_agreements)
@require_http_methods(["POST"])
def faculty_compensation_agreement_deactivate(request, pk):
    agreement = _get_scoped_agreement_or_404(request, pk)
    try:
        deactivate_agreement(
            actor=request.user,
            agreement=agreement,
            reason=request.POST.get("reason", ""),
        )
        messages.success(request, "Compensation configuration deactivated.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages) if hasattr(exc, "messages") else str(exc))
    return redirect("faculty_compensation_agreement_detail", pk=pk)
