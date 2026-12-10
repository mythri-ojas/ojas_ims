import uuid
from decimal import Decimal

from django import forms
from django.utils import timezone

from apps.accounts.models import User
from apps.batches.models import Batch
from apps.courses.models import Course
from common.choices import (
    AdmissionPaymentStatus,
    FeeChangeRequestStatus,
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPriority,
    FeeFollowUpStatus,
    PaymentMode,
)
from common.permissions import can_assign_fee_followup

from .fee_followup_interactions import (
    get_current_payment_promise,
    latest_interaction_id,
)
from .fee_followups import eligible_owner_queryset, latest_assignment_history_id, latest_change_event_id
from .models import FeeFollowUp
from .services import normalize_external_reference, quantize_money

OPERATIONAL_INTERACTION_OUTCOMES = [
    (FeeFollowUpInteractionOutcome.CONTACTED, "Contacted"),
    (FeeFollowUpInteractionOutcome.NOT_REACHABLE, "Not Reachable"),
    (FeeFollowUpInteractionOutcome.PROMISED_TO_PAY, "Promised to Pay"),
    (FeeFollowUpInteractionOutcome.RESCHEDULED, "Rescheduled"),
    (FeeFollowUpInteractionOutcome.DISPUTED, "Disputed"),
]


class InitialPaymentForm(forms.Form):
    """Optional first payment on New Admission / conversion (authorized users only)."""

    collect_initial_payment = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(
            attrs={"class": "form-check-input", "id": "id_collect_initial_payment"}
        ),
    )
    amount = forms.DecimalField(
        required=False,
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": "0.01",
                "step": "0.01",
                "inputmode": "decimal",
                "id": "id_initial_amount",
            }
        ),
    )
    mode = forms.ChoiceField(
        required=False,
        choices=PaymentMode.choices,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_initial_mode"}),
    )
    external_reference = forms.CharField(
        required=False,
        max_length=64,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "autocomplete": "off",
                "placeholder": "UPI/UTR/RRN reference",
                "id": "id_initial_external_reference",
            }
        ),
    )
    remarks = forms.CharField(
        required=False,
        max_length=1000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2, "id": "id_initial_payment_remarks"}
        ),
    )
    idempotency_key = forms.CharField(
        required=False,
        max_length=64,
        widget=forms.HiddenInput(attrs={"id": "id_initial_idempotency_key"}),
    )

    def __init__(self, *args, agreed_fee=None, **kwargs):
        self.agreed_fee = agreed_fee
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.fields["idempotency_key"].initial = uuid.uuid4().hex
        if self.is_bound:
            for name, field in self.fields.items():
                if name in ("idempotency_key", "collect_initial_payment"):
                    continue
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"

    def clean_external_reference(self):
        return normalize_external_reference(self.cleaned_data.get("external_reference"))

    def clean_remarks(self):
        return (self.cleaned_data.get("remarks") or "").strip()

    def clean_idempotency_key(self):
        return (self.cleaned_data.get("idempotency_key") or "").strip()

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("collect_initial_payment"):
            cleaned["amount"] = None
            cleaned["mode"] = ""
            cleaned["external_reference"] = ""
            cleaned["remarks"] = ""
            cleaned["idempotency_key"] = cleaned.get("idempotency_key") or ""
            return cleaned

        key = cleaned.get("idempotency_key") or ""
        if not key:
            self.add_error(
                "idempotency_key",
                "Missing submission token. Reload and try again.",
            )

        amount = cleaned.get("amount")
        mode = cleaned.get("mode")
        reference = cleaned.get("external_reference") or ""
        if amount is None:
            self.add_error("amount", "Enter the initial payment amount.")
        else:
            try:
                amount = quantize_money(amount)
            except Exception:
                self.add_error("amount", "Enter a valid payment amount.")
                amount = None
            else:
                if amount <= 0:
                    self.add_error("amount", "Payment amount must be greater than zero.")
                elif self.agreed_fee is not None and amount > quantize_money(self.agreed_fee):
                    self.add_error(
                        "amount",
                        f"Amount exceeds agreed fee of ₹{quantize_money(self.agreed_fee)}.",
                    )
                else:
                    cleaned["amount"] = amount

        if not mode:
            self.add_error("mode", "Select a payment mode.")
        elif mode != PaymentMode.CASH and not reference:
            self.add_error(
                "external_reference",
                "Transaction reference is required for non-cash payments.",
            )
        return cleaned

    def payment_payload(self):
        """Return kwargs for record_payment, or None when not collecting."""
        if not self.cleaned_data.get("collect_initial_payment"):
            return None
        return {
            "amount": self.cleaned_data["amount"],
            "mode": self.cleaned_data["mode"],
            "payment_date": timezone.localdate(),
            "external_reference": self.cleaned_data.get("external_reference") or "",
            "remarks": self.cleaned_data.get("remarks") or "",
            "idempotency_key": self.cleaned_data["idempotency_key"],
        }


