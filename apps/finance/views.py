from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.admissions.models import Admission
from common.choices import (
    AdmissionStatus,
    FeeChangeRequestStatus,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpStatus,
    PaymentStatus,
)
from common.money import format_inr
from common.pagination import paginate_queryset
from common.permissions import (
    admission_permission_flags,
    can_approve_fee_change,
    can_assign_fee_followup,
    can_collect_payments,
    can_decide_fee_followup_closure,
    can_manage_fee_followup_reopen_review,
    can_print_receipts,
    can_request_fee_change,
    can_resolve_fee_schedule_review,
    can_reverse_payments,
    can_view_fee_change_requests,
    can_view_fee_dues,
    can_view_fee_followups,
    can_view_receipts,
    role_required,
)

from .fee_dues import (
    PAGE_SIZE_CHOICES,
    SORT_CHOICES,
    SORT_OVERDUE_OLDEST,
    aggregate_pending_summary,
    apply_fee_dues_filters,
    apply_fee_dues_sort,
    cancelled_with_outstanding_queryset,
    has_active_filters,
    integrity_exception_queryset,
    parse_fee_dues_filters,
    pending_fee_base_queryset,
    review_required_schedule_queryset,
)
from .fee_dues_workspace import (
    FOLLOWUP_TABS,
    TAB_CLOSURE_REQUESTS,
    TAB_FOLLOWUPS,
    TAB_INSTALLMENTS,
    TAB_OUTSTANDING,
    TAB_REOPENED_REVIEWS,
    WORKSPACE_TABS,
    build_closure_tab_context,
    build_followup_tab_context,
    build_primary_summary_cards,
    build_primary_workspace_metrics,
    build_reopen_tab_context,
    outstanding_list_query_with_tab,
    resolve_workspace_tab,
    workspace_tab_allowed,
    workspace_url,
)
from .fee_installments import (
    AGING_BUCKET_LABELS,
    AGING_BUCKET_ORDER,
    DUE_CATEGORY_ALL,
    DUE_CATEGORY_CHOICES,
    DUE_CATEGORY_DUE_TODAY,
    DUE_CATEGORY_OVERDUE,
    DUE_CATEGORY_REVIEW,
    DUE_CATEGORY_UNSCHEDULED,
    DUE_CATEGORY_UPCOMING,
    aggregate_portfolio_due_summary,
    attach_due_breakdowns,
    filter_admissions_by_due_category,
    sort_admissions_for_overdue,
)
from .forms import (
    CollectPaymentForm,
    FeeChangeListFilterForm,
    FeeChangeRequestForm,
    FeeChangeReviewForm,
    ReversePaymentForm,
)
from .models import FeeChangeRequest, FeeFollowUp, FeeFollowUpReopenReview, Payment, Receipt
from .receipt_pdf import ReceiptPdfError, render_receipt_pdf_bytes
from .receipt_presentation import (
    build_receipt_presentation,
    log_receipt_output_event,
    pdf_download_filename,
)
from .services import (
    admission_financial_summary,
    admission_has_financial_history,
    approve_fee_change_request,
    assess_fee_change_staleness,
    create_fee_change_request,
    fee_change_request_counts,
    financial_summary_from_annotation,
    pending_fee_change_for,
    quantize_money,
    record_payment,
    reject_fee_change_request,
    reverse_payment,
)


