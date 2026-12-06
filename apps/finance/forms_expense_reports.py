"""Forms for expense reports and advanced register filters (P018-B6)."""

from __future__ import annotations

from django import forms

from apps.finance.expense_report_periods import DEFAULT_PERIOD, PERIOD_CHOICES
from apps.finance.expenses import categories_for_expense_form, centres_for_expense_form
from apps.finance.models import Expense, ExpensePayment


class AdvancedExpenseFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=120, label="Search")
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses")] + list(Expense.ApprovalStatus.choices),
    )
    payment_status = forms.ChoiceField(
        required=False,
        choices=[
            ("", "All payment statuses"),
            ("UNPAID", "Unpaid"),
            ("PARTIALLY_PAID", "Partially paid"),
            ("FULLY_PAID", "Fully paid"),
        ],
    )
    centre = forms.ModelChoiceField(queryset=None, required=False, empty_label="All centres")
    category = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All categories"
    )
    funding_classification = forms.ChoiceField(
        required=False,
        choices=[("", "All classifications")] + list(Expense.FundingClassification.choices),
    )
    vendor = forms.CharField(required=False, max_length=200)
    expense_date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    expense_date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    payment_mode = forms.ChoiceField(
        required=False,
        choices=[("", "Any payment mode")] + list(ExpensePayment.Mode.choices),
        help_text="Matches expenses with at least one valid POSTED payment in this mode.",
    )
    origin = forms.ChoiceField(
        required=False,
        choices=[
            ("", "All origins"),
            ("RECURRING", "From recurring"),
            ("NON_RECURRING", "Non-recurring"),
        ],
    )
    page_size = forms.ChoiceField(
        required=False,
        choices=[("10", "10"), ("20", "20"), ("50", "50")],
        initial="20",
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["centre"].queryset = centres_for_expense_form(user) if user else (
            Expense.objects.none()
        )
        self.fields["category"].queryset = categories_for_expense_form()
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            else:
                field.widget.attrs.setdefault("class", "form-control")

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get("expense_date_from")
        end = cleaned.get("expense_date_to")
        if start and end and end < start:
            self.add_error("expense_date_to", "End date cannot be before start date.")
        return cleaned


class ExpenseReportFilterForm(forms.Form):
    period = forms.ChoiceField(choices=PERIOD_CHOICES, initial=DEFAULT_PERIOD)
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    centre = forms.ModelChoiceField(queryset=None, required=False, empty_label="All centres")
    category = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All categories"
    )
    funding_classification = forms.ChoiceField(
        required=False,
        choices=[("", "All classifications")] + list(Expense.FundingClassification.choices),
    )
    report = forms.ChoiceField(
        required=False,
        choices=[
            ("overview", "Financial overview"),
            ("category", "Category-wise"),
            ("centre", "Centre-wise"),
            ("monthly", "Monthly analysis"),
            ("vendor", "Vendor-wise"),
            ("payables", "Outstanding payables"),
            ("payment_mode", "Payment mode"),
            ("approval", "Approval status"),
            ("reversals", "Reversal register"),
            ("reimbursement", "Employee reimbursement"),
            ("retrospective", "Retrospective recognition"),
            ("recurring", "Recurring expenses"),
        ],
        initial="overview",
    )
    payable_kind = forms.ChoiceField(
        required=False,
        choices=[
            ("", "All payables"),
            ("VENDOR", "Vendor"),
            ("REIMBURSEMENT", "Reimbursement"),
            ("RETROSPECTIVE", "Retrospective recognition"),
        ],
    )
    payment_status = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Unpaid + partial"),
            ("UNPAID", "Unpaid"),
            ("PARTIALLY_PAID", "Partially paid"),
        ],
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["centre"].queryset = centres_for_expense_form(user) if user else (
            Expense.objects.none()
        )
        self.fields["category"].queryset = categories_for_expense_form()
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            else:
                field.widget.attrs.setdefault("class", "form-control")