class CollectPaymentForm(forms.Form):
    amount = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": "0.01",
                "step": "0.01",
                "inputmode": "decimal",
            }
        ),
    )
    mode = forms.ChoiceField(
        choices=PaymentMode.choices,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_payment_mode"}),
    )
    external_reference = forms.CharField(
        required=False,
        max_length=64,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "autocomplete": "off",
                "placeholder": "UPI/UTR/RRN reference",
            }
        ),
    )
    payment_date = forms.DateField(
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    remarks = forms.CharField(
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )
    idempotency_key = forms.CharField(
        max_length=64,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, outstanding=None, **kwargs):
        self.outstanding = outstanding
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields["payment_date"].initial = today
        if not self.is_bound:
            self.fields["idempotency_key"].initial = uuid.uuid4().hex
        self.fields["amount"].widget.attrs["aria-required"] = "true"
        self.fields["mode"].widget.attrs["aria-required"] = "true"
        self.fields["payment_date"].widget.attrs["aria-required"] = "true"
        if self.outstanding is not None:
            self.fields["amount"].widget.attrs["max"] = str(self.outstanding)
        if self.is_bound:
            for name, field in self.fields.items():
                if name == "idempotency_key":
                    continue
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"
                    field.widget.attrs["aria-describedby"] = f"id_{name}_error"

    def clean_amount(self):
        value = self.cleaned_data.get("amount")
        try:
            amount = quantize_money(value)
        except Exception:
            raise forms.ValidationError("Enter a valid payment amount.")
        if amount <= 0:
            raise forms.ValidationError("Payment amount must be greater than zero.")
        if self.outstanding is not None and amount > self.outstanding:
            raise forms.ValidationError(
                f"Amount exceeds outstanding balance of ₹{self.outstanding}."
            )
        return amount

    def clean_external_reference(self):
        return normalize_external_reference(self.cleaned_data.get("external_reference"))

    def clean_remarks(self):
        return (self.cleaned_data.get("remarks") or "").strip()

    def clean_idempotency_key(self):
        key = (self.cleaned_data.get("idempotency_key") or "").strip()
        if not key:
            raise forms.ValidationError("Missing submission token. Reload and try again.")
        return key

    def clean(self):
        cleaned = super().clean()
        mode = cleaned.get("mode")
        reference = cleaned.get("external_reference") or ""
        if mode and mode != PaymentMode.CASH and not reference:
            self.add_error(
                "external_reference",
                "Transaction reference is required for non-cash payments.",
            )
        payment_date = cleaned.get("payment_date")
        today = timezone.localdate()
        if payment_date and payment_date > today:
            self.add_error("payment_date", "Payment date cannot be in the future.")
        elif payment_date and payment_date != today:
            self.add_error(
                "payment_date",
                "Only today's date is allowed until backdated payment rules are approved.",
            )
        return cleaned


class FeeChangeRequestForm(forms.Form):
    proposed_agreed_fee = forms.DecimalField(
        min_value=Decimal("0.00"),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": "0",
                "step": "0.01",
                "inputmode": "decimal",
                "id": "id_proposed_agreed_fee",
            }
        ),
    )
    reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "id": "id_fee_change_reason",
            }
        ),
    )

    def __init__(self, *args, current_fee=None, total_paid=None, **kwargs):
        self.current_fee = current_fee
        self.total_paid = total_paid
        super().__init__(*args, **kwargs)
        self.fields["proposed_agreed_fee"].widget.attrs["aria-required"] = "true"
        self.fields["reason"].widget.attrs["aria-required"] = "true"
        if self.total_paid is not None:
            self.fields["proposed_agreed_fee"].widget.attrs["min"] = str(
                quantize_money(self.total_paid)
            )
        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"
                    field.widget.attrs["aria-describedby"] = f"id_{name}_error"

    def clean_proposed_agreed_fee(self):
        value = self.cleaned_data.get("proposed_agreed_fee")
        try:
            proposed = quantize_money(value)
        except Exception:
            raise forms.ValidationError("Enter a valid proposed fee.")
        if proposed < Decimal("0.00"):
            raise forms.ValidationError("Proposed fee cannot be negative.")
        if self.current_fee is not None and proposed == quantize_money(self.current_fee):
            raise forms.ValidationError(
                "Proposed fee must differ from the current agreed fee."
            )
        if self.total_paid is not None and proposed < quantize_money(self.total_paid):
            raise forms.ValidationError(
                f"Proposed fee cannot be below net collected amount of "
                f"₹{quantize_money(self.total_paid)}."
            )
        return proposed

    def clean_reason(self):
        reason = (self.cleaned_data.get("reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A request reason is required.")
        return reason


class FeeChangeReviewForm(forms.Form):
    review_remarks = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "id": "id_review_remarks",
            }
        ),
    )

    def __init__(self, *args, require_remarks=False, **kwargs):
        self.require_remarks = require_remarks
        super().__init__(*args, **kwargs)
        if require_remarks:
            self.fields["review_remarks"].required = True
            self.fields["review_remarks"].widget.attrs["aria-required"] = "true"
        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"

    def clean_review_remarks(self):
        remarks = (self.cleaned_data.get("review_remarks") or "").strip()
        if self.require_remarks and not remarks:
            raise forms.ValidationError("A rejection reason is required.")
        return remarks


