from decimal import Decimal, InvalidOperation

from django import forms
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils import timezone

from apps.batches.models import Batch
from apps.courses.models import Course
from apps.enquiries.models import Enquiry
from common.choices import AdmissionStatus, BatchStatus, EnquiryStatus
from common.validators import validate_indian_mobile

from .models import Admission
from .services import active_enrolment_count, assert_batch_eligible


class AdmissionForm(forms.ModelForm):
    class Meta:
        model = Admission
        fields = [
            "student_name",
            "mobile",
            "email",
            "qualification",
            "batch",
            "admission_date",
            "agreed_fee",
            "remarks",
            "enquiry",
        ]
        widgets = {
            "student_name": forms.TextInput(
                attrs={"class": "form-control", "autocomplete": "name"}
            ),
            "mobile": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "inputmode": "numeric",
                    "maxlength": "10",
                    "autocomplete": "tel",
                }
            ),
            "email": forms.EmailInput(
                attrs={"class": "form-control", "autocomplete": "email"}
            ),
            "qualification": forms.TextInput(attrs={"class": "form-control"}),
            "batch": forms.Select(attrs={"class": "form-select", "id": "id_admission_batch"}),
            "admission_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "agreed_fee": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": "0",
                    "step": "0.01",
                    "inputmode": "decimal",
                }
            ),
            "remarks": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "Optional remarks",
                }
            ),
            "enquiry": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        creating = not self.instance.pk

        eligible = Batch.objects.filter(
            status__in=[BatchStatus.SCHEDULED, BatchStatus.ONGOING]
        ).select_related("course", "faculty")
        if self.instance.pk and self.instance.batch_id:
            self.fields["batch"].queryset = (
                Batch.objects.filter(Q(pk__in=eligible) | Q(pk=self.instance.batch_id))
                .select_related("course", "faculty")
                .order_by("-start_date", "-id")
                .distinct()
            )
        else:
            self.fields["batch"].queryset = eligible.order_by("-start_date", "-id")
        self.fields["batch"].label_from_instance = self._batch_label

        self.fields["email"].required = False
        self.fields["qualification"].required = False
        self.fields["remarks"].required = False
        self.fields["enquiry"].required = False
        self.fields["enquiry"].queryset = Enquiry.objects.exclude(
            status__in=[EnquiryStatus.CLOSED, EnquiryStatus.NOT_INTERESTED]
        ).order_by("-created_at", "-id")
        if creating:
            self.fields["enquiry"].queryset = self.fields["enquiry"].queryset.exclude(
                status=EnquiryStatus.CONVERTED
            )
            self.fields["admission_date"].initial = timezone.localdate()
        elif self.instance.enquiry_id:
            self.fields["enquiry"].queryset = (
                Enquiry.objects.filter(
                    Q(pk__in=self.fields["enquiry"].queryset) | Q(pk=self.instance.enquiry_id)
                )
                .order_by("-created_at", "-id")
                .distinct()
            )
            self.fields["enquiry"].disabled = True

        for name in ("student_name", "mobile", "batch", "admission_date", "agreed_fee"):
            self.fields[name].widget.attrs["aria-required"] = "true"

        self._fee_locked = False
        if self.instance.pk:
            from apps.finance.services import admission_has_financial_history

            if admission_has_financial_history(self.instance):
                self._fee_locked = True
                self.fields["agreed_fee"].disabled = True
                self.fields["agreed_fee"].help_text = (
                    "Agreed fee is locked after payment. Counsellors must submit a "
                    "fee-change request for Admin/Director approval."
                )

        if self.is_bound:
            for name, field in self.fields.items():
                css = field.widget.attrs.get("class", "")
                if self.errors.get(name):
                    if "is-invalid" not in css.split():
                        field.widget.attrs["class"] = f"{css} is-invalid".strip()
                    field.widget.attrs["aria-invalid"] = "true"
                    field.widget.attrs["aria-describedby"] = f"id_{name}_error"

    @staticmethod
    def _batch_label(batch):
        enrolled = active_enrolment_count(batch)
        cap = (
            f"{enrolled}/{batch.max_capacity}"
            if batch.max_capacity is not None
            else f"{enrolled} enrolled"
        )
        return (
            f"{batch.batch_number} — {batch.course.name} "
            f"({batch.get_status_display()}, {cap})"
        )

    def clean_student_name(self):
        name = (self.cleaned_data.get("student_name") or "").strip()
        if len(name) < 2:
            raise forms.ValidationError("Enter the student name (at least two characters).")
        return name

    def clean_mobile(self):
        mobile = (self.cleaned_data.get("mobile") or "").strip()
        validate_indian_mobile(mobile)
        return mobile

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip()

    def clean_qualification(self):
        return (self.cleaned_data.get("qualification") or "").strip()

    def clean_remarks(self):
        remarks = (self.cleaned_data.get("remarks") or "").strip()
        if len(remarks) > 1000:
            raise forms.ValidationError("Remarks must be 1000 characters or fewer.")
        return remarks

    def clean_agreed_fee(self):
        if getattr(self, "_fee_locked", False):
            return self.instance.agreed_fee
        value = self.cleaned_data.get("agreed_fee")
        try:
            fee = Decimal(value)
        except (InvalidOperation, TypeError):
            raise forms.ValidationError("Enter a valid agreed fee.")
        if fee < 0:
            raise forms.ValidationError("Agreed fee cannot be negative.")
        return fee.quantize(Decimal("0.01"))

    def clean_enquiry(self):
        enquiry = self.cleaned_data.get("enquiry")
        if not enquiry:
            return None
        if self.instance.pk and self.instance.enquiry_id == enquiry.pk:
            return enquiry
        if Admission.objects.filter(enquiry=enquiry).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This enquiry is already linked to an admission.")
        if enquiry.status == EnquiryStatus.CONVERTED:
            raise forms.ValidationError("This enquiry is already converted.")
        return enquiry

    def clean(self):
        cleaned = super().clean()
        batch = cleaned.get("batch")
        enquiry = cleaned.get("enquiry")
        if batch:
            keep_historical = bool(
                self.instance.pk and self.instance.batch_id == batch.pk
            )
            try:
                assert_batch_eligible(
                    batch,
                    exclude_admission_pk=self.instance.pk if self.instance.pk else None,
                    allow_historical=keep_historical,
                )
            except DjangoValidationError as exc:
                if getattr(exc, "message_dict", None):
                    for key, messages in exc.message_dict.items():
                        self.add_error(
                            key if key in self.fields else "batch",
                            messages[0] if messages else "Invalid batch.",
                        )
                else:
                    self.add_error(
                        "batch",
                        exc.messages[0] if getattr(exc, "messages", None) else exc,
                    )
            cleaned["course"] = batch.course
            if enquiry and enquiry.course_id != batch.course_id:
                self.add_error(
                    "batch",
                    "Selected batch course must match the linked enquiry course.",
                )
        if (
            self.instance.pk
            and not getattr(self, "_fee_locked", False)
            and self.user
            and self.user.is_authenticated
        ):
            new_fee = cleaned.get("agreed_fee")
            if new_fee is not None:
                from apps.finance.services import quantize_money

                current_fee = quantize_money(self.instance.agreed_fee)
                if quantize_money(new_fee) != current_fee:
                    from apps.finance.fee_followup_lifecycle import (
                        assert_direct_agreed_fee_edit_allowed,
                    )

                    try:
                        assert_direct_agreed_fee_edit_allowed(
                            self.instance,
                            new_fee,
                            user=self.user,
                        )
                    except DjangoValidationError as exc:
                        if getattr(exc, "message_dict", None):
                            for key, messages in exc.message_dict.items():
                                field = (
                                    key
                                    if key in self.fields
                                    else "agreed_fee"
                                )
                                self.add_error(
                                    field,
                                    messages[0] if messages else str(exc),
                                )
                        else:
                            self.add_error(
                                "agreed_fee",
                                exc.messages[0]
                                if getattr(exc, "messages", None)
                                else exc,
                            )
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        batch = self.cleaned_data["batch"]
        instance.course = batch.course
        if getattr(self, "_fee_locked", False):
            instance.agreed_fee = self.instance.agreed_fee
        if commit:
            instance.save()
        return instance


class AdmissionListFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=100)
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses")] + list(AdmissionStatus.choices),
    )
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    batch = forms.ModelChoiceField(
        required=False,
        queryset=Batch.objects.none(),
        empty_label="All batches",
    )
    date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[("10", "10"), ("20", "20"), ("50", "50")],
        coerce=int,
        empty_value=20,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_admission_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name", "id")
        self.fields["batch"].queryset = Batch.objects.select_related("course").order_by(
            "-start_date", "-id"
        )
        self.fields["course"].label_from_instance = (
            lambda c: c.name if c.is_active else f"{c.name} (inactive)"
        )
        self.fields["batch"].label_from_instance = (
            lambda b: f"{b.batch_number} — {b.course.name}"
        )
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Search number, student, or mobile",
                "autocomplete": "off",
            }
        )
        for name in ("status", "course", "batch", "page_size"):
            self.fields[name].widget.attrs["class"] = "form-select"
        for name in ("date_from", "date_to"):
            self.fields[name].widget.attrs["class"] = "form-control"
        self.fields["page_size"].initial = 20

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or 20
        if page_size not in (10, 20, 50):
            return 20
        return page_size
