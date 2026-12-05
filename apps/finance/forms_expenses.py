"""Expense draft forms (P018-B2)."""

from decimal import Decimal

from django import forms

from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment

STATUS_FILTER_VALUES = (
    "",
    Expense.ApprovalStatus.DRAFT,
    Expense.ApprovalStatus.PENDING_APPROVAL,
    Expense.ApprovalStatus.APPROVED,
    Expense.ApprovalStatus.REJECTED,
    Expense.ApprovalStatus.CANCELLED,
)


class ExpenseDraftForm(forms.Form):
    centre = forms.ModelChoiceField(queryset=None, required=True)
    category = forms.ModelChoiceField(queryset=None, required=True)
    title = forms.CharField(max_length=200)
    description = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))
    expense_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    due_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    vendor_name = forms.CharField(max_length=200)
    vendor_contact = forms.CharField(max_length=200, required=False)
    vendor_phone = forms.CharField(max_length=20, required=False)
    vendor_email = forms.EmailField(required=False)
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    supplier_gstin = forms.CharField(max_length=15, required=False)
    invoice_number = forms.CharField(max_length=64, required=False)
    invoice_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    taxable_amount = forms.DecimalField(
        max_digits=12, decimal_places=2, required=False
    )
    cgst_amount = forms.DecimalField(max_digits=12, decimal_places=2, required=False)
    sgst_amount = forms.DecimalField(max_digits=12, decimal_places=2, required=False)
    igst_amount = forms.DecimalField(max_digits=12, decimal_places=2, required=False)
    other_charges = forms.DecimalField(max_digits=12, decimal_places=2, required=False)
    invoice_total = forms.DecimalField(max_digits=12, decimal_places=2, required=False)
    documents_available = forms.BooleanField(required=False)
    missing_document_reason = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 2})
    )
    backdated_reason = forms.CharField(
        required=False, widget=forms.Textarea(attrs={"rows": 2})
    )
    funding_classification = forms.ChoiceField(
        choices=Expense.FundingClassification.choices,
        initial=Expense.FundingClassification.ORG_OBLIGATION,
    )
    is_capital = forms.BooleanField(required=False)
    incurred_by = forms.ModelChoiceField(queryset=None, required=False)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth import get_user_model

        from apps.finance.expenses import categories_for_expense_form, centres_for_expense_form

        User = get_user_model()
        centre_qs = centres_for_expense_form(user) if user else centres_for_expense_form(None)
        self.fields["centre"].queryset = centre_qs
        self.fields["category"].queryset = categories_for_expense_form()
        self.fields["incurred_by"].queryset = User.objects.filter(is_active=True).order_by(
            "username"
        )
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            else:
                field.widget.attrs.setdefault("class", "form-control")

    def cleaned_decimal_optional(self, name):
        value = self.cleaned_data.get(name)
        if value in (None, ""):
            return None
        return value

    def clean(self):
        cleaned = super().clean()
        if self.errors:
            return cleaned
        for key in (
            "taxable_amount",
            "cgst_amount",
            "sgst_amount",
            "igst_amount",
            "other_charges",
            "invoice_total",
        ):
            cleaned[key] = self.cleaned_decimal_optional(key)
        if not cleaned.get("documents_available"):
            cleaned["documents_available"] = False
        return cleaned

    def service_payload(self, *, business_date=None):
        data = self.cleaned_data.copy()
        centre = data.pop("centre")
        category = data.pop("category")
        incurred_by = data.pop("incurred_by", None)
        if incurred_by is not None:
            data["incurred_by"] = incurred_by
        if business_date is not None:
            data["business_date"] = business_date
        return centre, category, data


class ExpenseAttachmentForm(forms.Form):
    document_type = forms.ChoiceField(
        choices=ExpenseAttachment.DocumentType.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    file = forms.FileField(widget=forms.FileInput(attrs={"class": "form-control"}))


class ExpenseDecisionForm(forms.Form):
    remarks = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        label="Remarks",
    )


class ExpenseReasonForm(forms.Form):
    reason = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        label="Reason",
    )

    def __init__(self, *args, require_reason: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        self.require_reason = require_reason
        if not require_reason:
            self.fields["reason"].required = False

    def clean_reason(self):
        value = (self.cleaned_data.get("reason") or "").strip()
        if self.require_reason and not value:
            raise forms.ValidationError("A reason is required.")
        return value


PAYMENT_STATUS_FILTER_VALUES = (
    "",
    "UNPAID",
    "PARTIALLY_PAID",
    "FULLY_PAID",
)


class ExpensePaymentForm(forms.Form):
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    payment_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    mode = forms.ChoiceField(choices=ExpensePayment.Mode.choices)
    transaction_reference = forms.CharField(max_length=64, required=False)
    recipient = forms.CharField(max_length=200, required=False)
    remarks = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))
    backdate_reason = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, expense=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.expense = expense
        from apps.finance.fee_followups import business_today

        if not self.initial.get("payment_date"):
            self.fields["payment_date"].initial = business_today()
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            else:
                field.widget.attrs.setdefault("class", "form-control")


class ExpensePaymentReverseForm(forms.Form):
    reason = forms.CharField(widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}))

    def clean_reason(self):
        value = (self.cleaned_data.get("reason") or "").strip()
        if not value:
            raise forms.ValidationError("A reversal reason is required.")
        return value


class ExpenseListFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=120)
    status = forms.ChoiceField(
        required=False,
        choices=[(s, s.replace("_", " ").title() if s else "All statuses") for s in STATUS_FILTER_VALUES],
    )
    payment_status = forms.ChoiceField(
        required=False,
        choices=[
            (s, s.replace("_", " ").title() if s else "All payment statuses")
            for s in PAYMENT_STATUS_FILTER_VALUES
        ],
    )
    centre = forms.ModelChoiceField(queryset=None, required=False)
    page_size = forms.ChoiceField(
        choices=[("10", "10"), ("20", "20"), ("50", "50")],
        required=False,
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.finance.expenses import centres_for_expense_form

        self.fields["centre"].queryset = centres_for_expense_form(user)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            else:
                field.widget.attrs.setdefault("class", "form-control")