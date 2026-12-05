from django import forms
from django.core.exceptions import ValidationError as DjangoValidationError

from .centres import (
    ADDRESS_MAX_LENGTH,
    CITY_MAX_LENGTH,
    CODE_MAX_LENGTH,
    NAME_MAX_LENGTH,
    PHONE_MAX_LENGTH,
    POSTAL_MAX_LENGTH,
    SEARCH_MAX_LENGTH,
    STATE_MAX_LENGTH,
    normalize_centre_fields,
)


class CentreForm(forms.Form):
    code = forms.CharField(max_length=CODE_MAX_LENGTH, required=True, label="Centre code")
    name = forms.CharField(max_length=NAME_MAX_LENGTH, required=True, label="Centre name")
    address = forms.CharField(
        max_length=ADDRESS_MAX_LENGTH, required=False, label="Address"
    )
    city = forms.CharField(max_length=CITY_MAX_LENGTH, required=False, label="City")
    state = forms.CharField(max_length=STATE_MAX_LENGTH, required=False, label="State")
    postal_code = forms.CharField(
        max_length=POSTAL_MAX_LENGTH, required=False, label="Postal code"
    )
    phone = forms.CharField(max_length=PHONE_MAX_LENGTH, required=False, label="Phone")
    email = forms.EmailField(required=False, label="Email")

    def __init__(self, *args, **kwargs):
        self.instance = kwargs.pop("instance", None)
        kwargs.setdefault("auto_id", "id_centre_%s")
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            css = "form-control"
            if name == "code":
                css += " text-uppercase"
            field.widget.attrs.update({"class": css, "autocomplete": "off"})
        self.fields["code"].widget.attrs["maxlength"] = str(CODE_MAX_LENGTH)
        self.fields["name"].widget.attrs.update(
            {"maxlength": str(NAME_MAX_LENGTH), "aria-required": "true"}
        )
        if self.instance is not None:
            self.fields["code"].initial = self.instance.code
            self.fields["name"].initial = self.instance.name
            self.fields["address"].initial = self.instance.address or ""
            self.fields["city"].initial = self.instance.city or ""
            self.fields["state"].initial = self.instance.state or ""
            self.fields["postal_code"].initial = self.instance.postal_code or ""
            self.fields["phone"].initial = self.instance.phone or ""
            self.fields["email"].initial = self.instance.email or ""
        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name) and "is-invalid" not in css.split():
                    field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"

    def clean(self):
        cleaned = super().clean()
        try:
            normalized = normalize_centre_fields(
                code=cleaned.get("code", ""),
                name=cleaned.get("name", ""),
                address=cleaned.get("address", ""),
                city=cleaned.get("city", ""),
                state=cleaned.get("state", ""),
                postal_code=cleaned.get("postal_code", ""),
                phone=cleaned.get("phone", ""),
                email=cleaned.get("email", ""),
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "error_dict"):
                for field, errors in exc.error_dict.items():
                    for error in errors:
                        self.add_error(field, error)
            else:
                self.add_error(None, exc)
            return cleaned
        cleaned.update(
            {
                "code": normalized.code,
                "name": normalized.name,
                "address": normalized.address,
                "city": normalized.city,
                "state": normalized.state,
                "postal_code": normalized.postal_code,
                "phone": normalized.phone,
                "email": normalized.email,
            }
        )
        return cleaned


class CentreListFilterForm(forms.Form):
    STATUS_CHOICES = (
        ("", "All statuses"),
        ("active", "Active"),
        ("inactive", "Inactive"),
    )

    q = forms.CharField(required=False, max_length=SEARCH_MAX_LENGTH)
    status = forms.ChoiceField(required=False, choices=STATUS_CHOICES)
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[("10", "10"), ("20", "20"), ("50", "50")],
        coerce=int,
        empty_value=20,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_centre_filter_%s")
        super().__init__(*args, **kwargs)
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Search name, code, or city",
                "autocomplete": "off",
            }
        )
        self.fields["status"].widget.attrs["class"] = "form-select"
        self.fields["page_size"].widget.attrs["class"] = "form-select"
        self.fields["page_size"].initial = 20

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or 20
        if page_size not in (10, 20, 50):
            return 20
        return page_size
