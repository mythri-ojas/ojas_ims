import uuid
from decimal import Decimal, InvalidOperation

from django import forms
from django.utils import timezone

from common.choices import PaymentMode

from .services import normalize_external_reference, quantize_money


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