def _build_outstanding_installments_context(
    request, *, tab: str, overall_summary=None, dues_summary=None
):
    """Shared outstanding / installment admission list (P017-B1 / B2.5)."""
    filter_form, filters = parse_fee_dues_filters(request)
    # Outstanding tab focuses on positive-outstanding admissions without forcing
    # installment category chips; Installments tab keeps due-category navigation.
    if tab == TAB_OUTSTANDING and "due_category" not in request.GET:
        filters["due_category"] = DUE_CATEGORY_ALL
    due_category = filters.get("due_category") or DUE_CATEGORY_ALL
    overall_qs = pending_fee_base_queryset()
    if overall_summary is None:
        overall_summary = aggregate_pending_summary(overall_qs)
    if dues_summary is None:
        dues_summary = aggregate_portfolio_due_summary(overall_qs)

    scoped_qs = apply_fee_dues_filters(overall_qs, filters)
    page_size = filters.get("page_size") or 20

    if due_category == DUE_CATEGORY_REVIEW:
        review_base = apply_fee_dues_filters(
            review_required_schedule_queryset(), filters
        )
        filtered_list = list(review_base.order_by("student_name", "id"))
        attach_due_breakdowns(filtered_list)
        filtered_summary = {
            "pending_count": len(filtered_list),
            "total_agreed": sum(
                (a.due_breakdown.agreed_fee for a in filtered_list),
                quantize_money("0.00"),
            ),
            "total_paid": sum(
                (a.due_breakdown.valid_paid for a in filtered_list),
                quantize_money("0.00"),
            ),
            "total_outstanding": sum(
                (
                    max(a.due_breakdown.actual_outstanding, quantize_money("0.00"))
                    for a in filtered_list
                ),
                quantize_money("0.00"),
            ),
        }
        paginator = Paginator(filtered_list, page_size)
        page_obj = paginator.get_page(request.GET.get("page"))
        admissions = list(page_obj.object_list)
    elif due_category != DUE_CATEGORY_ALL:
        candidates = list(apply_fee_dues_sort(scoped_qs, filters))
        filtered_list = filter_admissions_by_due_category(candidates, due_category)
        if (
            due_category == DUE_CATEGORY_OVERDUE
            or filters.get("sort") == SORT_OVERDUE_OLDEST
        ):
            filtered_list = sort_admissions_for_overdue(filtered_list)
        filtered_summary = {
            "pending_count": len(filtered_list),
            "total_agreed": sum(
                (a.due_breakdown.agreed_fee for a in filtered_list),
                quantize_money("0.00"),
            ),
            "total_paid": sum(
                (a.due_breakdown.valid_paid for a in filtered_list),
                quantize_money("0.00"),
            ),
            "total_outstanding": sum(
                (
                    max(a.due_breakdown.actual_outstanding, quantize_money("0.00"))
                    for a in filtered_list
                ),
                quantize_money("0.00"),
            ),
        }
        paginator = Paginator(filtered_list, page_size)
        page_obj = paginator.get_page(request.GET.get("page"))
        admissions = list(page_obj.object_list)
    else:
        filtered_qs = apply_fee_dues_sort(scoped_qs, filters)
        filtered_summary = aggregate_pending_summary(filtered_qs)
        page_obj = paginate_queryset(request, filtered_qs, per_page=page_size)
        admissions = list(page_obj.object_list)
        attach_due_breakdowns(admissions)

    draft_by_admission = {}
    open_followup_by_admission = {}
    admission_ids = [a.pk for a in admissions]
    if admissions:
        from common.choices import FeeScheduleStatus

        from .models import FeeSchedule

        draft_rows = FeeSchedule.objects.filter(
            admission_id__in=admission_ids,
            status=FeeScheduleStatus.DRAFT,
        ).order_by("admission_id", "-version", "-id")
        for schedule in draft_rows:
            draft_by_admission.setdefault(schedule.admission_id, schedule)
        open_rows = FeeFollowUp.objects.filter(
            admission_id__in=admission_ids,
            status=FeeFollowUpStatus.OPEN,
        ).only("id", "admission_id", "follow_up_number")
        for follow_up in open_rows:
            open_followup_by_admission.setdefault(follow_up.admission_id, follow_up)
    pending_reopen_by_admission = {}
    if admissions and can_view_fee_followups(request.user):
        for review in FeeFollowUpReopenReview.objects.filter(
            admission_id__in=admission_ids,
            status=FeeFollowUpReopenReviewStatus.PENDING,
        ).only("id", "admission_id"):
            pending_reopen_by_admission.setdefault(review.admission_id, review)
    for admission in admissions:
        if hasattr(admission, "annotated_total_paid"):
            admission.finance = financial_summary_from_annotation(admission)
        else:
            admission.finance = admission_financial_summary(admission)
        admission.draft_schedule = draft_by_admission.get(admission.pk)
        admission.open_fee_followup = open_followup_by_admission.get(admission.pk)
        admission.pending_reopen_review = pending_reopen_by_admission.get(admission.pk)
        if not hasattr(admission, "due_breakdown"):
            attach_due_breakdowns([admission])

    integrity_count = integrity_exception_queryset().count()
    cancelled_outstanding_count = cancelled_with_outstanding_queryset().count()
    list_query = outstanding_list_query_with_tab(filters, tab)
    filters_active = has_active_filters(filters)

    review_admissions = []
    can_resolve_review = can_resolve_fee_schedule_review(request.user)
    if can_resolve_review and tab == TAB_INSTALLMENTS:
        for admission in review_required_schedule_queryset().order_by(
            "student_name", "id"
        )[:50]:
            if hasattr(admission, "annotated_total_paid"):
                admission.finance = financial_summary_from_annotation(admission)
            else:
                admission.finance = admission_financial_summary(admission)
            review_admissions.append(admission)

    aging_rows = [
        {
            "key": key,
            "label": AGING_BUCKET_LABELS[key],
            "amount": format_inr(dues_summary.aging.amounts.get(key)),
            "installment_count": dues_summary.aging.installment_counts.get(key, 0),
        }
        for key in AGING_BUCKET_ORDER
    ]

    tab_financial_cards = [
        {
            "key": "agreed",
            "label": "Total Agreed Fees",
            "value": format_inr(overall_summary["total_agreed"]),
            "hint": "Pending-fee admissions · filtered totals below",
            "icon": "bi-cash-stack",
            "tone": "primary",
            "url": workspace_url(tab),
        },
        {
            "key": "paid",
            "label": "Total Valid Paid",
            "value": format_inr(overall_summary["total_paid"]),
            "hint": "POSTED payments only",
            "icon": "bi-check2-circle",
            "tone": "success",
            "url": workspace_url(tab),
        },
        {
            "key": "pending",
            "label": "Pending Fee Admissions",
            "value": overall_summary["pending_count"],
            "hint": "Distinct admissions with dues",
            "icon": "bi-people",
            "tone": "info",
            "url": workspace_url(TAB_OUTSTANDING),
        },
    ]
    scheduled_dues_cards = [
        {
            "key": "overdue",
            "label": "Confirmed Overdue",
            "value": format_inr(dues_summary.confirmed_overdue),
            "hint": f"{dues_summary.overdue_admission_count} admissions",
            "tone": "danger",
            "url": workspace_url(TAB_INSTALLMENTS, due_category=DUE_CATEGORY_OVERDUE),
        },
        {
            "key": "due_today",
            "label": "Due Today",
            "value": format_inr(dues_summary.due_today),
            "hint": f"{dues_summary.due_today_admission_count} admissions",
            "tone": "warning",
            "url": workspace_url(
                TAB_INSTALLMENTS, due_category=DUE_CATEGORY_DUE_TODAY
            ),
        },
        {
            "key": "upcoming",
            "label": "Upcoming Scheduled",
            "value": format_inr(dues_summary.upcoming_scheduled),
            "hint": f"{dues_summary.upcoming_admission_count} admissions",
            "tone": "info",
            "url": workspace_url(
                TAB_INSTALLMENTS, due_category=DUE_CATEGORY_UPCOMING
            ),
        },
        {
            "key": "unscheduled",
            "label": "Unscheduled Outstanding",
            "value": format_inr(dues_summary.unscheduled_outstanding),
            "hint": f"{dues_summary.unscheduled_admission_count} admissions",
            "tone": "secondary",
            "url": workspace_url(
                TAB_INSTALLMENTS, due_category=DUE_CATEGORY_UNSCHEDULED
            ),
        },
        {
            "key": "review",
            "label": "Review-required Outstanding",
            "value": format_inr(dues_summary.review_required_outstanding),
            "hint": (
                f"{dues_summary.review_required_admission_count} reviews "
                "(includes ₹0.00 unresolved)"
            ),
            "tone": "warning",
            "url": workspace_url(TAB_INSTALLMENTS, due_category=DUE_CATEGORY_REVIEW),
        },
    ]

    return {
        "admissions": admissions,
        "review_admissions": review_admissions,
        "can_resolve_review": can_resolve_review,
        "page_obj": page_obj,
        "filter_form": filter_form,
        "filters": filters,
        "due_category": due_category,
        "due_category_choices": DUE_CATEGORY_CHOICES,
        "list_query": list_query,
        "has_active_filters": filters_active,
        "result_count": page_obj.paginator.count,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "sort_choices": SORT_CHOICES,
        "overall_summary": overall_summary,
        "filtered_summary": filtered_summary,
        "dues_summary": dues_summary,
        "aging_rows": aging_rows,
        "tab_financial_cards": tab_financial_cards,
        "scheduled_dues_cards": scheduled_dues_cards,
        "integrity_count": integrity_count,
        "cancelled_outstanding_count": cancelled_outstanding_count,
        "clear_url": workspace_url(tab),
        "show_due_category_nav": tab == TAB_INSTALLMENTS,
        "show_aging": tab == TAB_INSTALLMENTS,
    }


