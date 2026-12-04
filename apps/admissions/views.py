from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from apps.enquiries.models import Enquiry
from common.choices import AdmissionStatus, EnquiryStatus
from common.pagination import paginate_queryset
from common.permissions import (
    admission_permission_flags,
    can_approve_fee_change,
    can_cancel_admissions,
    can_convert_enquiries,
    can_manage_admissions,
    can_offer_initial_payment,
    can_request_fee_change,
    can_view_admissions,
    can_view_fee_change_requests,
    can_view_fee_followups,
    role_required,
)

from apps.finance.forms import InitialPaymentForm
from apps.finance.services import (
    annotate_financials,
    admission_financial_summary,
    financial_summary_from_annotation,
)
from common.money import format_inr

from .forms import AdmissionForm
from .listing import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    admission_summary_stats,
    apply_admission_filters,
    filters_querystring,
    has_active_filters,
    parse_admission_filters,
)
from .models import Admission
from .services import (
    cancel_admission,
    create_admission_with_optional_payment,
    save_new_admission,
)


def _admission_list_context(request):
    filter_form, filters = parse_admission_filters(request)
    queryset = annotate_financials(
        apply_admission_filters(
            Admission.objects.select_related(
                "course", "batch", "batch__faculty", "enquiry"
            ),
            filters,
        )
    ).order_by("-admission_date", "-id")
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = paginate_queryset(request, queryset, per_page=page_size)
    admissions = list(page_obj.object_list)
    for admission in admissions:
        admission.finance = financial_summary_from_annotation(admission)
    stats = admission_summary_stats()
    list_url = reverse("admission_list")
    context = {
        "page_title": "Admission Management",
        "admissions": admissions,
        "format_inr": format_inr,
        "page_obj": page_obj,
        "filter_form": filter_form,
        "filters": filters,
        "list_query": filters_querystring(filters),
        "has_active_filters": has_active_filters(filters),
        "result_count": page_obj.paginator.count,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "stats": stats,
        "summary_cards": [
            {
                "key": "active",
                "label": "Active Admissions",
                "value": stats["active_count"] or 0,
                "hint": "Current enrolments",
                "url": f"{list_url}?status=active",
                "icon": "bi-people",
                "tone": "primary",
            },
            {
                "key": "today",
                "label": "Today's Admissions",
                "value": stats["today_count"] or 0,
                "hint": "Active, admitted today",
                "url": list_url,
                "icon": "bi-calendar-check",
                "tone": "success",
            },
            {
                "key": "cancelled",
                "label": "Cancelled",
                "value": stats["cancelled_count"] or 0,
                "hint": "Cancelled records",
                "url": f"{list_url}?status=cancelled",
                "icon": "bi-x-circle",
                "tone": "neutral",
            },
            {
                "key": "total",
                "label": "All Admissions",
                "value": stats["total"] or 0,
                "hint": "Including cancelled",
                "url": list_url,
                "icon": "bi-mortarboard",
                "tone": "info",
            },
        ],
    }
    context.update(admission_permission_flags(request.user))
    return context


@login_required
@role_required(can_view_admissions, message="You do not have permission to view admissions.")
def admission_list(request):
    return render(
        request,
        "admissions/admission_list.html",
        _admission_list_context(request),
    )


def _prefill_from_enquiry(enquiry):
    return {
        "student_name": enquiry.candidate_name,
        "mobile": enquiry.mobile,
        "enquiry": enquiry.pk,
        "admission_date": timezone.localdate(),
    }


