"""Forms for faculty compensation entitlements (P019-B2)."""

from django import forms

from apps.batches.models import Batch

from .faculty_compensation_agreements import get_scoped_agreements
from .models import FacultyCompensationAgreement


class FacultyCompensationEntitlementForm(forms.Form):
    agreement = forms.ModelChoiceField(
        queryset=FacultyCompensationAgreement.objects.none(),
        label="Active configuration",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    period_start = forms.DateField(
        label="Period start",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    period_end = forms.DateField(
        label="Period end",
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    batch = forms.ModelChoiceField(
        required=False,
        queryset=Batch.objects.none(),
        label="Batch (optional scope)",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    notes = forms.CharField(
        required=False,
        label="Remarks",
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )

    def __init__(self, *args, user=None, instance=None, **kwargs):
        self.user = user
        self.instance = instance
        super().__init__(*args, **kwargs)
        agreements = FacultyCompensationAgreement.objects.none()
        if user is not None:
            agreements = get_scoped_agreements(user).filter(
                status=FacultyCompensationAgreement.Status.ACTIVE
            )
        if instance is not None:
            agreements = FacultyCompensationAgreement.objects.filter(
                pk__in=set(agreements.values_list("pk", flat=True))
                | {instance.agreement_id}
            )
            self.fields["agreement"].disabled = True
            self.initial.setdefault("agreement", instance.agreement_id)
            self.initial.setdefault("period_start", instance.period_start)
            self.initial.setdefault("period_end", instance.period_end)
            self.initial.setdefault("batch", instance.batch_id)
            self.initial.setdefault("notes", instance.notes)
        self.fields["agreement"].queryset = agreements.order_by(
            "faculty_name_snapshot", "course_name_snapshot", "id"
        )
        # Batches limited to those matching selected agreements' faculty/course.
        faculty_ids = set(agreements.values_list("faculty_id", flat=True))
        course_ids = set(agreements.values_list("course_id", flat=True))
        batches = Batch.objects.filter(
            faculty_id__in=faculty_ids or [-1],
            course_id__in=course_ids or [-1],
        ).order_by("-start_date", "batch_number")
        if instance is not None and instance.batch_id:
            batches = Batch.objects.filter(
                pk__in=set(batches.values_list("pk", flat=True)) | {instance.batch_id}
            ).order_by("-start_date", "batch_number")
        self.fields["batch"].queryset = batches


class FacultyCompensationEntitlementFilterForm(forms.Form):
    q = forms.CharField(
        required=False,
        label="Search",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "FCE number, faculty, course",
            }
        ),
    )
    status = forms.ChoiceField(
        required=False,
        label="Status",
        choices=(
            ("", "All statuses"),
            ("DRAFT", "Draft"),
            ("PENDING_APPROVAL", "Pending approval"),
            ("APPROVED", "Approved"),
            ("REJECTED", "Rejected"),
            ("CANCELLED", "Cancelled"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    scheme = forms.ChoiceField(
        required=False,
        label="Model",
        choices=(
            ("", "All models"),
            ("FIXED", "Fixed amount"),
            ("PERCENT_COLLECTIONS", "Percent of collections"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    settlement_status = forms.ChoiceField(
        required=False,
        label="Settlement",
        choices=(
            ("", "All settlements"),
            ("UNPAID", "Unpaid"),
            ("PARTIALLY_PAID", "Partially paid"),
            ("FULLY_PAID", "Fully paid"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    outstanding_only = forms.BooleanField(
        required=False,
        label="Outstanding only",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    page_size = forms.ChoiceField(
        required=False,
        choices=(("10", "10"), ("20", "20"), ("50", "50")),
        initial="20",
        label="Page size",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