@login_required
@role_required(
    can_view_fee_dues,
    message="You do not have permission to view fee dues.",
)
@require_GET
def fee_dues_list(request):
    """Unified Fee Dues workspace (P017-B1 / B2 / B3.5)."""
    requested_tab = (request.GET.get("tab") or "").strip().lower()
    if requested_tab in FOLLOWUP_TABS and not workspace_tab_allowed(
        request.user, requested_tab
    ):
        messages.error(
            request,
            "You do not have permission to view fee follow-up workspace tabs.",
        )
        return redirect(workspace_url(TAB_OUTSTANDING))

    tab = resolve_workspace_tab(request)
    metrics = build_primary_workspace_metrics(user=request.user)
    primary_cards = build_primary_summary_cards(metrics)

    context = {
        "page_title": "Fee Dues",
        "page_subtitle": (
            "Manage outstanding fees, installments and student follow-ups."
        ),
        "format_inr": format_inr,
        "workspace_tab": tab,
        "workspace_tabs": [
            {
                "id": value,
                "label": label,
                "url": workspace_url(value),
                "allowed": workspace_tab_allowed(request.user, value),
            }
            for value, label in WORKSPACE_TABS
        ],
        "primary_summary_cards": primary_cards,
        "list_url": reverse("fee_dues_list"),
        "can_decide_fee_followup_closure": can_decide_fee_followup_closure(
            request.user
        ),
        "can_manage_fee_followup_reopen_review": can_manage_fee_followup_reopen_review(
            request.user
        ),
        "can_assign_fee_followup": can_assign_fee_followup(request.user),
    }

    if tab in (TAB_OUTSTANDING, TAB_INSTALLMENTS):
        context.update(
            _build_outstanding_installments_context(
                request,
                tab=tab,
                overall_summary=metrics["overall_summary"],
                dues_summary=metrics["dues_summary"],
            )
        )
    elif tab == TAB_FOLLOWUPS:
        context.update(build_followup_tab_context(request))
    elif tab == TAB_CLOSURE_REQUESTS:
        context.update(build_closure_tab_context(request))
    elif tab == TAB_REOPENED_REVIEWS:
        context.update(build_reopen_tab_context(request))

    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_dues_list.html", context)


