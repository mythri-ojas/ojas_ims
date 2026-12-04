"""Fee follow-up create, detail, reassignment, metadata, and interactions (P017-B3.2/B3.3)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.admissions.models import Admission
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpPaymentPromiseLifecycle,
    FeeFollowUpStatus,
)
from common.money import format_inr
from common.permissions import (
    admission_permission_flags,
    can_assign_fee_followup,
    can_create_fee_followup,
    can_decide_fee_followup_closure,
    can_record_fee_followup_interaction,
    can_request_fee_followup_closure,
    can_update_assigned_fee_followup,
    can_view_admissions,
    can_view_fee_followups,
    role_required,
)

from .fee_followup_interactions import (
    cancel_payment_promise,
    get_current_payment_promise,
    promise_summary_for_display,
    record_fee_followup_interaction,
    record_interaction_correction,
)
from .fee_followups import (
    create_fee_followup,
    detect_inactive_followup_owner,
    get_authorized_followups,
    latest_assignment_history_id,
    latest_change_event_id,
    open_follow_up_for_admission,
    reassign_fee_followup,
    update_fee_followup,
    validate_followup_admission,
)
from .forms import (
    FeeFollowUpCreateForm,
    FeeFollowUpInteractionCorrectionForm,
    FeeFollowUpInteractionForm,
    FeeFollowUpReassignForm,
    FeeFollowUpUpdateForm,
    PaymentPromiseCancellationForm,
)
from .models import FeeFollowUpInteraction
from .services import admission_financial_summary, quantize_money


def _get_admission(admission_pk):
    return get_object_or_404(
        Admission.objects.select_related("course", "batch"),
        pk=admission_pk,
    )


def _get_follow_up_for_user(user, pk):
    return get_object_or_404(get_authorized_followups(user), pk=pk)


def _apply_validation_error(form, exc: ValidationError):
    if getattr(exc, "message_dict", None):
        for field, msgs in exc.message_dict.items():
            message = msgs[0] if msgs else "Invalid follow-up."
            if field in form.fields:
                form.add_error(field, message)
            else:
                form.add_error(None, message)
    else:
        form.add_error(
            None,
            exc.messages[0] if getattr(exc, "messages", None) else str(exc),
        )


def _follow_up_context(follow_up, *, user):
    admission = follow_up.admission
    summary = admission_financial_summary(admission)
    inactive_owner = detect_inactive_followup_owner(follow_up)
    outstanding_zero = summary["outstanding"] <= quantize_money("0.00")
    can_interact = (
        can_record_fee_followup_interaction(user, follow_up=follow_up)
        and follow_up.status == FeeFollowUpStatus.OPEN
    )
    current_promise = get_current_payment_promise(follow_up)
    current_promise_summary = promise_summary_for_display(
        current_promise, outstanding=summary["outstanding"]
    )
    historical_promises = [
        p
        for p in follow_up.payment_promises.all()
        if p.lifecycle_status != FeeFollowUpPaymentPromiseLifecycle.CURRENT
    ]
    pending_closure_request = (
        follow_up.closure_requests.filter(status=FeeFollowUpClosureRequestStatus.PENDING)
        .select_related("requested_by")
        .first()
    )
    closure_request_history = list(
        follow_up.closure_requests.select_related(
            "requested_by", "decided_by", "withdrawn_by"
        ).order_by("-requested_at", "-id")
    )
    is_open = follow_up.status == FeeFollowUpStatus.OPEN
    can_request_closure = (
        is_open
        and pending_closure_request is None
        and can_request_fee_followup_closure(user, follow_up=follow_up)
    )
    can_decide_closure = (
        is_open
        and pending_closure_request is not None
        and can_decide_fee_followup_closure(user)
        and pending_closure_request.requested_by_id != getattr(user, "pk", None)
    )
    can_withdraw_pending = bool(
        pending_closure_request
        and pending_closure_request.requested_by_id == getattr(user, "pk", None)
        and can_request_fee_followup_closure(user, follow_up=follow_up)
    )
    can_create_after_close = (
        follow_up.status == FeeFollowUpStatus.CLOSED
        and summary["outstanding"] > quantize_money("0.00")
        and can_create_fee_followup(user)
        and open_follow_up_for_admission(admission) is None
    )
    return {
        "follow_up": follow_up,
        "admission": admission,
        "summary": summary,
        "format_inr": format_inr,
        "inactive_owner": inactive_owner,
        "show_zero_outstanding_open_notice": (
            follow_up.status == FeeFollowUpStatus.OPEN and outstanding_zero
        ),
        "can_reassign": (
            can_assign_fee_followup(user)
            and follow_up.status == FeeFollowUpStatus.OPEN
        ),
        "can_update": (
            can_update_assigned_fee_followup(user, follow_up=follow_up)
            and follow_up.status == FeeFollowUpStatus.OPEN
        ),
        "can_record_interaction": can_interact,
        "can_manage_promise": can_interact,
        "current_promise": current_promise,
        "current_promise_summary": current_promise_summary,
        "historical_promises": historical_promises,
        "interactions": list(follow_up.interactions.all()),
        "assignment_history": list(follow_up.assignment_history.all()),
        "change_events": list(follow_up.change_events.all()),
        "pending_closure_request": pending_closure_request,
        "closure_request_history": closure_request_history,
        "can_request_closure": can_request_closure,
        "can_decide_closure": can_decide_closure,
        "can_withdraw_pending": can_withdraw_pending,
        "can_create_after_close": can_create_after_close,
    }


@login_required
@role_required(
    can_create_fee_followup,
    message="You do not have permission to create fee follow-ups.",
)
@require_http_methods(["GET", "POST"])
def fee_followup_create(request, admission_pk):
    admission = _get_admission(admission_pk)
    if not can_view_admissions(request.user):
        messages.error(request, "You do not have permission to access this admission.")
        return redirect("fee_dues_list")

    management_assign = can_assign_fee_followup(request.user)
    summary = admission_financial_summary(admission)

    if request.method == "GET":
        try:
            validate_followup_admission(admission, actor=request.user)
        except ValidationError as exc:
            messages.error(
                request,
                exc.messages[0] if getattr(exc, "messages", None) else str(exc),
            )
            return redirect("fee_dues_list")

    if request.method == "POST":
        form = FeeFollowUpCreateForm(
            request.POST,
            actor=request.user,
            admission=admission,
            management_assign=management_assign,
        )
        if form.is_valid():
            assigned_to = form.resolved_assigned_to()
            try:
                follow_up = create_fee_followup(
                    admission=admission,
                    actor=request.user,
                    assigned_to=assigned_to,
                    priority=form.cleaned_data["priority"],
                    next_follow_up_date=form.cleaned_data["next_follow_up_date"],
                    past_date_reason=form.cleaned_data.get("past_date_reason") or "",
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(
                    request,
                    f"Fee follow-up {follow_up.follow_up_number} created.",
                )
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpCreateForm(
            actor=request.user,
            admission=admission,
            management_assign=management_assign,
        )

    context = {
        "page_title": f"Create Fee Follow-up — {admission.admission_number}",
        "admission": admission,
        "form": form,
        "summary": summary,
        "management_assign": management_assign,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_form.html", context)


@login_required
@role_required(
    can_view_fee_followups,
    message="You do not have permission to view fee follow-ups.",
)
@require_http_methods(["GET"])
def fee_followup_detail(request, pk):
    follow_up = get_object_or_404(
        get_authorized_followups(request.user).select_related(
            "closed_by",
            "closure_financial_actor",
            "approved_closure_request",
        ),
        pk=pk,
    )
    context = _follow_up_context(follow_up, user=request.user)
    context["page_title"] = follow_up.follow_up_number
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_detail.html", context)


@login_required
@role_required(
    can_assign_fee_followup,
    message="You do not have permission to reassign fee follow-ups.",
)
@require_http_methods(["GET", "POST"])
def fee_followup_reassign(request, pk):
    follow_up = _get_follow_up_for_user(request.user, pk)
    if follow_up.status != FeeFollowUpStatus.OPEN:
        messages.error(request, "Only open follow-ups can be reassigned.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    summary = admission_financial_summary(follow_up.admission)

    if request.method == "POST":
        form = FeeFollowUpReassignForm(request.POST, follow_up=follow_up)
        if form.is_valid():
            try:
                reassign_fee_followup(
                    follow_up=follow_up,
                    actor=request.user,
                    new_owner=form.cleaned_data["assigned_to"],
                    reason=form.cleaned_data["reason"],
                    expected_assignment_history_id=form.cleaned_data.get(
                        "expected_assignment_history_id"
                    ),
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Follow-up reassigned.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpReassignForm(follow_up=follow_up)

    context = {
        "page_title": f"Reassign — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
        "inactive_owner": detect_inactive_followup_owner(follow_up),
        "latest_assignment_history_id": latest_assignment_history_id(follow_up),
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_reassign.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_update(request, pk):
    if not can_view_fee_followups(request.user):
        messages.error(request, "You do not have permission to view fee follow-ups.")
        raise PermissionDenied

    follow_up = _get_follow_up_for_user(request.user, pk)
    if not can_update_assigned_fee_followup(request.user, follow_up=follow_up):
        messages.error(request, "You do not have permission to update this follow-up.")
        raise PermissionDenied

    if follow_up.status != FeeFollowUpStatus.OPEN:
        messages.error(request, "Closed follow-ups cannot be updated.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    summary = admission_financial_summary(follow_up.admission)

    if request.method == "POST":
        form = FeeFollowUpUpdateForm(request.POST, follow_up=follow_up)
        if form.is_valid():
            try:
                update_fee_followup(
                    follow_up=follow_up,
                    actor=request.user,
                    priority=form.cleaned_data["priority"],
                    next_follow_up_date=form.cleaned_data["next_follow_up_date"],
                    past_date_reason=form.cleaned_data.get("past_date_reason") or "",
                    expected_change_event_id=form.cleaned_data.get(
                        "expected_change_event_id"
                    ),
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Follow-up details updated.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpUpdateForm(follow_up=follow_up)

    context = {
        "page_title": f"Update — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
        "latest_change_event_id": latest_change_event_id(follow_up),
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_update.html", context)

@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_record_interaction(request, pk):
    if not can_view_fee_followups(request.user):
        raise PermissionDenied("You do not have permission to view fee follow-ups.")

    follow_up = _get_follow_up_for_user(request.user, pk)
    if not can_record_fee_followup_interaction(request.user, follow_up=follow_up):
        raise PermissionDenied(
            "You do not have permission to record interactions on this follow-up."
        )
    if follow_up.status != FeeFollowUpStatus.OPEN:
        messages.error(request, "Interactions can only be recorded on open follow-ups.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    summary = admission_financial_summary(follow_up.admission)
    current_promise = get_current_payment_promise(follow_up)
    current_promise_summary = promise_summary_for_display(
        current_promise, outstanding=summary["outstanding"]
    )

    if request.method == "POST":
        form = FeeFollowUpInteractionForm(request.POST, follow_up=follow_up)
        if form.is_valid():
            try:
                record_fee_followup_interaction(
                    follow_up=follow_up,
                    actor=request.user,
                    contact_method=form.cleaned_data["contact_method"],
                    outcome=form.cleaned_data["outcome"],
                    remarks=form.cleaned_data["remarks"],
                    next_follow_up_date=form.cleaned_data["next_follow_up_date"],
                    past_next_date_reason=form.cleaned_data.get("past_next_date_reason")
                    or "",
                    promised_payment_date=form.cleaned_data.get("promised_payment_date"),
                    promised_payment_amount=form.cleaned_data.get(
                        "promised_payment_amount"
                    ),
                    past_promised_date_reason=form.cleaned_data.get(
                        "past_promised_date_reason"
                    )
                    or "",
                    replace_current_promise=bool(
                        form.cleaned_data.get("replace_current_promise")
                    ),
                    expected_current_promise_id=form.cleaned_data.get(
                        "expected_current_promise_id"
                    ),
                    expected_assignment_history_id=form.cleaned_data.get(
                        "expected_assignment_history_id"
                    ),
                    expected_change_event_id=form.cleaned_data.get(
                        "expected_change_event_id"
                    ),
                    expected_latest_interaction_id=form.cleaned_data.get(
                        "expected_latest_interaction_id"
                    ),
                    idempotency_key=form.cleaned_data.get("idempotency_key") or None,
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Interaction recorded.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpInteractionForm(follow_up=follow_up)

    context = {
        "page_title": f"Record interaction — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
        "current_promise": current_promise,
        "current_promise_summary": current_promise_summary,
        "has_current_promise": current_promise is not None,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_interaction_form.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_cancel_promise(request, pk):
    if not can_view_fee_followups(request.user):
        raise PermissionDenied("You do not have permission to view fee follow-ups.")

    follow_up = _get_follow_up_for_user(request.user, pk)
    if not can_record_fee_followup_interaction(request.user, follow_up=follow_up):
        raise PermissionDenied(
            "You do not have permission to cancel promises on this follow-up."
        )
    if follow_up.status != FeeFollowUpStatus.OPEN:
        messages.error(request, "Promises can only be cancelled on open follow-ups.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    current_promise = get_current_payment_promise(follow_up)
    if current_promise is None:
        messages.error(request, "There is no current payment promise to cancel.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    summary = admission_financial_summary(follow_up.admission)
    current_promise_summary = promise_summary_for_display(
        current_promise, outstanding=summary["outstanding"]
    )

    if request.method == "POST":
        form = PaymentPromiseCancellationForm(
            request.POST, follow_up=follow_up, current_promise=current_promise
        )
        if form.is_valid():
            try:
                cancel_payment_promise(
                    follow_up=follow_up,
                    actor=request.user,
                    reason=form.cleaned_data["reason"],
                    expected_current_promise_id=form.cleaned_data[
                        "expected_current_promise_id"
                    ],
                    expected_assignment_history_id=form.cleaned_data.get(
                        "expected_assignment_history_id"
                    ),
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Payment promise cancelled.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = PaymentPromiseCancellationForm(
            follow_up=follow_up, current_promise=current_promise
        )

    context = {
        "page_title": f"Cancel promise — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
        "current_promise": current_promise,
        "current_promise_summary": current_promise_summary,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_cancel_promise.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_correct_interaction(request, pk, interaction_id):
    if not can_view_fee_followups(request.user):
        raise PermissionDenied("You do not have permission to view fee follow-ups.")

    follow_up = _get_follow_up_for_user(request.user, pk)
    if not can_record_fee_followup_interaction(request.user, follow_up=follow_up):
        raise PermissionDenied(
            "You do not have permission to correct interactions on this follow-up."
        )
    interaction = get_object_or_404(
        FeeFollowUpInteraction.objects.select_related("recorded_by", "follow_up"),
        pk=interaction_id,
        follow_up_id=follow_up.pk,
    )
    if follow_up.status != FeeFollowUpStatus.OPEN:
        messages.error(request, "Corrections can only be recorded on open follow-ups.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    if request.method == "POST":
        form = FeeFollowUpInteractionCorrectionForm(
            request.POST, interaction=interaction, follow_up=follow_up
        )
        if form.is_valid():
            try:
                record_interaction_correction(
                    interaction=interaction,
                    actor=request.user,
                    correction_reason=form.cleaned_data["correction_reason"],
                    corrected_contact_method=form.cleaned_data.get(
                        "corrected_contact_method"
                    )
                    or "",
                    corrected_remarks=form.cleaned_data.get("corrected_remarks") or "",
                    expected_latest_interaction_id=form.cleaned_data.get(
                        "expected_latest_interaction_id"
                    ),
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Interaction correction recorded.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpInteractionCorrectionForm(
            interaction=interaction, follow_up=follow_up
        )

    context = {
        "page_title": f"Correct interaction — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "interaction": interaction,
        "form": form,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_correction_form.html", context)