@login_required
@role_required(
    can_manage_admissions,
    message="You do not have permission to create admissions.",
)
@require_http_methods(["GET", "POST"])
def admission_create(request):
    enquiry = None
    enquiry_id = (request.GET.get("enquiry") or request.POST.get("enquiry") or "").strip()
    if enquiry_id.isdigit():
        enquiry = Enquiry.objects.filter(pk=int(enquiry_id)).select_related("course").first()

    offer_initial = can_offer_initial_payment(request.user)
    payment_form = None

    if request.method == "POST":
        form = AdmissionForm(request.POST, user=request.user)
        # Reject manipulated payment fields when the user may not collect.
        if not offer_initial and any(
            key in request.POST
            for key in (
                "collect_initial_payment",
                "amount",
                "mode",
                "external_reference",
                "idempotency_key",
            )
        ):
            # Only treat as tamper when collect checkbox is asserted.
            if request.POST.get("collect_initial_payment"):
                raise PermissionDenied(
                    "You do not have permission to collect an initial payment."
                )

        agreed_for_payment = None
        if form.is_valid():
            agreed_for_payment = form.cleaned_data.get("agreed_fee")
        if offer_initial:
            payment_form = InitialPaymentForm(
                request.POST,
                agreed_fee=agreed_for_payment,
            )
        forms_ok = form.is_valid() and (payment_form is None or payment_form.is_valid())
        if forms_ok:
            linked = form.cleaned_data.get("enquiry")
            initial_payment = (
                payment_form.payment_payload() if payment_form is not None else None
            )
            try:
                if linked:
                    if not can_convert_enquiries(request.user):
                        raise PermissionDenied(
                            "You do not have permission to convert enquiries."
                        )
                    admission, payment = create_admission_with_optional_payment(
                        enquiry=linked,
                        batch=form.cleaned_data["batch"],
                        agreed_fee=form.cleaned_data["agreed_fee"],
                        admission_date=form.cleaned_data["admission_date"],
                        student_name=form.cleaned_data["student_name"],
                        mobile=form.cleaned_data["mobile"],
                        email=form.cleaned_data.get("email") or "",
                        qualification=form.cleaned_data.get("qualification") or "",
                        remarks=form.cleaned_data.get("remarks") or "",
                        user=request.user,
                        initial_payment=initial_payment,
                    )
                else:
                    admission = form.save(commit=False)
                    admission.status = AdmissionStatus.ACTIVE
                    admission.created_by = request.user
                    admission.updated_by = request.user
                    admission, payment = create_admission_with_optional_payment(
                        admission=admission,
                        user=request.user,
                        initial_payment=initial_payment,
                    )
            except ValidationError as exc:
                form.add_error(
                    None,
                    exc.messages[0] if getattr(exc, "messages", None) else exc,
                )
            else:
                if payment:
                    from apps.finance.services import payment_official_receipt

                    receipt = payment_official_receipt(payment)
                    if receipt is not None:
                        from django.urls import reverse

                        detail_url = reverse("receipt_detail", args=[receipt.pk])
                        messages.success(
                            request,
                            f"Admission “{admission.admission_number}” created for "
                            f"{admission.student_name}. Initial payment "
                            f"{payment.payment_number} recorded "
                            f"({format_inr(payment.amount)}). "
                            f"Official receipt {receipt.receipt_number}. "
                            f"View receipt: {detail_url}",
                        )
                    else:
                        messages.success(
                            request,
                            f"Admission “{admission.admission_number}” created for "
                            f"{admission.student_name}. Initial payment "
                            f"{payment.payment_number} recorded "
                            f"({format_inr(payment.amount)}).",
                        )
                else:
                    messages.success(
                        request,
                        f"Admission “{admission.admission_number}” created for "
                        f"{admission.student_name}.",
                    )
                return redirect("admission_detail", pk=admission.pk)
        elif offer_initial and payment_form is None:
            payment_form = InitialPaymentForm(request.POST)
    else:
        initial = {"admission_date": timezone.localdate()}
        if enquiry:
            initial.update(_prefill_from_enquiry(enquiry))
        form = AdmissionForm(initial=initial, user=request.user)
        if offer_initial:
            payment_form = InitialPaymentForm()

    batch_standard_fees = {}
    if offer_initial and hasattr(form, "fields") and "batch" in form.fields:
        for batch in form.fields["batch"].queryset.select_related("course"):
            fee = batch.course.standard_fee
            batch_standard_fees[str(batch.pk)] = (
                str(fee) if fee is not None else ""
            )

    context = {
        "page_title": "New Admission",
        "form": form,
        "payment_form": payment_form,
        "is_edit": False,
        "admission": None,
        "enquiry_context": enquiry,
        "format_inr": format_inr,
        "batch_standard_fees": batch_standard_fees,
    }
    context.update(admission_permission_flags(request.user))
    status = 400 if request.method == "POST" and (
        form.errors or (payment_form and payment_form.errors)
    ) else 200
    return render(
        request,
        "admissions/admission_form.html",
        context,
        status=status,
    )


