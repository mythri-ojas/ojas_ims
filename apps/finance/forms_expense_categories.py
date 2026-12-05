from django import forms
from django.core.exceptions import ValidationError as DjangoValidationError

from .expense_categories import (
    DESCRIPTION_MAX_LENGTH,
    NAME_MAX_LENGTH,
    SEARCH_MAX_LENGTH,
    normalize_category_fields,
)


class ExpenseCategoryForm(forms.Form):
    name = forms.CharField(
        max_length=NAME_MAX_LENGTH,
        required=True,
        label="Category name",
    )
    code = forms.CharField(
        max_length=32,
        required=False,
        label="Category code",
    )
    description = forms.CharField(
        required=False,
        label="Description",
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def __init__(self, *args, **kwargs):
        self.instance = kwargs.pop("instance", None)
        kwargs.setdefault("auto_id", "id_expense_category_%s")
        super().__init__(*args, **kwargs)
        self.fields["name"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "e.g. Office Rent",
                "autocomplete": "off",
                "maxlength": str(NAME_MAX_LENGTH),
                "aria-required": "true",
            }
        )
        self.fields["code"].widget.attrs.update(
            {
                "class": "form-control text-uppercase",
                "placeholder": "Optional, e.g. RENT",
                "autocomplete": "off",
                "maxlength": "32",
            }
        )
        self.fields["description"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Optional notes",
                "maxlength": str(DESCRIPTION_MAX_LENGTH),
            }
        )
        if self.instance is not None:
            self.fields["name"].initial = self.instance.name
            self.fields["code"].initial = self.instance.code or ""
            self.fields["description"].initial = self.instance.description or ""
        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"
                    field.widget.attrs["aria-describedby"] = f"{field.widget.attrs.get('id', name)}_error"

    def clean(self):
        cleaned = super().clean()
        try:
            normalized = normalize_category_fields(
                name=cleaned.get("name", ""),
                code=cleaned.get("code"),
                description=cleaned.get("description", ""),
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "error_dict"):
                for field, errors in exc.error_dict.items():
                    for error in errors:
                        self.add_error(field, error)
            else:
                self.add_error(None, exc)
            return cleaned
        cleaned["name"] = normalized.name
        cleaned["code"] = normalized.code
        cleaned["description"] = normalized.description
        return cleaned


class ExpenseCategoryListFilterForm(forms.Form):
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
        kwargs.setdefault("auto_id", "id_expense_cat_%s")
        super().__init__(*args, **kwargs)
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Search name or code",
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
