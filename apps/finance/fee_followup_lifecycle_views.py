"""Fee follow-up closure and reopen review UI (P017-B3.4)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from common.choices import FeeFollowUpClosureRequestStatus, FeeFollowUpReopenReviewStatus, FeeFollowUpStatus
from common.money import format_inr
from common.permissions import (
    admission_permission_flags,
    can_decide_fee_followup_closure,
    can_manage_fee_followup_reopen_review,
    can_request_fee_followup_closure,
    can_view_admissions,
    can_view_fee_followups,
)

from .fee_followup_lifecycle import (
    approve_fee_followup_closure,
    reject_fee_followup_closure,
    request_fee_followup_closure,
    resolve_reopened_outstanding_review_existing_followup,
    resolve_reopened_outstanding_review_new_followup,
    resolve_reopened_outstanding_review_without_followup,
    withdraw_fee_followup_closure_request,
)
from .fee_followups import get_authorized_followups, open_follow_up_for_admission
from .forms import (
    REOPEN_RESOLUTION_PATH_EXISTING,
    REOPEN_RESOLUTION_PATH_NEW,
    REOPEN_RESOLUTION_PATH_WITHOUT,
    FeeFollowUpClosureApprovalForm,
    FeeFollowUpClosureRejectionForm,
    FeeFollowUpClosureRequestForm,
    FeeFollowUpClosureWithdrawalForm,
    FeeFollowUpReopenResolutionForm,
)
from .models import FeeFollowUpReopenReview
from .services import admission_financial_summary


def _apply_validation_error(form, exc: ValidationError):
    if getattr(exc, "message_dict", None):
        for field, msgs in exc.message_dict.items():
            message = msgs[0] if msgs else "Invalid request."
            if field in form.fields:
                form.add_error(field, message)
            else:
                form.add_error(None, message)
    else:
        form.add_error(
            None,
            exc.messages[0] if getattr(exc, "messages", None) else str(exc),
        )


def _get_follow_up_for_user(user, pk):
    return get_object_or_404(
        get_authorized_followups(user).select_related(
            "closed_by",
            "closure_financial_actor",
            "approved_closure_request",
        ),
        pk=pk,
    )


def _pending_closure_request(follow_up):
    return (
        follow_up.closure_requests.filter(status=FeeFollowUpClosureRequestStatus.PENDING)
        .select_related("requested_by")
        .first()
    )


def _closure_freshness_kwargs(form):
    return {
        "expected_assignment_history_id": form.cleaned_data.get(
            "expected_assignment_history_id"
        ),
        "expected_change_event_id": form.cleaned_data.get("expected_change_event_id"),
        "expected_interaction_id": form.cleaned_data.get("expected_interaction_id"),
        "expected_current_promise_id": form.cleaned_data.get(
            "expected_current_promise_id"
        ),
    }


def _get_reopen_review_for_user(user, pk):
    if not can_view_fee_followups(user) or not can_view_admissions(user):
        raise PermissionDenied("You do not have permission to view this review.")
    return get_object_or_404(
        FeeFollowUpReopenReview.objects.select_related(
            "admission",
            "admission__course",
            "admission__batch",
            "previous_closed_follow_up",
            "triggered_by",
            "resolved_by",
            "replacement_follow_up",
        ),
        pk=pk,
    )


@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_closure_request(request, pk):
    follow_up = _get_follow_up_for_user(request.user, pk)
    if not can_request_fee_followup_closure(request.user, follow_up=follow_up):
        raise PermissionDenied(
            "You do not have permission to request closure for this follow-up."
        )
    if follow_up.status != FeeFollowUpStatus.OPEN:
        messages.error(request, "Closure requests are only allowed for open follow-ups.")
        return redirect("fee_followup_detail", pk=follow_up.pk)
    if _pending_closure_request(follow_up):
        messages.error(request, "A pending closure request already exists.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    summary = admission_financial_summary(follow_up.admission)

    if request.method == "POST":
        form = FeeFollowUpClosureRequestForm(request.POST, follow_up=follow_up)
        if form.is_valid():
            try:
                request_fee_followup_closure(
                    follow_up=follow_up,
                    actor=request.user,
                    reason=form.cleaned_data["reason"],
                    idempotency_key=form.cleaned_data.get("idempotency_key") or None,
                    **_closure_freshness_kwargs(form),
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Closure request submitted for management review.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpClosureRequestForm(follow_up=follow_up)

    context = {
        "page_title": f"Request closure — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_closure_request.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_closure_approve(request, pk):
    follow_up = _get_follow_up_for_user(request.user, pk)
    if not can_decide_fee_followup_closure(request.user):
        raise PermissionDenied("You do not have permission to approve closure requests.")
    closure_request = _pending_closure_request(follow_up)
    if closure_request is None:
        messages.error(request, "There is no pending closure request for this follow-up.")
        return redirect("fee_followup_detail", pk=follow_up.pk)
    if closure_request.requested_by_id == request.user.pk:
        messages.error(request, "You cannot approve a closure request you submitted.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    summary = admission_financial_summary(follow_up.admission)

    if request.method == "POST":
        form = FeeFollowUpClosureApprovalForm(
            request.POST,
            follow_up=follow_up,
            closure_request=closure_request,
        )
        if form.is_valid():
            try:
                approve_fee_followup_closure(
                    closure_request=closure_request,
                    actor=request.user,
                    decision_reason=form.cleaned_data.get("decision_reason") or "",
                    expected_request_id=form.cleaned_data.get("expected_request_id"),
                    **_closure_freshness_kwargs(form),
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Closure request approved. Follow-up is now closed.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpClosureApprovalForm(
            follow_up=follow_up,
            closure_request=closure_request,
            initial={"shown_outstanding": summary["outstanding"]},
        )

    context = {
        "page_title": f"Approve closure — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "closure_request": closure_request,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_closure_approve.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_closure_reject(request, pk):
    follow_up = _get_follow_up_for_user(request.user, pk)
    if not can_decide_fee_followup_closure(request.user):
        raise PermissionDenied("You do not have permission to reject closure requests.")
    closure_request = _pending_closure_request(follow_up)
    if closure_request is None:
        messages.error(request, "There is no pending closure request for this follow-up.")
        return redirect("fee_followup_detail", pk=follow_up.pk)
    if closure_request.requested_by_id == request.user.pk:
        messages.error(request, "You cannot reject your own closure request. Withdraw it instead.")
        return redirect("fee_followup_detail", pk=follow_up.pk)

    summary = admission_financial_summary(follow_up.admission)

    if request.method == "POST":
        form = FeeFollowUpClosureRejectionForm(
            request.POST,
            follow_up=follow_up,
            closure_request=closure_request,
        )
        if form.is_valid():
            try:
                reject_fee_followup_closure(
                    closure_request=closure_request,
                    actor=request.user,
                    decision_reason=form.cleaned_data["decision_reason"],
                    expected_request_id=form.cleaned_data.get("expected_request_id"),
                    **_closure_freshness_kwargs(form),
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Closure request rejected.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpClosureRejectionForm(
            follow_up=follow_up,
            closure_request=closure_request,
        )

    context = {
        "page_title": f"Reject closure — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "closure_request": closure_request,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_closure_reject.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_closure_withdraw(request, pk):
    follow_up = _get_follow_up_for_user(request.user, pk)
    closure_request = _pending_closure_request(follow_up)
    if closure_request is None:
        messages.error(request, "There is no pending closure request to withdraw.")
        return redirect("fee_followup_detail", pk=follow_up.pk)
    if closure_request.requested_by_id != request.user.pk:
        raise PermissionDenied("Only the original requester may withdraw this request.")
    if not can_request_fee_followup_closure(request.user, follow_up=follow_up):
        raise PermissionDenied(
            "You do not have permission to withdraw this closure request."
        )

    summary = admission_financial_summary(follow_up.admission)

    if request.method == "POST":
        form = FeeFollowUpClosureWithdrawalForm(
            request.POST,
            follow_up=follow_up,
            closure_request=closure_request,
        )
        if form.is_valid():
            try:
                withdraw_fee_followup_closure_request(
                    closure_request=closure_request,
                    actor=request.user,
                    withdrawal_reason=form.cleaned_data["withdrawal_reason"],
                    expected_request_id=form.cleaned_data.get("expected_request_id"),
                    **_closure_freshness_kwargs(form),
                )
            except ValidationError as exc:
                _apply_validation_error(form, exc)
            else:
                messages.success(request, "Closure request withdrawn.")
                return redirect("fee_followup_detail", pk=follow_up.pk)
    else:
        form = FeeFollowUpClosureWithdrawalForm(
            follow_up=follow_up,
            closure_request=closure_request,
        )

    context = {
        "page_title": f"Withdraw closure request — {follow_up.follow_up_number}",
        "follow_up": follow_up,
        "admission": follow_up.admission,
        "closure_request": closure_request,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_closure_withdraw.html", context)


@login_required
@require_GET
def fee_followup_reopen_review_detail(request, pk):
    review = _get_reopen_review_for_user(request.user, pk)
    summary = admission_financial_summary(review.admission)
    open_follow_up = open_follow_up_for_admission(review.admission)
    can_resolve = (
        review.status == FeeFollowUpReopenReviewStatus.PENDING
        and can_manage_fee_followup_reopen_review(request.user)
    )
    resolve_form = None
    if can_resolve:
        resolve_form = FeeFollowUpReopenResolutionForm(review=review, actor=request.user)

    context = {
        "page_title": f"Reopened outstanding review — {review.admission.admission_number}",
        "review": review,
        "admission": review.admission,
        "summary": summary,
        "open_follow_up": open_follow_up,
        "can_resolve": can_resolve,
        "resolve_form": resolve_form,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_followup_reopen_review.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def fee_followup_reopen_review_resolve(request, pk):
    if not can_manage_fee_followup_reopen_review(request.user):
        raise PermissionDenied(
            "You do not have permission to resolve reopened outstanding reviews."
        )
    review = _get_reopen_review_for_user(request.user, pk)
    if review.status != FeeFollowUpReopenReviewStatus.PENDING:
        messages.error(request, "This review is no longer pending.")
        return redirect("fee_followup_reopen_review_detail", pk=review.pk)

    if request.method == "GET":
        return redirect("fee_followup_reopen_review_detail", pk=review.pk)

    form = FeeFollowUpReopenResolutionForm(
        request.POST, review=review, actor=request.user
    )
    if not form.is_valid():
        summary = admission_financial_summary(review.admission)
        context = {
            "page_title": f"Reopened outstanding review — {review.admission.admission_number}",
            "review": review,
            "admission": review.admission,
            "summary": summary,
            "open_follow_up": open_follow_up_for_admission(review.admission),
            "can_resolve": True,
            "resolve_form": form,
            "format_inr": format_inr,
        }
        context.update(admission_permission_flags(request.user))
        return render(request, "finance/fee_followup_reopen_review.html", context)

    path = form.cleaned_data["resolution_path"]
    reason = form.cleaned_data["reason"]
    expected_review_id = form.cleaned_data.get("expected_review_id")

    try:
        if path == REOPEN_RESOLUTION_PATH_NEW:
            _, follow_up = resolve_reopened_outstanding_review_new_followup(
                review=review,
                actor=request.user,
                resolution_reason=reason,
                assigned_to=form.resolved_assigned_to(),
                priority=form.cleaned_data["priority"],
                next_follow_up_date=form.cleaned_data["next_follow_up_date"],
                past_date_reason=form.cleaned_data.get("past_date_reason") or "",
                idempotency_key=form.cleaned_data.get("idempotency_key") or None,
                expected_review_id=expected_review_id,
            )
            messages.success(
                request,
                f"Review resolved. New follow-up {follow_up.follow_up_number} created.",
            )
            return redirect("fee_followup_detail", pk=follow_up.pk)
        if path == REOPEN_RESOLUTION_PATH_EXISTING:
            resolved = resolve_reopened_outstanding_review_existing_followup(
                review=review,
                actor=request.user,
                resolution_reason=reason,
                existing_follow_up=form.cleaned_data["existing_follow_up_id"],
                expected_review_id=expected_review_id,
            )
            messages.success(request, "Review resolved. Existing follow-up acknowledged.")
            if resolved.replacement_follow_up_id:
                return redirect(
                    "fee_followup_detail", pk=resolved.replacement_follow_up_id
                )
            return redirect("fee_followup_reopen_review_detail", pk=review.pk)
        if path == REOPEN_RESOLUTION_PATH_WITHOUT:
            resolve_reopened_outstanding_review_without_followup(
                review=review,
                actor=request.user,
                resolution_reason=reason,
                expected_review_id=expected_review_id,
            )
            messages.success(request, "Review resolved without creating a follow-up.")
    except ValidationError as exc:
        _apply_validation_error(form, exc)
        summary = admission_financial_summary(review.admission)
        context = {
            "page_title": f"Reopened outstanding review — {review.admission.admission_number}",
            "review": review,
            "admission": review.admission,
            "summary": summary,
            "open_follow_up": open_follow_up_for_admission(review.admission),
            "can_resolve": True,
            "resolve_form": form,
            "format_inr": format_inr,
        }
        context.update(admission_permission_flags(request.user))
        return render(request, "finance/fee_followup_reopen_review.html", context)

    return redirect("fee_followup_reopen_review_detail", pk=review.pk)