@login_required
@role_required(can_view_admissions, message="You do not have permission to view admissions.")
def admission_detail(request, pk):
    admission = get_object_or_404(
        Admission.objects.select_related(
            "course",
            "batch",
            "batch__faculty",
            "enquiry",
            "created_by",
            "updated_by",
        ),
        pk=pk,
    )
    summary = admission_financial_summary(admission)
    payments = (
        admission.payments.select_related(
            "collected_by",
            "reversed_by",
            "batch_at_payment",
            "batch_at_payment__course",
            "official_receipt",
            "official_receipt__voided_by",
            "official_receipt__issued_by",
        )
        .order_by("-payment_date", "-id")
    )
    from apps.finance.models import FeeChangeRequest
    from apps.finance.services import (
        admission_has_financial_history,
        pending_fee_change_for,
    )

    fee_change_requests = []
    pending_fee_request = None
    if can_view_fee_change_requests(request.user):
        history_qs = FeeChangeRequest.objects.filter(admission=admission).select_related(
            "requested_by", "reviewed_by"
        )
        if not can_approve_fee_change(request.user):
            history_qs = history_qs.filter(requested_by=request.user)
        fee_change_requests = list(history_qs.order_by("-requested_at", "-id"))
        pending_fee_request = pending_fee_change_for(admission)
        if (
            pending_fee_request
            and not can_approve_fee_change(request.user)
            and pending_fee_request.requested_by_id != request.user.pk
        ):
            pending_fee_request = None
    can_submit_fee_change = (
        can_request_fee_change(request.user)
        and admission.status == AdmissionStatus.ACTIVE
        and admission_has_financial_history(admission)
        and pending_fee_request is None
    )
    from apps.finance.fee_followups import open_follow_up_for_admission
    from apps.finance.fee_followup_lifecycle import pending_reopen_review_for
    from apps.finance.fee_schedules import schedule_display_context

    fee_schedule = schedule_display_context(admission, user=request.user)
    open_fee_followup = None
    pending_reopen_review = None
    if can_view_fee_followups(request.user):
        open_fee_followup = open_follow_up_for_admission(admission)
        pending_reopen_review = pending_reopen_review_for(admission)
    context = {
        "page_title": admission.admission_number,
        "admission": admission,
        "finance": summary,
        "payments": payments,
        "format_inr": format_inr,
        "can_cancel_with_finance": (
            can_cancel_admissions(request.user)
            and admission.status == AdmissionStatus.ACTIVE
            and not admission.payments.exists()
        ),
        "fee_change_requests": fee_change_requests,
        "pending_fee_request": pending_fee_request,
        "can_submit_fee_change": can_submit_fee_change,
        "fee_schedule": fee_schedule,
        "open_fee_followup": open_fee_followup,
        "pending_reopen_review": pending_reopen_review,
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "admissions/admission_detail.html", context)