class ReversePaymentForm(forms.Form):
    reversal_reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "id": "id_reversal_reason",
            }
        ),
    )
    confirm_erroneous_entry = forms.BooleanField(
        required=True,
        widget=forms.CheckboxInput(
            attrs={
                "class": "form-check-input",
                "id": "id_confirm_erroneous_entry",
            }
        ),
        label=(
            "I confirm this reverses an erroneous payment entry and is not an "
            "actual refund to the student."
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reversal_reason"].widget.attrs["aria-required"] = "true"
        self.fields["confirm_erroneous_entry"].widget.attrs["aria-required"] = "true"
        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"

    def clean_reversal_reason(self):
        reason = (self.cleaned_data.get("reversal_reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A reversal reason is required.")
        return reason


class FeeChangeListFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Admission no. or student name",
                "aria-label": "Search fee-change requests",
            }
        ),
    )
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses")] + list(FeeChangeRequestStatus.choices),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()


class FeeDuesFilterForm(forms.Form):
    """GET filters for the Fee Dues outstanding workspace (P017-B1 / B2.5)."""

    q = forms.CharField(required=False, max_length=100)
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    batch = forms.ModelChoiceField(
        required=False,
        queryset=Batch.objects.none(),
        empty_label="All batches",
    )
    payment_status = forms.ChoiceField(
        required=False,
        choices=[
            ("", "All payment statuses"),
            (AdmissionPaymentStatus.UNPAID, "Unpaid"),
            (AdmissionPaymentStatus.PARTIALLY_PAID, "Partially Paid"),
        ],
    )
    due_category = forms.ChoiceField(
        required=False,
        choices=[
            ("all", "All Dues"),
            ("overdue", "Overdue"),
            ("due_today", "Due Today"),
            ("upcoming", "Upcoming"),
            ("unscheduled", "Unscheduled"),
            ("review", "Review Required"),
        ],
    )
    date_from = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    sort = forms.ChoiceField(
        required=False,
        choices=[
            ("outstanding_desc", "Outstanding (high to low)"),
            ("outstanding_asc", "Outstanding (low to high)"),
            ("student", "Student name"),
            ("admission_latest", "Latest admission"),
            ("admission_oldest", "Oldest admission"),
            ("overdue_oldest", "Oldest overdue due date"),
        ],
    )
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[("10", "10"), ("20", "20"), ("50", "50")],
        coerce=int,
        empty_value=20,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_fee_dues_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name", "id")
        self.fields["batch"].queryset = Batch.objects.select_related("course").order_by(
            "-start_date", "-id"
        )
        self.fields["course"].label_from_instance = (
            lambda c: c.name if c.is_active else f"{c.name} (inactive)"
        )
        self.fields["batch"].label_from_instance = (
            lambda b: f"{b.batch_number} — {b.course.name}"
        )
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Admission, student, mobile, email, or batch",
                "autocomplete": "off",
            }
        )
        for name in (
            "course",
            "batch",
            "payment_status",
            "due_category",
            "sort",
            "page_size",
        ):
            self.fields[name].widget.attrs["class"] = "form-select"
        for name in ("date_from", "date_to"):
            self.fields[name].widget.attrs["class"] = "form-control"
        self.fields["page_size"].initial = 20
        self.fields["sort"].initial = "outstanding_desc"
        self.fields["due_category"].initial = "all"

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or 20
        if page_size not in (10, 20, 50):
            return 20
        return page_size

    def clean_due_category(self):
        value = (self.cleaned_data.get("due_category") or "all").strip().lower()
        allowed = {
            "all",
            "overdue",
            "due_today",
            "upcoming",
            "unscheduled",
            "review",
        }
        if value not in allowed:
            return "all"
        return value

    def clean_sort(self):
        sort = self.cleaned_data.get("sort") or "outstanding_desc"
        allowed = {
            "outstanding_desc",
            "outstanding_asc",
            "student",
            "admission_latest",
            "admission_oldest",
            "overdue_oldest",
        }
        if sort not in allowed:
            return "outstanding_desc"
        return sort


