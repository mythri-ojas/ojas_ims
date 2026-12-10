from django import forms
from django.db.models import Q

from apps.courses.models import Course
from common.choices import FacultyType
from common.validators import validate_indian_mobile

from .models import Faculty


class FacultyForm(forms.ModelForm):
    courses = forms.ModelMultipleChoiceField(
        queryset=Course.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Course expertise",
    )

    class Meta:
        model = Faculty
        fields = [
            "name",
            "mobile",
            "alternate_mobile",
            "email",
            "qualification",
            "experience_years",
            "faculty_type",
            "joining_date",
            "address",
            "remarks",
            "is_active",
            "courses",
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter faculty name",
                    "autocomplete": "name",
                    "maxlength": "100",
                }
            ),
            "mobile": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "10-digit mobile",
                    "inputmode": "numeric",
                    "autocomplete": "tel",
                    "maxlength": "10",
                }
            ),
            "alternate_mobile": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Optional alternate mobile",
                    "inputmode": "numeric",
                    "maxlength": "10",
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Optional email",
                    "autocomplete": "email",
                }
            ),
            "qualification": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Qualification",
                    "maxlength": "100",
                }
            ),
            "experience_years": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0",
                    "max": "80",
                    "placeholder": "Years",
                }
            ),
            "faculty_type": forms.Select(attrs={"class": "form-select"}),
            "joining_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"},
            ),
            "address": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "Optional address",
                }
            ),
            "remarks": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "Internal remarks",
                }
            ),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["faculty_type"].choices = [("", "Select type")] + list(
            FacultyType.choices
        )
        self.fields["faculty_type"].required = False
        self.fields["is_active"].required = False
        self.fields["experience_years"].required = False
        self.fields["name"].widget.attrs["aria-required"] = "true"
        self.fields["mobile"].widget.attrs["aria-required"] = "true"

        active = Course.objects.filter(is_active=True)
        if self.instance.pk:
            # Keep already-linked inactive courses selectable so edits do not
            # silently drop historical expertise relationships.
            linked_ids = self.instance.courses.values_list("pk", flat=True)
            self.fields["courses"].queryset = (
                Course.objects.filter(Q(is_active=True) | Q(pk__in=linked_ids))
                .order_by("name", "id")
                .distinct()
            )
        else:
            self.fields["courses"].queryset = active.order_by("name", "id")

        self.fields["courses"].label_from_instance = self._course_label
        self.fields["courses"].widget.attrs["class"] = "form-check-input"

        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"
                    field.widget.attrs["aria-describedby"] = f"id_{name}_error"

    @staticmethod
    def _course_label(course):
        if course.is_active:
            return course.name
        return f"{course.name} (inactive)"

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if len(name) < 2:
            raise forms.ValidationError(
                "Enter a faculty name with at least two characters."
            )
        return name

    def clean_mobile(self):
        mobile = (self.cleaned_data.get("mobile") or "").strip()
        validate_indian_mobile(mobile)
        return mobile

    def clean_alternate_mobile(self):
        value = (self.cleaned_data.get("alternate_mobile") or "").strip()
        if not value:
            return ""
        validate_indian_mobile(value)
        return value

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip()

    def clean_qualification(self):
        return (self.cleaned_data.get("qualification") or "").strip()

    def clean_address(self):
        address = (self.cleaned_data.get("address") or "").strip()
        if len(address) > 500:
            raise forms.ValidationError("Address must be 500 characters or fewer.")
        return address

    def clean_remarks(self):
        remarks = (self.cleaned_data.get("remarks") or "").strip()
        if len(remarks) > 1000:
            raise forms.ValidationError("Remarks must be 1000 characters or fewer.")
        return remarks

    def clean_experience_years(self):
        value = self.cleaned_data.get("experience_years")
        if value is None or value == "":
            return None
        try:
            years = int(value)
        except (TypeError, ValueError):
            raise forms.ValidationError("Enter experience as a whole number of years.")
        if years < 0 or years > 80:
            raise forms.ValidationError("Enter experience as years from 0 to 80.")
        return years


class FacultyListFilterForm(forms.Form):
    STATUS_CHOICES = (
        ("", "All statuses"),
        ("active", "Active"),
        ("inactive", "Inactive"),
    )

    q = forms.CharField(required=False, max_length=100)
    status = forms.ChoiceField(required=False, choices=STATUS_CHOICES)
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    faculty_type = forms.ChoiceField(
        required=False,
        choices=[("", "All types")] + list(FacultyType.choices),
    )
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[("10", "10"), ("20", "20"), ("50", "50")],
        coerce=int,
        empty_value=20,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_faculty_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name", "id")
        self.fields["course"].label_from_instance = self._course_label
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Search name, mobile, or email",
                "autocomplete": "off",
            }
        )
        for name in ("status", "course", "faculty_type", "page_size"):
            self.fields[name].widget.attrs["class"] = "form-select"
        self.fields["page_size"].initial = 20

    @staticmethod
    def _course_label(course):
        if course.is_active:
            return course.name
        return f"{course.name} (inactive)"

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or 20
        if page_size not in (10, 20, 50):
            return 20
        return page_size