@login_required
@role_required(
    can_manage_admissions,
    message="You do not have permission to edit admissions.",
)
@require_http_methods(["GET", "POST"])
def admission_update(request, pk):
    admission = get_object_or_404(
        Admission.objects.select_related("course", "batch", "enquiry"),
        pk=pk,
    )
    if admission.status == AdmissionStatus.CANCELLED:
        messages.error(request, "Cancelled admissions cannot be edited.")
        return redirect("admission_detail", pk=admission.pk)

    original_number = admission.admission_number
    original_status = admission.status
    original_enquiry_id = admission.enquiry_id

    original_agreed_fee = admission.agreed_fee
    original_snapshot = admission.standard_fee_at_admission

    if request.method == "POST":
        form = AdmissionForm(request.POST, instance=admission, user=request.user)
        if form.is_valid():
            from apps.finance.services import admission_has_financial_history

            with transaction.atomic():
                locked_admission = (
                    type(admission)
                    .objects.select_for_update(of=("self",))
                    .get(pk=admission.pk)
                )
                updated = form.save(commit=False)
                updated.admission_number = original_number
                updated.status = original_status
                updated.enquiry_id = original_enquiry_id
                updated.course = updated.batch.course
                updated.standard_fee_at_admission = original_snapshot
                if admission_has_financial_history(locked_admission):
                    updated.agreed_fee = original_agreed_fee
                fee_changed = updated.agreed_fee != locked_admission.agreed_fee
                if fee_changed:
                    from apps.finance.fee_followup_lifecycle import (
                        assert_direct_agreed_fee_edit_allowed,
                    )

                    assert_direct_agreed_fee_edit_allowed(
                        locked_admission,
                        updated.agreed_fee,
                        user=request.user,
                    )
                updated.updated_by = request.user
                updated.pk = locked_admission.pk
                if fee_changed and not admission_has_financial_history(locked_admission):
                    from apps.finance.services import net_paid, quantize_money
                    from django.utils import timezone as tz

                    paid_before = net_paid(locked_admission)
                    outstanding_before = quantize_money(
                        locked_admission.agreed_fee - paid_before
                    )
                    new_fee = quantize_money(updated.agreed_fee)
                    outstanding_after = quantize_money(new_fee - paid_before)
                    triggered_at = tz.now()
                    source_identity = (
                        f"DIRECT_FEE:{locked_admission.pk}:"
                        f"{quantize_money(locked_admission.agreed_fee)}:"
                        f"{new_fee}:{triggered_at.isoformat()}"
                    )
                    updated.save()
                    locked_admission.refresh_from_db()
                    from apps.finance.fee_followup_lifecycle import (
                        evaluate_fee_followup_financial_transition,
                    )

                    evaluate_fee_followup_financial_transition(
                        admission=locked_admission,
                        outstanding_before=outstanding_before,
                        outstanding_after=outstanding_after,
                        source_event_identity=source_identity,
                        financial_actor=request.user,
                        reason="Direct agreed fee updated on admission form.",
                    )
                else:
                    updated.save()
            messages.success(request, f"Admission “{original_number}” updated.")
            return redirect("admission_detail", pk=admission.pk)
    else:
        form = AdmissionForm(instance=admission, user=request.user)

    context = {
        "page_title": "Edit Admission",
        "form": form,
        "is_edit": True,
        "admission": admission,
        "enquiry_context": admission.enquiry,
    }
    context.update(admission_permission_flags(request.user))
    return render(
        request,
        "admissions/admission_form.html",
        context,
        status=400 if request.method == "POST" and form.errors else 200,
    )


@login_required
@role_required(
    can_cancel_admissions,
    message="You do not have permission to cancel admissions.",
)
@require_POST
def admission_cancel(request, pk):
    admission = get_object_or_404(Admission, pk=pk)
    try:
        cancel_admission(admission, user=request.user)
    except ValidationError as exc:
        messages.error(
            request,
            exc.messages[0] if getattr(exc, "messages", None) else str(exc),
        )
    else:
        messages.success(
            request,
            f"Admission “{admission.admission_number}” was cancelled.",
        )
    next_url = request.POST.get("next") or reverse(
        "admission_detail", kwargs={"pk": admission.pk}
    )
    if not next_url.startswith("/"):
        next_url = reverse("admission_detail", kwargs={"pk": admission.pk})
    return redirect(next_url)