class FeeScheduleHeaderForm(forms.Form):
    """Header fields for draft schedule create/revise (P017-B2.2)."""

    expected_outstanding = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.00"),
        widget=forms.HiddenInput(),
    )
    expected_previous_version = forms.IntegerField(
        required=False,
        min_value=1,
        widget=forms.HiddenInput(),
    )
    revision_reason = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "id": "id_revision_reason",
            }
        ),
    )
    remarks = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "id": "id_schedule_remarks",
            }
        ),
    )

    def __init__(self, *args, is_revision=False, **kwargs):
        self.is_revision = is_revision
        super().__init__(*args, **kwargs)
        if is_revision:
            self.fields["revision_reason"].required = True

    def clean_revision_reason(self):
        reason = (self.cleaned_data.get("revision_reason") or "").strip()
        if self.is_revision and not reason:
            raise forms.ValidationError("A revision reason is required.")
        return reason

    def clean_remarks(self):
        return (self.cleaned_data.get("remarks") or "").strip()


class FeeInstallmentForm(forms.Form):
    """One installment row in the draft schedule formset."""

    sequence = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm",
                "min": "1",
                "step": "1",
                "inputmode": "numeric",
            }
        ),
    )
    amount = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm installment-amount",
                "min": "0.01",
                "step": "0.01",
                "inputmode": "decimal",
            }
        ),
    )
    due_date = forms.DateField(
        widget=forms.DateInput(
            attrs={
                "class": "form-control form-control-sm installment-due-date",
                "type": "date",
            }
        ),
    )
    past_due_date_reason = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control form-control-sm installment-past-reason",
                "rows": 2,
            }
        ),
    )
    remarks = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm"}),
    )

    def clean_past_due_date_reason(self):
        return (self.cleaned_data.get("past_due_date_reason") or "").strip()

    def clean_remarks(self):
        return (self.cleaned_data.get("remarks") or "").strip()


def fee_installment_formset_factory(*, extra=1, min_num=1):
    return forms.formset_factory(
        FeeInstallmentForm,
        extra=extra,
        can_delete=True,
        min_num=min_num,
        validate_min=True,
    )


def build_installment_formset(data=None, *, initial=None, extra=1, min_num=1):
    factory = fee_installment_formset_factory(
        extra=extra if not initial else 0,
        min_num=min_num,
    )
    return factory(data=data, initial=initial, prefix="installments")


def _mark_bound_field_errors(form):
    if not form.is_bound:
        return
    for name, field in form.fields.items():
        css = field.widget.attrs.get("class", "")
        if form.errors.get(name):
            if "is-invalid" not in css.split():
                field.widget.attrs["class"] = f"{css} is-invalid".strip()
            field.widget.attrs["aria-invalid"] = "true"


class FeeFollowUpCreateForm(forms.Form):
    assigned_to = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "form-select", "id": "id_followup_assigned_to"}),
    )
    priority = forms.ChoiceField(
        choices=FeeFollowUpPriority.choices,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_followup_priority"}),
    )
    next_follow_up_date = forms.DateField(
        widget=forms.DateInput(
            attrs={"class": "form-control", "type": "date", "id": "id_followup_next_date"}
        ),
    )
    past_date_reason = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2, "id": "id_followup_past_reason"}
        ),
    )

    def __init__(self, *args, actor=None, admission=None, management_assign=False, **kwargs):
        self.actor = actor
        self.admission = admission
        self.management_assign = bool(management_assign)
        super().__init__(*args, **kwargs)
        self.fields["priority"].widget.attrs["aria-required"] = "true"
        self.fields["next_follow_up_date"].widget.attrs["aria-required"] = "true"
        if self.management_assign:
            self.fields["assigned_to"].queryset = eligible_owner_queryset()
            self.fields["assigned_to"].widget.attrs["aria-required"] = "true"
        else:
            del self.fields["assigned_to"]
        if not self.is_bound and not self.initial.get("next_follow_up_date"):
            self.fields["next_follow_up_date"].initial = timezone.localdate()
        _mark_bound_field_errors(self)

    def clean_past_date_reason(self):
        return (self.cleaned_data.get("past_date_reason") or "").strip()

    def resolved_assigned_to(self):
        if not self.is_valid():
            return None
        if self.management_assign:
            return self.cleaned_data["assigned_to"]
        return self.actor


