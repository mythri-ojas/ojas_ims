"""Forms for faculty compensation agreement configuration (P019-B1)."""

from django import forms

from apps.core.models import Centre
from apps.courses.models import Course
from apps.faculty.models import Faculty

from .faculty_compensation_agreements import centres_for_agreement_form
from .models import FacultyCompensationAgreement

SCHEME_CHOICES = (
    (FacultyCompensationAgreement.Scheme.FIXED, "Fixed amount"),
    (
        FacultyCompensationAgreement.Scheme.PERCENT_COLLECTIONS,
        "Percent of attributed collections",
    ),
)


class FacultyCompensationAgreementForm(forms.Form):
    faculty = forms.ModelChoiceField(
        queryset=Faculty.objects.none(),
        label="Faculty",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    course = forms.ModelChoiceField(
        queryset=Course.objects.none(),
        label="Course",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    centre = forms.ModelChoiceField(
        queryset=Centre.objects.none(),
        label="Centre",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    scheme = forms.ChoiceField(
        choices=SCHEME_CHOICES,
        label="Compensation model",
        widget=forms.Select(attrs={"class": "form-select", "id": "id_fca_scheme"}),
    )
    fixed_amount = forms.DecimalField(
        required=False,
        max_digits=12,
        decimal_places=2,
        label="Fixed amount (₹)",
        widget=forms.NumberInput(
            attrs={"class": "form-control", "step": "0.01", "min": "0.01"}
        ),
    )
    percent_rate = forms.DecimalField(
        required=False,
        max_digits=5,
        decimal_places=2,
        label="Percentage rate (%)",
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.01",
                "max": "100",
            }
        ),
    )
    effective_from = forms.DateField(
        label="Effective from",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    effective_to = forms.DateField(
        required=False,
        label="Effective to (optional)",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    notes = forms.CharField(
        required=False,
        label="Remarks",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )
    reason = forms.CharField(
        required=False,
        label="Revision / lifecycle reason",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )

    def __init__(self, *args, user=None, instance=None, **kwargs):
        self.user = user
        self.instance = instance
        super().__init__(*args, **kwargs)
        faculty_qs = Faculty.objects.filter(is_active=True).order_by("name", "id")
        course_qs = Course.objects.filter(is_active=True).order_by("name", "id")
        centre_qs = (
            centres_for_agreement_form(user)
            if user is not None
            else Centre.objects.none()
        )

        if instance is not None:
            faculty_qs = Faculty.objects.filter(
                pk__in=set(faculty_qs.values_list("pk", flat=True)) | {instance.faculty_id}
            ).order_by("name", "id")
            course_qs = Course.objects.filter(
                pk__in=set(course_qs.values_list("pk", flat=True)) | {instance.course_id}
            ).order_by("name", "id")
            centre_qs = Centre.objects.filter(
                pk__in=set(centre_qs.values_list("pk", flat=True)) | {instance.centre_id}
            ).order_by("name", "id")
            self.fields["faculty"].disabled = True
            self.fields["course"].disabled = True
            self.fields["centre"].disabled = True
            self.initial.setdefault("faculty", instance.faculty_id)
            self.initial.setdefault("course", instance.course_id)
            self.initial.setdefault("centre", instance.centre_id)
            self.initial.setdefault("scheme", instance.scheme)
            self.initial.setdefault("fixed_amount", instance.fixed_amount)
            self.initial.setdefault("percent_rate", instance.percent_rate)
            self.initial.setdefault("effective_from", instance.effective_from)
            self.initial.setdefault("effective_to", instance.effective_to)
            self.initial.setdefault("notes", instance.notes)

        self.fields["faculty"].queryset = faculty_qs
        self.fields["course"].queryset = course_qs
        self.fields["centre"].queryset = centre_qs


class FacultyCompensationAgreementFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Search",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Faculty, course, centre, or FCA number",
            }
        ),
    )
    scheme = forms.ChoiceField(
        required=False,
        label="Model",
        choices=(("", "All models"),) + SCHEME_CHOICES,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    status = forms.ChoiceField(
        required=False,
        label="Status",
        choices=(
            ("", "All statuses"),
            ("DRAFT", "Draft"),
            ("ACTIVE", "Active"),
            ("CANCELLED", "Cancelled"),
            ("SUPERSEDED", "Superseded"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    centre = forms.ModelChoiceField(
        required=False,
        queryset=Centre.objects.none(),
        label="Centre",
        empty_label="All centres",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    page_size = forms.ChoiceField(
        required=False,
        choices=(("10", "10"), ("20", "20"), ("50", "50")),
        initial="20",
        label="Page size",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields["centre"].queryset = centres_for_agreement_form(user)
        else:
            self.fields["centre"].queryset = Centre.objects.none()
