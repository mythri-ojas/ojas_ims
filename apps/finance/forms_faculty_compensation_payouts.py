"""Forms for faculty compensation payouts (P019-B4)."""

from django import forms

from .models import FacultyCompensationPayout


class FacultyCompensationPayoutForm(forms.Form):
    amount = forms.DecimalField(
        min_value=0.01,
        max_digits=12,
        decimal_places=2,
        label="Payment amount",
        widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
    )
    mode = forms.ChoiceField(
        choices=FacultyCompensationPayout.Mode.choices,
        label="Payment mode",
        widget=forms.Select(attrs={"class": "form-select", "id": "id_fcpay_mode"}),
    )
    transaction_reference = forms.CharField(
        required=False,
        max_length=64,
        label="Transaction reference",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    payment_date = forms.DateField(
        label="Actual payment date",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    backdate_reason = forms.CharField(
        required=False,
        label="Backdate reason",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )
    remarks = forms.CharField(
        required=False,
        label="Remarks",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )
    idempotency_key = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
    )


class FacultyCompensationPayoutReverseForm(forms.Form):
    reason = forms.CharField(
        label="Reversal reason",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )


class FacultyCompensationPayoutFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Search",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "FCPAY number, faculty, entitlement",
            }
        ),
    )
    status = forms.ChoiceField(
        required=False,
        label="Status",
        choices=(
            ("", "All statuses"),
            ("POSTED", "Posted"),
            ("REVERSED", "Reversed"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    mode = forms.ChoiceField(
        required=False,
        label="Mode",
        choices=(("", "All modes"),) + tuple(FacultyCompensationPayout.Mode.choices),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    page_size = forms.ChoiceField(
        required=False,
        choices=(("10", "10"), ("20", "20"), ("50", "50")),
        initial="20",
        label="Page size",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