class FeeFollowUpReassignForm(forms.Form):
    assigned_to = forms.ModelChoiceField(
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "form-select", "id": "id_reassign_assigned_to"}),
    )
    reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3, "id": "id_reassign_reason"}
        ),
    )
    expected_assignment_history_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, follow_up=None, **kwargs):
        self.follow_up = follow_up
        super().__init__(*args, **kwargs)
        qs = eligible_owner_queryset()
        if follow_up is not None and follow_up.assigned_to_id:
            qs = qs.exclude(pk=follow_up.assigned_to_id)
        self.fields["assigned_to"].queryset = qs
        self.fields["assigned_to"].widget.attrs["aria-required"] = "true"
        self.fields["reason"].widget.attrs["aria-required"] = "true"
        if follow_up is not None and not self.is_bound:
            self.fields["expected_assignment_history_id"].initial = (
                latest_assignment_history_id(follow_up)
            )
        _mark_bound_field_errors(self)

    def clean_reason(self):
        reason = (self.cleaned_data.get("reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A reassignment reason is required.")
        return reason


class FeeFollowUpUpdateForm(forms.Form):
    priority = forms.ChoiceField(
        choices=FeeFollowUpPriority.choices,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_update_priority"}),
    )
    next_follow_up_date = forms.DateField(
        widget=forms.DateInput(
            attrs={"class": "form-control", "type": "date", "id": "id_update_next_date"}
        ),
    )
    past_date_reason = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2, "id": "id_update_past_reason"}
        ),
    )
    expected_change_event_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, follow_up=None, **kwargs):
        self.follow_up = follow_up
        super().__init__(*args, **kwargs)
        if follow_up is not None and not self.is_bound:
            self.initial.setdefault("priority", follow_up.priority)
            self.initial.setdefault("next_follow_up_date", follow_up.next_follow_up_date)
            self.fields["expected_change_event_id"].initial = latest_change_event_id(
                follow_up
            )
        self.fields["priority"].widget.attrs["aria-required"] = "true"
        self.fields["next_follow_up_date"].widget.attrs["aria-required"] = "true"
        _mark_bound_field_errors(self)

    def clean_past_date_reason(self):
        return (self.cleaned_data.get("past_date_reason") or "").strip()


class FeeFollowUpInteractionForm(forms.Form):
    contact_method = forms.ChoiceField(
        choices=FeeFollowUpContactMethod.choices,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_interaction_method"}),
    )
    outcome = forms.ChoiceField(
        choices=OPERATIONAL_INTERACTION_OUTCOMES,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_interaction_outcome"}),
    )
    remarks = forms.CharField(
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3, "id": "id_interaction_remarks"}
        ),
    )
    next_follow_up_date = forms.DateField(
        widget=forms.DateInput(
            attrs={
                "class": "form-control",
                "type": "date",
                "id": "id_interaction_next_date",
            }
        ),
    )
    past_next_date_reason = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "id": "id_interaction_past_next_reason",
            }
        ),
    )
    promised_payment_date = forms.DateField(
        required=False,
        widget=forms.DateInput(
            attrs={
                "class": "form-control",
                "type": "date",
                "id": "id_interaction_promised_date",
            }
        ),
    )
    promised_payment_amount = forms.DecimalField(
        required=False,
        min_value=Decimal("0.01"),
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": "0.01",
                "step": "0.01",
                "inputmode": "decimal",
                "id": "id_interaction_promised_amount",
            }
        ),
    )
    past_promised_date_reason = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "id": "id_interaction_past_promise_reason",
            }
        ),
    )
    replace_current_promise = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(
            attrs={"class": "form-check-input", "id": "id_interaction_replace_promise"}
        ),
    )
    expected_current_promise_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_assignment_history_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_change_event_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_latest_interaction_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    idempotency_key = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"id": "id_interaction_idempotency_key"}),
    )

    def __init__(self, *args, follow_up=None, **kwargs):
        self.follow_up = follow_up
        super().__init__(*args, **kwargs)
        for name in ("contact_method", "outcome", "remarks", "next_follow_up_date"):
            self.fields[name].widget.attrs["aria-required"] = "true"
        if follow_up is not None and not self.is_bound:
            self.fields["next_follow_up_date"].initial = (
                follow_up.next_follow_up_date or timezone.localdate()
            )
            current = get_current_payment_promise(follow_up)
            self.fields["expected_current_promise_id"].initial = (
                current.pk if current else None
            )
            self.fields["expected_assignment_history_id"].initial = (
                latest_assignment_history_id(follow_up)
            )
            self.fields["expected_change_event_id"].initial = latest_change_event_id(
                follow_up
            )
            self.fields["expected_latest_interaction_id"].initial = latest_interaction_id(
                follow_up
            )
            self.fields["idempotency_key"].initial = uuid.uuid4().hex
        elif not self.is_bound:
            self.fields["idempotency_key"].initial = uuid.uuid4().hex
        _mark_bound_field_errors(self)

    def clean_remarks(self):
        remarks = (self.cleaned_data.get("remarks") or "").strip()
        if not remarks:
            raise forms.ValidationError("Remarks are required for every interaction.")
        return remarks

    def clean_past_next_date_reason(self):
        return (self.cleaned_data.get("past_next_date_reason") or "").strip()

    def clean_past_promised_date_reason(self):
        return (self.cleaned_data.get("past_promised_date_reason") or "").strip()

    def clean_idempotency_key(self):
        return (self.cleaned_data.get("idempotency_key") or "").strip()

    def clean(self):
        cleaned = super().clean()
        outcome = cleaned.get("outcome")
        if outcome == FeeFollowUpInteractionOutcome.PROMISED_TO_PAY:
            if not cleaned.get("promised_payment_date"):
                self.add_error(
                    "promised_payment_date",
                    "A promised payment date is required for Promised to Pay.",
                )
        else:
            if cleaned.get("promised_payment_date"):
                self.add_error(
                    "promised_payment_date",
                    "Promised payment date is only valid for Promised to Pay.",
                )
            if cleaned.get("promised_payment_amount") is not None:
                self.add_error(
                    "promised_payment_amount",
                    "Promised payment amount is only valid for Promised to Pay.",
                )
        return cleaned