def _get_receipt_for_user(pk: int) -> Receipt:
    return get_object_or_404(
        Receipt.objects.select_related(
            "payment",
            "payment__admission",
            "payment__admission__course",
            "payment__admission__batch",
            "payment__collected_by",
            "issued_by",
            "voided_by",
        ),
        pk=pk,
    )


@login_required
@role_required(
    can_view_receipts,
    message="You do not have permission to view official receipts.",
)
@require_GET
def receipt_detail(request, pk):
    from .confidential_delivery import apply_confidential_headers

    receipt = _get_receipt_for_user(pk)
    presentation = build_receipt_presentation(receipt, output_kind="preview")
    log_receipt_output_event(receipt=receipt, user=request.user, action="view")
    context = {
        "page_title": f"Receipt {receipt.receipt_number}",
        "receipt": receipt,
        "rx": presentation,
        "can_print_this_receipt": can_print_receipts(request.user),
    }
    context.update(admission_permission_flags(request.user))
    return apply_confidential_headers(
        render(request, "finance/receipt_detail.html", context)
    )


@login_required
@role_required(
    can_print_receipts,
    message="You do not have permission to print official receipts.",
)
@require_GET
def receipt_print(request, pk):
    from .confidential_delivery import apply_confidential_headers

    receipt = _get_receipt_for_user(pk)
    presentation = build_receipt_presentation(receipt, output_kind="print")
    log_receipt_output_event(receipt=receipt, user=request.user, action="print_view")
    context = {
        "page_title": f"Print {receipt.receipt_number}",
        "receipt": receipt,
        "rx": presentation,
    }
    return apply_confidential_headers(
        render(request, "finance/receipt_print.html", context)
    )


