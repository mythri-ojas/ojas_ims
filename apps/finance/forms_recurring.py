"""Forms for recurring expense templates (P018-B5)."""

from __future__ import annotations

from decimal import Decimal

from django import forms

from apps.finance.expenses import categories_for_expense_form, centres_for_expense_form
from apps.finance.models import RecurringExpense


class RecurringExpenseFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Search")
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses")] + list(RecurringExpense.Status.choices),
    )
    frequency = forms.ChoiceField(
        required=False,
        choices=[("", "All frequencies")] + list(RecurringExpense.Frequency.choices),
    )
    due = forms.ChoiceField(
        required=False,
        choices=[
            ("", "All due classes"),
            ("OVERDUE", "Overdue"),
            ("DUE_TODAY", "Due today"),
            ("UPCOMING", "Upcoming (30 days)"),
        ],
    )
    centre = forms.ModelChoiceField(queryset=None, required=False, empty_label="All centres")
    category = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All categories"
    )
    page_size = forms.ChoiceField(
        required=False,
        choices=[(10, "10"), (20, "20"), (50, "50")],
        initial=20,
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.fields:
            css = "form-select" if name != "q" else "form-control"
            self.fields[name].widget.attrs.setdefault("class", css)
        self.fields["centre"].queryset = centres_for_expense_form(user) if user else (
            RecurringExpense.objects.none()
        )
        self.fields["category"].queryset = categories_for_expense_form()


class RecurringExpenseForm(forms.Form):
    centre = forms.ModelChoiceField(queryset=None, required=True)
    category = forms.ModelChoiceField(queryset=None, required=True)
    title = forms.CharField(max_length=200)
    description = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 3}))
    vendor_name = forms.CharField(max_length=200)
    vendor_contact = forms.CharField(max_length=200, required=False)
    amount_type = forms.ChoiceField(choices=RecurringExpense.AmountType.choices)
    expected_amount = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
    )
    frequency = forms.ChoiceField(choices=RecurringExpense.Frequency.choices)
    custom_interval_days = forms.IntegerField(min_value=1, required=False)
    schedule_anchor_date = forms.DateField(
        required=True,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    start_date = forms.DateField(
        required=True,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    reason = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text="Required when revising amount, frequency, schedule, or end date.",
    )

    def __init__(self, *args, user=None, is_edit=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_edit = is_edit
        for name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            elif isinstance(field.widget, forms.Textarea):
                field.widget.attrs.setdefault("class", "form-control")
            else:
                field.widget.attrs.setdefault("class", "form-control")
        centres = centres_for_expense_form(user) if user else RecurringExpense.objects.none()
        self.fields["centre"].queryset = centres
        self.fields["category"].queryset = categories_for_expense_form()
        if is_edit:
            self.fields["centre"].disabled = True
            self.fields["reason"].required = False

    def clean(self):
        cleaned = super().clean()
        amount_type = cleaned.get("amount_type")
        expected = cleaned.get("expected_amount")
        frequency = cleaned.get("frequency")
        custom_days = cleaned.get("custom_interval_days")
        start = cleaned.get("start_date")
        end = cleaned.get("end_date")
        anchor = cleaned.get("schedule_anchor_date")

        if amount_type == RecurringExpense.AmountType.FIXED and expected is None:
            self.add_error("expected_amount", "Expected amount is required for fixed templates.")
        if frequency == RecurringExpense.Frequency.CUSTOM:
            if not custom_days:
                self.add_error(
                    "custom_interval_days",
                    "Custom interval (days) is required for CUSTOM frequency.",
                )
        elif custom_days:
            self.add_error(
                "custom_interval_days",
                "Custom interval applies only to CUSTOM frequency.",
            )
        if start and end and end < start:
            self.add_error("end_date", "End date cannot be before start date.")
        if start and not anchor:
            cleaned["schedule_anchor_date"] = start
        if self.is_edit:
            reason = (cleaned.get("reason") or "").strip()
            cleaned["reason"] = reason
        return cleaned

    def service_payload(self) -> tuple:
        cleaned = self.cleaned_data
        centre = cleaned["centre"]
        category = cleaned["category"]
        data = {
            "title": cleaned["title"],
            "description": cleaned.get("description") or "",
            "vendor_name": cleaned["vendor_name"],
            "vendor_contact": cleaned.get("vendor_contact") or "",
            "amount_type": cleaned["amount_type"],
            "expected_amount": cleaned.get("expected_amount"),
            "frequency": cleaned["frequency"],
            "custom_interval_days": cleaned.get("custom_interval_days"),
            "schedule_anchor_date": cleaned["schedule_anchor_date"],
            "start_date": cleaned["start_date"],
            "end_date": cleaned.get("end_date"),
        }
        return centre, category, data, (cleaned.get("reason") or "").strip()


class RecurringReasonForm(forms.Form):
    reason = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
        label="Reason",
    )


class RecurringGenerateForm(forms.Form):
    actual_amount = forms.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
    )
    amount_deviation_reason = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )
    expense_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "class": "form-control"}),
    )

    def __init__(self, *args, amount_type=None, expected_amount=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.amount_type = amount_type
        self.expected_amount = expected_amount
        for name, field in self.fields.items():
            if not isinstance(field.widget, forms.Textarea):
                field.widget.attrs.setdefault("class", "form-control")
        if amount_type == RecurringExpense.AmountType.VARIABLE:
            self.fields["actual_amount"].required = True
        elif expected_amount is not None:
            self.fields["actual_amount"].initial = expected_amount

    def clean(self):
        cleaned = super().clean()
        amount = cleaned.get("actual_amount")
        reason = (cleaned.get("amount_deviation_reason") or "").strip()
        cleaned["amount_deviation_reason"] = reason
        if self.amount_type == RecurringExpense.AmountType.VARIABLE:
            if amount is None:
                self.add_error("actual_amount", "Actual amount is required.")
        elif (
            self.expected_amount is not None
            and amount is not None
            and amount != self.expected_amount
            and not reason
        ):
            self.add_error(
                "amount_deviation_reason",
                "A reason is required when the amount differs from the fixed estimate.",
            )
        return cleaned