class PaymentPromiseCancellationForm(forms.Form):
    reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3, "id": "id_cancel_promise_reason"}
        ),
    )
    expected_current_promise_id = forms.IntegerField(
        widget=forms.HiddenInput(),
    )
    expected_assignment_history_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, follow_up=None, current_promise=None, **kwargs):
        self.follow_up = follow_up
        self.current_promise = current_promise
        super().__init__(*args, **kwargs)
        self.fields["reason"].widget.attrs["aria-required"] = "true"
        if not self.is_bound:
            if current_promise is not None:
                self.fields["expected_current_promise_id"].initial = current_promise.pk
            if follow_up is not None:
                self.fields["expected_assignment_history_id"].initial = (
                    latest_assignment_history_id(follow_up)
                )
        _mark_bound_field_errors(self)

    def clean_reason(self):
        reason = (self.cleaned_data.get("reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A cancellation reason is required.")
        return reason


class FeeFollowUpInteractionCorrectionForm(forms.Form):
    corrected_contact_method = forms.ChoiceField(
        required=False,
        choices=[("", "— No change —")] + list(FeeFollowUpContactMethod.choices),
        widget=forms.Select(
            attrs={"class": "form-select", "id": "id_correction_contact_method"}
        ),
    )
    corrected_remarks = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3, "id": "id_correction_remarks"}
        ),
    )
    correction_reason = forms.CharField(
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2, "id": "id_correction_reason"}
        ),
    )
    expected_latest_interaction_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, interaction=None, follow_up=None, **kwargs):
        self.interaction = interaction
        self.follow_up = follow_up
        super().__init__(*args, **kwargs)
        self.fields["correction_reason"].widget.attrs["aria-required"] = "true"
        if follow_up is not None and not self.is_bound:
            self.fields["expected_latest_interaction_id"].initial = latest_interaction_id(
                follow_up
            )
        _mark_bound_field_errors(self)

    def clean_correction_reason(self):
        reason = (self.cleaned_data.get("correction_reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A correction reason is required.")
        return reason

    def clean_corrected_remarks(self):
        return (self.cleaned_data.get("corrected_remarks") or "").strip()

    def clean(self):
        cleaned = super().clean()
        method = (cleaned.get("corrected_contact_method") or "").strip()
        remarks = (cleaned.get("corrected_remarks") or "").strip()
        if not method and not remarks:
            raise forms.ValidationError(
                "Provide a corrected contact method and/or corrected remarks."
            )
        return cleaned


FEE_FOLLOWUP_CLOSURE_FRESHNESS_FIELDS = (
    "expected_assignment_history_id",
    "expected_change_event_id",
    "expected_interaction_id",
    "expected_current_promise_id",
)


def _set_closure_freshness_initial(form, follow_up):
    if follow_up is None or form.is_bound:
        return
    current_promise = get_current_payment_promise(follow_up)
    form.fields["expected_assignment_history_id"].initial = latest_assignment_history_id(
        follow_up
    )
    form.fields["expected_change_event_id"].initial = latest_change_event_id(follow_up)
    form.fields["expected_interaction_id"].initial = latest_interaction_id(follow_up)
    form.fields["expected_current_promise_id"].initial = (
        current_promise.pk if current_promise else None
    )


REOPEN_RESOLUTION_PATH_NEW = "new"
REOPEN_RESOLUTION_PATH_EXISTING = "existing"
REOPEN_RESOLUTION_PATH_WITHOUT = "without"

REOPEN_RESOLUTION_PATH_CHOICES = [
    (REOPEN_RESOLUTION_PATH_NEW, "Create a new follow-up"),
    (
        REOPEN_RESOLUTION_PATH_EXISTING,
        "Acknowledge an existing open follow-up",
    ),
    (REOPEN_RESOLUTION_PATH_WITHOUT, "Resolve without creating a follow-up"),
]


class FeeFollowUpClosureRequestForm(forms.Form):
    reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3, "id": "id_closure_request_reason"}
        ),
    )
    expected_assignment_history_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_change_event_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_interaction_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_current_promise_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    idempotency_key = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"id": "id_closure_request_idempotency_key"}),
    )

    def __init__(self, *args, follow_up=None, **kwargs):
        self.follow_up = follow_up
        super().__init__(*args, **kwargs)
        self.fields["reason"].widget.attrs["aria-required"] = "true"
        if not self.is_bound:
            self.fields["idempotency_key"].initial = uuid.uuid4().hex
        _set_closure_freshness_initial(self, follow_up)
        _mark_bound_field_errors(self)

    def clean_reason(self):
        reason = (self.cleaned_data.get("reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A closure request reason is required.")
        return reason

    def clean_idempotency_key(self):
        return (self.cleaned_data.get("idempotency_key") or "").strip()


class FeeFollowUpClosureApprovalForm(forms.Form):
    decision_reason = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2, "id": "id_closure_approval_remarks"}
        ),
    )
    expected_request_id = forms.IntegerField(widget=forms.HiddenInput())
    expected_assignment_history_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_change_event_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_interaction_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_current_promise_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    shown_outstanding = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control tabular-nums",
                "id": "id_closure_shown_outstanding",
                "readonly": "readonly",
                "tabindex": "-1",
            }
        ),
    )

    def __init__(self, *args, follow_up=None, closure_request=None, **kwargs):
        self.follow_up = follow_up
        self.closure_request = closure_request
        super().__init__(*args, **kwargs)
        if closure_request is not None and not self.is_bound:
            self.fields["expected_request_id"].initial = closure_request.pk
        _set_closure_freshness_initial(self, follow_up)
        _mark_bound_field_errors(self)

    def clean_decision_reason(self):
        return (self.cleaned_data.get("decision_reason") or "").strip()