@login_required
@role_required(
    can_print_receipts,
    message="You do not have permission to download official receipt PDFs.",
)
@require_GET
def receipt_pdf(request, pk):
    from .confidential_delivery import apply_confidential_headers, safe_content_disposition_filename

    receipt = _get_receipt_for_user(pk)
    try:
        pdf_bytes = render_receipt_pdf_bytes(receipt)
    except ReceiptPdfError as exc:
        messages.error(request, str(exc))
        return redirect("receipt_detail", pk=receipt.pk)

    log_receipt_output_event(receipt=receipt, user=request.user, action="pdf_download")
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    filename = safe_content_disposition_filename(pdf_download_filename(receipt))
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return apply_confidential_headers(response)


@login_required
@role_required(
    can_reverse_payments,
    message="You do not have permission to reverse payments.",
)
@require_http_methods(["GET", "POST"])
def reverse_payment_view(request, pk):
    payment = get_object_or_404(
        Payment.objects.select_related(
            "admission",
            "admission__course",
            "admission__batch",
            "batch_at_payment",
            "collected_by",
            "reversed_by",
            "official_receipt",
        ),
        pk=pk,
    )
    admission = payment.admission
    if payment.status != PaymentStatus.POSTED:
        messages.error(request, "Only posted payments can be reversed.")
        return redirect("admission_detail", pk=admission.pk)

    from apps.finance.services import payment_official_receipt

    associated_receipt = payment_official_receipt(payment)
    summary = admission_financial_summary(admission)
    projected_paid = quantize_money(summary["total_paid"] - payment.amount)
    projected_outstanding = quantize_money(summary["agreed_fee"] - projected_paid)

    if request.method == "POST":
        form = ReversePaymentForm(request.POST)
        if form.is_valid():
            try:
                reverse_payment(
                    payment=payment,
                    user=request.user,
                    reason=form.cleaned_data["reversal_reason"],
                )
            except ValidationError as exc:
                if getattr(exc, "message_dict", None):
                    for field, msgs in exc.message_dict.items():
                        form.add_error(
                            field if field in form.fields else None,
                            msgs[0] if msgs else "Invalid reversal.",
                        )
                else:
                    form.add_error(
                        None,
                        exc.messages[0] if getattr(exc, "messages", None) else exc,
                    )
            else:
                payment.refresh_from_db()
                summary_after = admission_financial_summary(admission)
                voided = payment_official_receipt(payment)
                if voided is not None:
                    messages.success(
                        request,
                        f"Payment {payment.payment_number} reversed. Official receipt "
                        f"{voided.receipt_number} marked VOID. Valid paid is now "
                        f"{format_inr(summary_after['total_paid'])}; outstanding "
                        f"{format_inr(summary_after['outstanding'])}. "
                        f"This corrects the recorded payment; it does not refund money.",
                    )
                else:
                    messages.success(
                        request,
                        f"Payment {payment.payment_number} reversed for "
                        f"{admission.admission_number}. Valid paid is now "
                        f"{format_inr(summary_after['total_paid'])}; outstanding "
                        f"{format_inr(summary_after['outstanding'])}. "
                        f"This is an accounting correction, not a refund.",
                    )
                return redirect("admission_detail", pk=admission.pk)
    else:
        form = ReversePaymentForm()

    context = {
        "page_title": f"Reverse Payment — {payment.payment_number}",
        "payment": payment,
        "admission": admission,
        "form": form,
        "summary": summary,
        "projected_paid": projected_paid,
        "projected_outstanding": projected_outstanding,
        "associated_receipt": associated_receipt,
        "projected_receipt_status": "VOID" if associated_receipt else None,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(
        request,
        "finance/reverse_payment.html",
        context,
        status=400 if request.method == "POST" and form.errors else 200,
    )


@login_required
@role_required(
    can_collect_payments,
    message="You do not have permission to collect payments.",
)
@require_http_methods(["GET", "POST"])
def collect_payment(request, admission_pk):
    admission = get_object_or_404(
        Admission.objects.select_related("course", "batch", "batch__faculty"),
        pk=admission_pk,
    )
    if admission.status != AdmissionStatus.ACTIVE:
        messages.error(request, "Payments cannot be recorded against cancelled admissions.")
        return redirect("admission_detail", pk=admission.pk)

    summary = admission_financial_summary(admission)
    if summary["outstanding"] <= 0 and summary["agreed_fee"] > 0:
        messages.info(request, "This admission is already fully paid.")
        return redirect("admission_detail", pk=admission.pk)
    if summary["agreed_fee"] == 0:
        messages.info(request, "No fee is due for this admission.")
        return redirect("admission_detail", pk=admission.pk)

    if request.method == "POST":
        form = CollectPaymentForm(
            request.POST,
            outstanding=summary["outstanding"],
        )
        if form.is_valid():
            try:
                payment = record_payment(
                    admission=admission,
                    amount=form.cleaned_data["amount"],
                    mode=form.cleaned_data["mode"],
                    payment_date=form.cleaned_data["payment_date"],
                    external_reference=form.cleaned_data.get("external_reference") or "",
                    remarks=form.cleaned_data.get("remarks") or "",
                    user=request.user,
                    idempotency_key=form.cleaned_data["idempotency_key"],
                )
            except ValidationError as exc:
                if getattr(exc, "message_dict", None):
                    for field, msgs in exc.message_dict.items():
                        form.add_error(
                            field if field in form.fields else None,
                            msgs[0] if msgs else "Invalid payment.",
                        )
                else:
                    form.add_error(
                        None,
                        exc.messages[0] if getattr(exc, "messages", None) else exc,
                    )
            else:
                from apps.finance.services import payment_official_receipt

                receipt = payment_official_receipt(payment)
                summary_after = admission_financial_summary(admission)
                if receipt is not None:
                    detail_url = reverse("receipt_detail", args=[receipt.pk])
                    messages.success(
                        request,
                        f"Payment {payment.payment_number} recorded for "
                        f"{admission.admission_number} ({format_inr(payment.amount)}). "
                        f"Official receipt {receipt.receipt_number}. "
                        f"Total paid {format_inr(summary_after['total_paid'])}; "
                        f"outstanding {format_inr(summary_after['outstanding'])}. "
                        f"View receipt: {detail_url}",
                    )
                else:
                    messages.success(
                        request,
                        f"Payment {payment.payment_number} recorded for "
                        f"{admission.admission_number} ({format_inr(payment.amount)}).",
                    )
                return redirect("admission_detail", pk=admission.pk)
    else:
        form = CollectPaymentForm(outstanding=summary["outstanding"])

    context = {
        "page_title": f"Collect Payment — {admission.admission_number}",
        "admission": admission,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(
        request,
        "finance/collect_payment.html",
        context,
        status=400 if request.method == "POST" and form.errors else 200,
    )


def _fee_change_queryset_for(user):
    qs = FeeChangeRequest.objects.select_related(
        "admission",
        "admission__course",
        "admission__batch",
        "requested_by",
        "reviewed_by",
    )
    if can_approve_fee_change(user):
        return qs
    # Counsellors see their own request history only.
    return qs.filter(requested_by=user)


@login_required
@role_required(
    can_view_fee_change_requests,
    message="You do not have permission to view fee-change requests.",
)
@require_http_methods(["GET"])
def fee_change_request_list(request):
    filter_form = FeeChangeListFilterForm(request.GET or None)
    queryset = _fee_change_queryset_for(request.user)
    if filter_form.is_valid():
        q = filter_form.cleaned_data.get("q") or ""
        status = filter_form.cleaned_data.get("status") or ""
        if q:
            queryset = queryset.filter(
                Q(admission__admission_number__icontains=q)
                | Q(admission__student_name__icontains=q)
            )
        if status:
            queryset = queryset.filter(status=status)
    queryset = queryset.order_by("-requested_at", "-id")
    page_obj = paginate_queryset(request, queryset, per_page=20)
    counts = fee_change_request_counts()
    if not can_approve_fee_change(request.user):
        own = FeeChangeRequest.objects.filter(requested_by=request.user)
        counts = {
            "pending": own.filter(status=FeeChangeRequestStatus.PENDING).count(),
            "approved": own.filter(status=FeeChangeRequestStatus.APPROVED).count(),
            "rejected": own.filter(status=FeeChangeRequestStatus.REJECTED).count(),
        }

    context = {
        "page_title": "Fee-change Requests",
        "page_obj": page_obj,
        "requests": page_obj.object_list,
        "filter_form": filter_form,
        "counts": counts,
        "result_count": page_obj.paginator.count,
        "format_inr": format_inr,
        "is_approver": can_approve_fee_change(request.user),
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_change_request_list.html", context)


@login_required
@role_required(
    can_request_fee_change,
    message="You do not have permission to request a fee change.",
)
@require_http_methods(["GET", "POST"])
def fee_change_request_create(request, admission_pk):
    admission = get_object_or_404(
        Admission.objects.select_related("course", "batch"),
        pk=admission_pk,
    )
    if admission.status != AdmissionStatus.ACTIVE:
        messages.error(request, "Fee changes are not allowed for cancelled admissions.")
        return redirect("admission_detail", pk=admission.pk)
    if not admission_has_financial_history(admission):
        messages.info(
            request,
            "Before the first payment, edit the agreed fee on the admission form.",
        )
        return redirect("admission_detail", pk=admission.pk)

    pending = pending_fee_change_for(admission)
    if pending:
        messages.info(
            request,
            "A pending fee-change request already exists for this admission.",
        )
        return redirect("fee_change_request_detail", pk=pending.pk)

    summary = admission_financial_summary(admission)
    if request.method == "POST":
        form = FeeChangeRequestForm(
            request.POST,
            current_fee=summary["agreed_fee"],
            total_paid=summary["total_paid"],
        )
        if form.is_valid():
            try:
                created = create_fee_change_request(
                    admission=admission,
                    proposed_agreed_fee=form.cleaned_data["proposed_agreed_fee"],
                    reason=form.cleaned_data["reason"],
                    user=request.user,
                )
            except ValidationError as exc:
                if getattr(exc, "message_dict", None):
                    for field, msgs in exc.message_dict.items():
                        form.add_error(
                            field if field in form.fields else None,
                            msgs[0] if msgs else "Invalid request.",
                        )
                else:
                    form.add_error(
                        None,
                        exc.messages[0] if getattr(exc, "messages", None) else exc,
                    )
            else:
                messages.success(
                    request,
                    f"Fee-change request submitted for {admission.admission_number}.",
                )
                return redirect("fee_change_request_detail", pk=created.pk)
    else:
        form = FeeChangeRequestForm(
            current_fee=summary["agreed_fee"],
            total_paid=summary["total_paid"],
        )

    context = {
        "page_title": f"Request Fee Change — {admission.admission_number}",
        "admission": admission,
        "form": form,
        "summary": summary,
        "format_inr": format_inr,
    }
    context.update(admission_permission_flags(request.user))
    return render(
        request,
        "finance/fee_change_request_form.html",
        context,
        status=400 if request.method == "POST" and form.errors else 200,
    )


def _user_may_view_fee_change(user, request_obj: FeeChangeRequest) -> bool:
    if can_approve_fee_change(user):
        return True
    return (
        can_request_fee_change(user)
        and request_obj.requested_by_id == user.pk
    )


@login_required
@role_required(
    can_view_fee_change_requests,
    message="You do not have permission to view fee-change requests.",
)
@require_http_methods(["GET"])
def fee_change_request_detail(request, pk):
    request_obj = get_object_or_404(
        FeeChangeRequest.objects.select_related(
            "admission",
            "admission__course",
            "admission__batch",
            "requested_by",
            "reviewed_by",
        ),
        pk=pk,
    )
    if not _user_may_view_fee_change(request.user, request_obj):
        messages.error(request, "You do not have permission to view this request.")
        return redirect("fee_change_request_list")

    admission = request_obj.admission
    summary = admission_financial_summary(admission)
    staleness = assess_fee_change_staleness(request_obj, admission)
    approve_form = FeeChangeReviewForm(require_remarks=False)
    reject_form = FeeChangeReviewForm(require_remarks=True)

    context = {
        "page_title": f"Fee-change Request #{request_obj.pk}",
        "fee_request": request_obj,
        "admission": admission,
        "summary": summary,
        "staleness": staleness,
        "approve_form": approve_form,
        "reject_form": reject_form,
        "format_inr": format_inr,
        "is_approver": can_approve_fee_change(request.user),
        "can_act": (
            can_approve_fee_change(request.user)
            and request_obj.status == FeeChangeRequestStatus.PENDING
            and request_obj.requested_by_id != request.user.pk
        ),
    }
    context.update(admission_permission_flags(request.user))
    return render(request, "finance/fee_change_request_detail.html", context)


@login_required
@role_required(
    can_approve_fee_change,
    message="You do not have permission to approve fee changes.",
)
@require_POST
def fee_change_request_approve(request, pk):
    request_obj = get_object_or_404(FeeChangeRequest, pk=pk)
    form = FeeChangeReviewForm(request.POST, require_remarks=False)
    if not form.is_valid():
        messages.error(request, "Could not approve: check the review remarks.")
        return redirect("fee_change_request_detail", pk=pk)
    try:
        approve_fee_change_request(
            request_obj=request_obj,
            reviewer=request.user,
            review_remarks=form.cleaned_data.get("review_remarks") or "",
        )
    except ValidationError as exc:
        messages.error(
            request,
            exc.messages[0] if getattr(exc, "messages", None) else str(exc),
        )
        return redirect("fee_change_request_detail", pk=pk)
    messages.success(
        request,
        f"Fee-change request #{pk} approved. Agreed fee updated.",
    )
    return redirect("fee_change_request_detail", pk=pk)


@login_required
@role_required(
    can_approve_fee_change,
    message="You do not have permission to reject fee changes.",
)
@require_POST
def fee_change_request_reject(request, pk):
    request_obj = get_object_or_404(FeeChangeRequest, pk=pk)
    form = FeeChangeReviewForm(request.POST, require_remarks=True)
    if not form.is_valid():
        messages.error(request, "A rejection reason is required.")
        return redirect("fee_change_request_detail", pk=pk)
    try:
        reject_fee_change_request(
            request_obj=request_obj,
            reviewer=request.user,
            review_remarks=form.cleaned_data["review_remarks"],
        )
    except ValidationError as exc:
        messages.error(
            request,
            exc.messages[0] if getattr(exc, "messages", None) else str(exc),
        )
        return redirect("fee_change_request_detail", pk=pk)
    messages.success(request, f"Fee-change request #{pk} rejected.")
    return redirect("fee_change_request_detail", pk=pk)
