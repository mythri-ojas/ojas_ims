from django import forms

from .models import Course


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ["name", "course_code", "is_active"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter course name",
                    "autocomplete": "off",
                    "maxlength": "100",
                }
            ),
            "course_code": forms.TextInput(
                attrs={
                    "class": "form-control text-uppercase",
                    "placeholder": "e.g. PY",
                    "autocomplete": "off",
                    "maxlength": "2",
                }
            ),
            "is_active": forms.CheckboxInput(
                attrs={"class": "form-check-input"},
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].widget.attrs["aria-required"] = "true"
        self.fields["course_code"].widget.attrs["aria-required"] = "true"
        self.fields["is_active"].required = False
        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"
                    field.widget.attrs["aria-describedby"] = f"id_{name}_error"

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if len(name) < 2:
            raise forms.ValidationError("Enter a course name with at least two characters.")
        qs = Course.objects.filter(name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("A course with this name already exists.")
        return name

    def clean_course_code(self):
        code = (self.cleaned_data.get("course_code") or "").strip().upper()
        if len(code) != 2 or not code.isalpha():
            raise forms.ValidationError("Enter a two-letter course code (A–Z).")
        qs = Course.objects.filter(course_code__iexact=code)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("A course with this code already exists.")
        return code


class CourseListFilterForm(forms.Form):
    STATUS_CHOICES = (
        ("", "All statuses"),
        ("active", "Active"),
        ("inactive", "Inactive"),
    )

    q = forms.CharField(required=False, max_length=100)
    status = forms.ChoiceField(required=False, choices=STATUS_CHOICES)
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[("10", "10"), ("20", "20"), ("50", "50")],
        coerce=int,
        empty_value=20,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_course_%s")
        super().__init__(*args, **kwargs)
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Search course name",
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