class FeeFollowUpClosureRejectionForm(forms.Form):
    decision_reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3, "id": "id_closure_reject_reason"}
        ),
    )
    expected_request_id = forms.IntegerField(widget=forms.HiddenInput())
    expected_assignment_history_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_change_event_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_interaction_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_current_promise_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, follow_up=None, closure_request=None, **kwargs):
        self.follow_up = follow_up
        self.closure_request = closure_request
        super().__init__(*args, **kwargs)
        self.fields["decision_reason"].widget.attrs["aria-required"] = "true"
        if closure_request is not None and not self.is_bound:
            self.fields["expected_request_id"].initial = closure_request.pk
        _set_closure_freshness_initial(self, follow_up)
        _mark_bound_field_errors(self)

    def clean_decision_reason(self):
        reason = (self.cleaned_data.get("decision_reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A rejection reason is required.")
        return reason


class FeeFollowUpClosureWithdrawalForm(forms.Form):
    withdrawal_reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3, "id": "id_closure_withdraw_reason"}
        ),
    )
    expected_request_id = forms.IntegerField(widget=forms.HiddenInput())
    expected_assignment_history_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_change_event_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_interaction_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    expected_current_promise_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, follow_up=None, closure_request=None, **kwargs):
        self.follow_up = follow_up
        self.closure_request = closure_request
        super().__init__(*args, **kwargs)
        self.fields["withdrawal_reason"].widget.attrs["aria-required"] = "true"
        if closure_request is not None and not self.is_bound:
            self.fields["expected_request_id"].initial = closure_request.pk
        _set_closure_freshness_initial(self, follow_up)
        _mark_bound_field_errors(self)

    def clean_withdrawal_reason(self):
        reason = (self.cleaned_data.get("withdrawal_reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A withdrawal reason is required.")
        return reason


class FeeFollowUpReopenResolutionForm(forms.Form):
    resolution_path = forms.ChoiceField(
        choices=REOPEN_RESOLUTION_PATH_CHOICES,
        widget=forms.Select(
            attrs={"class": "form-select", "id": "id_reopen_resolution_path"}
        ),
    )
    reason = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3, "id": "id_reopen_resolution_reason"}
        ),
    )
    assigned_to = forms.ModelChoiceField(
        required=False,
        queryset=User.objects.none(),
        widget=forms.Select(attrs={"class": "form-select", "id": "id_reopen_assigned_to"}),
    )
    priority = forms.ChoiceField(
        required=False,
        choices=FeeFollowUpPriority.choices,
        widget=forms.Select(attrs={"class": "form-select", "id": "id_reopen_priority"}),
    )
    next_follow_up_date = forms.DateField(
        required=False,
        widget=forms.DateInput(
            attrs={"class": "form-control", "type": "date", "id": "id_reopen_next_date"}
        ),
    )
    past_date_reason = forms.CharField(
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2, "id": "id_reopen_past_reason"}
        ),
    )
    existing_follow_up_id = forms.ModelChoiceField(
        required=False,
        queryset=FeeFollowUp.objects.none(),
        label="Existing open follow-up",
        widget=forms.Select(attrs={"class": "form-select", "id": "id_reopen_existing_fu"}),
    )
    expected_review_id = forms.IntegerField(
        required=False,
        widget=forms.HiddenInput(),
    )
    idempotency_key = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"id": "id_reopen_idempotency_key"}),
    )

    def __init__(self, *args, review=None, actor=None, **kwargs):
        self.review = review
        self.actor = actor
        self.management_assign = bool(actor and can_assign_fee_followup(actor))
        super().__init__(*args, **kwargs)
        self.fields["reason"].widget.attrs["aria-required"] = "true"
        self.fields["resolution_path"].widget.attrs["aria-required"] = "true"
        if review is not None:
            self.fields["existing_follow_up_id"].queryset = FeeFollowUp.objects.filter(
                admission_id=review.admission_id,
                status=FeeFollowUpStatus.OPEN,
            ).order_by("-created_at", "-id")
        if self.management_assign:
            self.fields["assigned_to"].queryset = eligible_owner_queryset()
            self.fields["assigned_to"].widget.attrs["aria-required"] = "true"
        else:
            del self.fields["assigned_to"]
        if not self.is_bound:
            self.fields["idempotency_key"].initial = uuid.uuid4().hex
            self.fields["priority"].initial = FeeFollowUpPriority.MEDIUM
            self.fields["next_follow_up_date"].initial = timezone.localdate()
            if review is not None:
                self.fields["expected_review_id"].initial = review.pk
        _mark_bound_field_errors(self)

    def resolved_assigned_to(self):
        if not self.is_valid():
            return None
        if self.management_assign:
            return self.cleaned_data["assigned_to"]
        return self.actor

    def clean_reason(self):
        reason = (self.cleaned_data.get("reason") or "").strip()
        if not reason:
            raise forms.ValidationError("A resolution reason is required.")
        return reason

    def clean_past_date_reason(self):
        return (self.cleaned_data.get("past_date_reason") or "").strip()

    def clean_idempotency_key(self):
        return (self.cleaned_data.get("idempotency_key") or "").strip()

    def clean(self):
        cleaned = super().clean()
        path = cleaned.get("resolution_path")
        if path == REOPEN_RESOLUTION_PATH_NEW:
            if "assigned_to" in self.fields and not cleaned.get("assigned_to"):
                self.add_error("assigned_to", "Select who will own the new follow-up.")
            if not cleaned.get("priority"):
                self.add_error("priority", "Priority is required for a new follow-up.")
            if not cleaned.get("next_follow_up_date"):
                self.add_error(
                    "next_follow_up_date",
                    "Next follow-up date is required for a new follow-up.",
                )
        elif path == REOPEN_RESOLUTION_PATH_EXISTING:
            if not cleaned.get("existing_follow_up_id"):
                self.add_error(
                    "existing_follow_up_id",
                    "Select the open follow-up to acknowledge.",
                )
        return cleaned
