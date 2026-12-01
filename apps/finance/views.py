from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.admissions.models import Admission
from common.choices import AdmissionStatus
from common.money import format_inr
from common.permissions import (
    admission_permission_flags,
    can_collect_payments,
    role_required,
)

from .forms import CollectPaymentForm
from .services import admission_financial_summary, record_payment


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
