"""Draft fee schedule configuration views (P017-B2.2)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.admissions.models import Admission
from common.choices import AdmissionStatus
from common.money import format_inr
from common.permissions import (
    admission_permission_flags,
    can_configure_fee_schedules,
    can_resolve_fee_schedule_review,
    can_view_admissions,
    role_required,
)

from .fee_reconciliation import (
    build_reconciliation_summary,
    current_schedule_for_reconciliation,
    temporarily_unattributed_payments_qs,
)
from .fee_schedules import (
    SCHEDULE_ACTIVATION_BLOCKED_REASON,
    activate_fee_schedule,
    assess_schedule_eligibility,
    create_draft_fee_schedule,
    current_draft_schedule,
    draft_is_stale,
    prepare_review_replacement_schedule,
    revise_draft_fee_schedule,
    schedule_display_context,
    schedule_history_qs,
)
from .forms import FeeScheduleHeaderForm, build_installment_formset
from .models import FeeSchedule, FeeScheduleReviewEvent
from .services import admission_financial_summary, quantize_money


def _get_admission(admission_pk):
    return get_object_or_404(
        Admission.objects.select_related("course", "batch", "batch__faculty"),
        pk=admission_pk,
    )


def _installments_from_formset(formset):
    rows = []
    for form in formset:
        if not hasattr(form, "cleaned_data") or not form.cleaned_data:
            continue
        if form.cleaned_data.get("DELETE"):
            continue
        rows.append(
            {
                "sequence": form.cleaned_data["sequence"],
                "amount": form.cleaned_data["amount"],
                "due_date": form.cleaned_data["due_date"],
                "past_due_date_reason": form.cleaned_data.get("past_due_date_reason")
                or "",
                "remarks": form.cleaned_data.get("remarks") or "",
            }
        )
    return rows


def _apply_service_errors(header_form, formset, exc: ValidationError):
    if getattr(exc, "message_dict", None):
        for field, msgs in exc.message_dict.items():
            message = msgs[0] if msgs else "Invalid schedule."
            if field.startswith("installments-"):
                parts = field.split("-")
                if len(parts) >= 3 and parts[1].isdigit():
                    idx = int(parts[1])
                    fname = "-".join(parts[2:])
                    if 0 <= idx < len(formset.forms) and fname in formset.forms[idx].fields:
                        formset.forms[idx].add_error(fname, message)
                        continue
                formset._non_form_errors = formset.error_class(
                    list(formset.non_form_errors()) + [message]
                )
            elif field in header_form.fields:
                header_form.add_error(field, message)
            else:
                header_form.add_error(None, message)
    else:
        header_form.add_error(
            None,
            exc.messages[0] if getattr(exc, "messages", None) else str(exc),
        )


@login_required
@role_required(
    can_configure_fee_schedules,
    message="You do not have permission to configure fee schedules.",
)
@require_http_methods(["GET", "POST"])
def fee_schedule_configure(request, admission_pk):
    admission = _get_admission(admission_pk)
    if not can_view_admissions(request.user):
        messages.error(request, "You do not have permission to access this admission.")
        return redirect("fee_dues_list")

    summary = admission_financial_summary(admission)
    eligibility = assess_schedule_eligibility(admission, summary=summary)
    draft = current_draft_schedule(admission)
    is_revision = draft is not None

    if admission.status != AdmissionStatus.ACTIVE and not is_revision:
        messages.error(
            request,
            "Ordinary schedule configuration is only allowed for active admissions.",
        )
        return redirect("admission_detail", pk=admission.pk)

    if not eligibility["eligible"] and not (is_revision and request.method == "GET"):
        # Allow GET revise view only when still eligible; otherwise block.
        if not eligibility["eligible"]:
            messages.error(request, eligibility["reasons"][0])
            return redirect("admission_detail", pk=admission.pk)

    initial_rows = None
    if draft is not None:
        initial_rows = [
            {
                "sequence": inst.sequence,
                "amount": inst.amount,
                "due_date": inst.due_date,
                "past_due_date_reason": inst.past_due_date_reason,
                "remarks": inst.remarks,
            }
            for inst in draft.installments.all()
        ]

    if request.method == "POST":
        header_form = FeeScheduleHeaderForm(
            request.POST,
            is_revision=is_revision,
        )
        formset = build_installment_formset(request.POST)
        if header_form.is_valid() and formset.is_valid():
            rows = _installments_from_formset(formset)
            try:
                if is_revision:
                    schedule = revise_draft_fee_schedule(
                        admission=admission,
                        user=request.user,
                        installments=rows,
                        revision_reason=header_form.cleaned_data["revision_reason"],
                        expected_previous_version=header_form.cleaned_data.get(
                            "expected_previous_version"
                        ),
                        remarks=header_form.cleaned_data.get("remarks") or "",
                        expected_outstanding=header_form.cleaned_data[
                            "expected_outstanding"
                        ],
                    )
                    messages.success(
                        request,
                        f"Draft schedule version {schedule.version} saved for "
                        f"{admission.admission_number}. This draft is not active.",
                    )
                else:
                    schedule = create_draft_fee_schedule(
                        admission=admission,
                        user=request.user,
                        installments=rows,
                        remarks=header_form.cleaned_data.get("remarks") or "",
                        expected_outstanding=header_form.cleaned_data[
                            "expected_outstanding"
                        ],
                    )
                    messages.success(
                        request,
                        f"Draft schedule version {schedule.version} saved for "
                        f"{admission.admission_number}. This draft is not active.",
                    )
            except ValidationError as exc:
                _apply_service_errors(header_form, formset, exc)
            else:
                return redirect("fee_schedule_detail", admission_pk=admission.pk)
    else:
        header_initial = {
            "expected_outstanding": summary["outstanding"],
            "remarks": draft.remarks if draft else "",
        }
        if draft is not None:
            header_initial["expected_previous_version"] = draft.version
        header_form = FeeScheduleHeaderForm(
            initial=header_initial,
            is_revision=is_revision,
        )
        formset = build_installment_formset(
            initial=initial_rows,
            extra=1 if not initial_rows else 0,
        )
        status = 200

    context = {
        "page_title": (
            f"{'Revise' if is_revision else 'Configure'} Fee Schedule — "
            f"{admission.admission_number}"
        ),
        "admission": admission,
        "summary": summary,
        "header_form": header_form,
        "formset": formset,
        "is_revision": is_revision,
        "draft": draft,
        "format_inr": format_inr,
        "activation_blocked_reason": SCHEDULE_ACTIVATION_BLOCKED_REASON,
        "business_today": timezone.localdate().isoformat(),
    }
    if draft is not None:
        context["draft_unscheduled"] = quantize_money(
            draft.outstanding_baseline_snapshot - draft.total_scheduled_amount
        )
        context["draft_is_stale"] = draft_is_stale(draft, summary=summary)
    context.update(admission_permission_flags(request.user))
    response_status = 200
    if request.method == "POST" and (
        header_form.errors or formset.errors or formset.non_form_errors()
    ):
        response_status = 400
    return render(
        request,
        "finance/fee_schedule_form.html",
        context,
        status=response_status,
    )


@login_required
@role_required(
    can_view_admissions,
    message="You do not have permission to view admissions.",
)
@require_http_methods(["GET"])
def fee_schedule_detail(request, admission_pk):
    admission = _get_admission(admission_pk)
    ctx = schedule_display_context(admission, user=request.user)
    context = {
        "page_title": f"Fee Schedule — {admission.admission_number}",
        "admission": admission,
        "format_inr": format_inr,
        **ctx,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_schedule_detail.html", context)


@login_required
@role_required(
    can_view_admissions,
    message="You do not have permission to view admissions.",
)
@require_http_methods(["GET"])
def fee_schedule_history(request, admission_pk):
    admission = _get_admission(admission_pk)
    schedules = list(schedule_history_qs(admission))
    summary = admission_financial_summary(admission)
    context = {
        "page_title": f"Fee Schedule History — {admission.admission_number}",
        "admission": admission,
        "schedules": schedules,
        "summary": summary,
        "format_inr": format_inr,
        "can_configure": can_configure_fee_schedules(request.user),
        "activation_blocked_reason": SCHEDULE_ACTIVATION_BLOCKED_REASON,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_schedule_history.html", context)


@login_required
@role_required(
    can_configure_fee_schedules,
    message="You do not have permission to configure fee schedules.",
)
@require_POST
def fee_schedule_activate(request, admission_pk, schedule_pk):
    """Always reject activation in B2.2 (fail-closed)."""
    admission = _get_admission(admission_pk)
    schedule = get_object_or_404(
        FeeSchedule.objects.filter(admission_id=admission.pk),
        pk=schedule_pk,
    )
    prior_status = schedule.status
    try:
        activate_fee_schedule(schedule=schedule, user=request.user)
    except ValidationError as exc:
        messages.error(
            request,
            exc.messages[0] if getattr(exc, "messages", None) else str(exc),
        )
    else:
        messages.error(request, SCHEDULE_ACTIVATION_BLOCKED_REASON)
    schedule.refresh_from_db()
    if schedule.status != prior_status:
        # Should never happen; defensive integrity message.
        messages.error(
            request,
            "Unexpected schedule status change detected during blocked activation.",
        )
    return redirect("fee_schedule_detail", admission_pk=admission.pk)


@login_required
@role_required(
    can_resolve_fee_schedule_review,
    message="You do not have permission to manage fee schedule financial reviews.",
)
@require_http_methods(["GET"])
def fee_schedule_review_detail(request, admission_pk):
    """Director/Admin reconciliation workspace for a review-required schedule."""
    admission = _get_admission(admission_pk)
    schedule = current_schedule_for_reconciliation(admission)
    if schedule is None or not schedule.review_required:
        messages.error(request, "No review-required operational schedule was found.")
        return redirect("fee_dues_list")

    recon = build_reconciliation_summary(admission, schedule=schedule)
    events = list(
        FeeScheduleReviewEvent.objects.filter(schedule_id=schedule.pk)
        .select_related(
            "triggered_by",
            "resolved_by",
            "source_payment",
            "source_fee_change_request",
            "replacement_schedule",
        )
        .order_by("triggered_at", "id")
    )
    unattributed = list(
        temporarily_unattributed_payments_qs(admission=admission, schedule=schedule)
    )
    context = {
        "page_title": f"Schedule Review — {admission.admission_number}",
        "admission": admission,
        "schedule": schedule,
        "recon": recon,
        "events": events,
        "unattributed_payments": unattributed,
        "format_inr": format_inr,
        "activation_blocked_reason": SCHEDULE_ACTIVATION_BLOCKED_REASON,
        "activation_ready": False,
        "can_prepare_replacement": True,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_schedule_review_detail.html", context)


@login_required
@role_required(
    can_resolve_fee_schedule_review,
    message="You do not have permission to prepare review replacement schedules.",
)
@require_http_methods(["GET", "POST"])
def fee_schedule_review_prepare(request, admission_pk):
    """Prepare a DRAFT replacement for a review-required schedule (incl. empty)."""
    admission = _get_admission(admission_pk)
    schedule = current_schedule_for_reconciliation(admission)
    if schedule is None or not schedule.review_required:
        messages.error(request, "No review-required operational schedule was found.")
        return redirect("fee_dues_list")

    summary = admission_financial_summary(admission)
    allow_empty = summary["outstanding"] == quantize_money("0.00")
    header_form = FeeScheduleHeaderForm(
        request.POST or None,
        is_revision=True,
        initial={"expected_outstanding": summary["outstanding"]},
    )
    formset = build_installment_formset(
        data=request.POST or None,
        extra=0 if allow_empty else 1,
        min_num=0 if allow_empty else 1,
    )

    if request.method == "POST":
        header_ok = header_form.is_valid()
        formset_ok = formset.is_valid()
        if header_ok and formset_ok:
            rows = _installments_from_formset(formset)
            try:
                prepare_review_replacement_schedule(
                    admission=admission,
                    user=request.user,
                    installments=rows,
                    revision_reason=header_form.cleaned_data.get("revision_reason")
                    or "",
                    remarks=header_form.cleaned_data.get("remarks") or "",
                    expected_outstanding=header_form.cleaned_data.get(
                        "expected_outstanding"
                    ),
                    expected_previous_version=schedule.version,
                )
            except ValidationError as exc:
                _apply_service_errors(header_form, formset, exc)
            else:
                messages.success(
                    request,
                    "Replacement draft prepared. Review remains unresolved until "
                    "authorized activation is available.",
                )
                return redirect("fee_schedule_review_detail", admission_pk=admission.pk)

    context = {
        "page_title": f"Prepare Revised Schedule — {admission.admission_number}",
        "admission": admission,
        "schedule": schedule,
        "summary": summary,
        "header_form": header_form,
        "formset": formset,
        "allow_empty": allow_empty,
        "format_inr": format_inr,
        "is_revision": True,
        "is_review_replacement": True,
        "activation_blocked_reason": SCHEDULE_ACTIVATION_BLOCKED_REASON,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_schedule_form.html", context)
