from django import forms

from apps.courses.models import Course
from common.choices import EnquiryStatus
from common.permissions import (
    ENQUIRY_RESTRICTED_STATUSES,
    can_convert_enquiries,
)

from .models import Enquiry, EnquiryFollowUp


def _status_choices_for_user(user, *, current_status=None, exclude_new=False):
    choices = []
    allow_restricted = can_convert_enquiries(user) if user is not None else True
    for value, label in EnquiryStatus.choices:
        if exclude_new and value == EnquiryStatus.NEW:
            continue
        if value in ENQUIRY_RESTRICTED_STATUSES and not allow_restricted:
            if current_status != value:
                continue
        choices.append((value, label))
    return choices


class EnquiryForm(forms.ModelForm):
    class Meta:
        model = Enquiry
        fields = [
            "candidate_name",
            "mobile",
            "course",
            "source",
            "status",
            "remarks",
            "next_follow_up_at",
            "next_follow_up_action",
            "assigned_to",
        ]
        widgets = {
            "candidate_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter candidate full name",
                    "autocomplete": "name",
                    "maxlength": "150",
                }
            ),
            "mobile": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "10-digit mobile number",
                    "inputmode": "numeric",
                    "autocomplete": "tel-national",
                    "maxlength": "10",
                    "pattern": "[6-9][0-9]{9}",
                }
            ),
            "course": forms.Select(attrs={"class": "form-select"}),
            "source": forms.Select(attrs={"class": "form-select"}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "remarks": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Optional notes from the conversation",
                }
            ),
            "next_follow_up_at": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "next_follow_up_action": forms.Select(attrs={"class": "form-select"}),
            "assigned_to": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.filter(is_active=True).order_by(
            "name"
        )
        self.fields["course"].empty_label = "Select Course"
        self.fields["remarks"].required = False
        self.fields["next_follow_up_at"].required = False
        self.fields["next_follow_up_action"].required = False
        self.fields["assigned_to"].required = False
        self.fields["assigned_to"].queryset = self.fields[
            "assigned_to"
        ].queryset.filter(is_active=True).order_by("first_name", "username")
        self.fields["assigned_to"].empty_label = "Assign to me"
        self.fields["next_follow_up_at"].input_formats = [
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
        ]
        for required_name in ("candidate_name", "mobile", "course"):
            self.fields[required_name].widget.attrs["aria-required"] = "true"
        current_status = self.instance.status if self.instance.pk else None
        self.fields["status"].choices = _status_choices_for_user(
            user,
            current_status=current_status,
        )

        if not self.instance.pk:
            self.fields["status"].initial = Enquiry._meta.get_field("status").default

        # datetime-local inputs need a compact value without timezone suffix.
        if self.instance.pk and self.instance.next_follow_up_at:
            self.initial["next_follow_up_at"] = (
                self.instance.next_follow_up_at.strftime("%Y-%m-%dT%H:%M")
            )

        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"
                    field.widget.attrs["aria-describedby"] = f"id_{name}_error"

    def clean_candidate_name(self):
        name = self.cleaned_data["candidate_name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("Enter the candidate's full name.")
        return name

    def clean_mobile(self):
        mobile = str(self.cleaned_data["mobile"]).strip()
        return mobile

    def clean_status(self):
        status = self.cleaned_data["status"]
        if (
            status in ENQUIRY_RESTRICTED_STATUSES
            and self.user is not None
            and not can_convert_enquiries(self.user)
        ):
            raise forms.ValidationError(
                "Only Manager, Admin, or Director can set Converted/Closed."
            )
        return status


class EnquiryFollowUpForm(forms.ModelForm):
    class Meta:
        model = EnquiryFollowUp
        fields = [
            "action",
            "remarks",
            "status_after",
            "next_follow_up_at",
            "next_follow_up_action",
        ]
        widgets = {
            "action": forms.Select(attrs={"class": "form-select"}),
            "remarks": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "What was discussed / next steps",
                }
            ),
            "status_after": forms.Select(attrs={"class": "form-select"}),
            "next_follow_up_at": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "next_follow_up_action": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, enquiry=None, user=None, **kwargs):
        self.enquiry = enquiry
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields["remarks"].required = True
        self.fields["next_follow_up_at"].required = False
        self.fields["next_follow_up_action"].required = False
        self.fields["next_follow_up_at"].input_formats = [
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
        ]
        current_status = enquiry.status if enquiry is not None else None
        self.fields["status_after"].choices = _status_choices_for_user(
            user,
            current_status=current_status,
            exclude_new=True,
        )
        if enquiry is not None and enquiry.status != EnquiryStatus.NEW:
            self.fields["status_after"].initial = enquiry.status

        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"
                    field.widget.attrs["aria-describedby"] = f"id_{name}_error"

    def clean_status_after(self):
        status_after = self.cleaned_data["status_after"]
        if (
            status_after in ENQUIRY_RESTRICTED_STATUSES
            and self.user is not None
            and not can_convert_enquiries(self.user)
        ):
            raise forms.ValidationError(
                "Only Manager, Admin, or Director can set Converted/Closed."
            )
        return status_after

    def clean(self):
        cleaned = super().clean()
        status_after = cleaned.get("status_after")
        next_follow_up_at = cleaned.get("next_follow_up_at")
        next_follow_up_action = cleaned.get("next_follow_up_action")

        open_statuses = {
            EnquiryStatus.CONTACTED,
            EnquiryStatus.FOLLOW_UP,
            EnquiryStatus.INTERESTED,
        }
        if status_after in open_statuses and not next_follow_up_at:
            self.add_error(
                "next_follow_up_at",
                "Set a next follow-up date for open enquiries.",
            )
        if next_follow_up_at and not next_follow_up_action:
            self.add_error(
                "next_follow_up_action",
                "Choose the planned next follow-up action.",
            )
        return cleaned
