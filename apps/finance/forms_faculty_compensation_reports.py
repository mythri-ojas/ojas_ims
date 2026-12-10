"""Forms for faculty compensation reports (P019-B5)."""

from __future__ import annotations

from django import forms

from apps.core.centre_memberships import get_authorized_centres
from apps.core.models import Centre
from apps.finance.expense_report_periods import DEFAULT_PERIOD, PERIOD_CHOICES
from apps.finance.models import FacultyCompensationPayout


REPORT_CHOICES = (
    ("overview", "Overview"),
    ("faculty", "Faculty-wise"),
    ("batch", "Batch-wise"),
    ("course", "Course-wise"),
    ("centre", "Centre-wise"),
    ("monthly", "Monthly"),
    ("scheme", "Compensation model"),
    ("payment_mode", "Payment mode"),
    ("reversals", "Reversals"),
    ("contribution", "Batch contribution"),
)


class FacultyCompensationReportFilterForm(forms.Form):
    report = forms.ChoiceField(choices=REPORT_CHOICES, initial="overview")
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
    centre = forms.ModelChoiceField(
        queryset=None, required=False, empty_label="All centres"
    )
    scheme = forms.ChoiceField(
        required=False,
        choices=(
            ("", "All models"),
            ("FIXED", "Fixed amount"),
            ("PERCENT_COLLECTIONS", "Percent of collections"),
        ),
    )
    mode = forms.ChoiceField(
        required=False,
        choices=[("", "All modes")] + list(FacultyCompensationPayout.Mode.choices),
    )
    batch_id = forms.IntegerField(required=False, min_value=1)

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        centres = (
            get_authorized_centres(user).filter(is_active=True)
            if user
            else Centre.objects.none()
        )
        self.fields["centre"].queryset = centres.order_by("name")
        for field in self.fields.values():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs.setdefault("class", "form-select")
            elif not isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.setdefault("class", "form-control")
