from django import forms
from django.db.models import Q

from apps.courses.models import Course
from apps.faculty.models import Faculty
from common.choices import BatchStatus

from .models import Batch
from .services import build_base_batch_number


class BatchForm(forms.ModelForm):
    class Meta:
        model = Batch
        fields = [
            "course",
            "faculty",
            "start_date",
            "end_date",
            "start_time",
            "end_time",
            "max_capacity",
            "status",
            "remarks",
        ]
        widgets = {
            "course": forms.Select(attrs={"class": "form-select", "id": "id_batch_course"}),
            "faculty": forms.Select(attrs={"class": "form-select", "id": "id_batch_faculty"}),
            "start_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "end_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "start_time": forms.TimeInput(
                attrs={"class": "form-control", "type": "time"},
                format="%H:%M",
            ),
            "end_time": forms.TimeInput(
                attrs={"class": "form-control", "type": "time"},
                format="%H:%M",
            ),
            "max_capacity": forms.NumberInput(
                attrs={"class": "form-control", "min": "1", "placeholder": "Optional"}
            ),
            "status": forms.Select(attrs={"class": "form-select"}),
            "remarks": forms.Textarea(
                attrs={"class": "form-control", "rows": 2, "placeholder": "Optional remarks"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        creating = not self.instance.pk
        active_courses = Course.objects.filter(is_active=True).order_by("name", "id")
        if self.instance.pk and self.instance.course_id:
            self.fields["course"].queryset = (
                Course.objects.filter(Q(is_active=True) | Q(pk=self.instance.course_id))
                .order_by("name", "id")
                .distinct()
            )
        else:
            self.fields["course"].queryset = active_courses

        self.fields["course"].label_from_instance = self._course_label
        self.fields["faculty"].label_from_instance = self._faculty_label
        self.fields["max_capacity"].required = False
        self.fields["remarks"].required = False
        self.fields["start_time"].input_formats = ["%H:%M", "%H:%M:%S"]
        self.fields["end_time"].input_formats = ["%H:%M", "%H:%M:%S"]

        if creating:
            self.fields["status"].choices = [
                (BatchStatus.SCHEDULED, BatchStatus.SCHEDULED.label),
            ]
            self.fields["status"].initial = BatchStatus.SCHEDULED
        else:
            # Status changes use dedicated POST actions; keep current value read-only via disabled
            self.fields["status"].disabled = True

        course_id = None
        if self.is_bound:
            course_id = self.data.get("course")
        elif self.instance.pk:
            course_id = self.instance.course_id
        elif self.initial.get("course"):
            course_id = self.initial.get("course")

        self.fields["faculty"].queryset = self._eligible_faculty_qs(course_id)
        for required in ("course", "faculty", "start_date", "end_date", "start_time", "end_time"):
            self.fields[required].widget.attrs["aria-required"] = "true"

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
        label = f"{course.name} ({course.course_code})"
        if not course.is_active:
            return f"{label} (inactive)"
        return label

    @staticmethod
    def _faculty_label(faculty):
        if faculty.is_active:
            return faculty.name
        return f"{faculty.name} (inactive)"

    def _eligible_faculty_qs(self, course_id):
        qs = Faculty.objects.filter(is_active=True).order_by("name", "id")
        if course_id and str(course_id).isdigit():
            qs = qs.filter(courses__pk=int(course_id)).distinct()
        else:
            qs = Faculty.objects.none()
        if self.instance.pk and self.instance.faculty_id:
            qs = (
                Faculty.objects.filter(Q(pk__in=qs) | Q(pk=self.instance.faculty_id))
                .order_by("name", "id")
                .distinct()
            )
        return qs

    def clean_remarks(self):
        remarks = (self.cleaned_data.get("remarks") or "").strip()
        if len(remarks) > 1000:
            raise forms.ValidationError("Remarks must be 1000 characters or fewer.")
        return remarks

    def clean_max_capacity(self):
        value = self.cleaned_data.get("max_capacity")
        if value in ("", None):
            return None
        if int(value) < 1:
            raise forms.ValidationError("Capacity must be at least 1.")
        return value

    def clean(self):
        cleaned = super().clean()
        course = cleaned.get("course")
        faculty = cleaned.get("faculty")
        start_date = cleaned.get("start_date")
        end_date = cleaned.get("end_date")
        start_time = cleaned.get("start_time")
        end_time = cleaned.get("end_time")

        if start_date and end_date and end_date < start_date:
            self.add_error("end_date", "End date cannot be before start date.")
        if start_time and end_time and end_time <= start_time:
            self.add_error("end_time", "End time must be after start time on the same day.")

        if course and faculty:
            mapped = faculty.courses.filter(pk=course.pk).exists()
            historical_ok = (
                self.instance.pk
                and self.instance.faculty_id == faculty.pk
                and self.instance.course_id == course.pk
            )
            if not mapped and not historical_ok:
                self.add_error(
                    "faculty",
                    "Selected faculty is not mapped to teach this course.",
                )
            if not self.instance.pk:
                if not course.is_active:
                    self.add_error("course", "Select an active course.")
                if not faculty.is_active:
                    self.add_error("faculty", "Select an active faculty member.")
            if course and not (course.course_code or "").strip():
                self.add_error("course", "Course must have a two-letter course code.")

        if (
            not self.errors
            and not self.instance.pk
            and faculty
            and course
            and start_date
            and start_time
        ):
            cleaned["number_preview"] = build_base_batch_number(
                faculty=faculty,
                course=course,
                start_date=start_date,
                start_time=start_time,
            )
        return cleaned


class BatchListFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=100)
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses")] + list(BatchStatus.choices),
    )
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    faculty = forms.ModelChoiceField(
        required=False,
        queryset=Faculty.objects.none(),
        empty_label="All faculty",
    )
    start_from = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    start_to = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[("10", "10"), ("20", "20"), ("50", "50")],
        coerce=int,
        empty_value=20,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_batch_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name", "id")
        self.fields["faculty"].queryset = Faculty.objects.order_by("name", "id")
        self.fields["course"].label_from_instance = (
            lambda c: c.name if c.is_active else f"{c.name} (inactive)"
        )
        self.fields["faculty"].label_from_instance = (
            lambda f: f.name if f.is_active else f"{f.name} (inactive)"
        )
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Search batch number, course, or faculty",
                "autocomplete": "off",
            }
        )
        for name in ("status", "course", "faculty", "page_size"):
            self.fields[name].widget.attrs["class"] = "form-select"
        for name in ("start_from", "start_to"):
            self.fields[name].widget.attrs["class"] = "form-control"
        self.fields["page_size"].initial = 20

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or 20
        if page_size not in (10, 20, 50):
            return 20
        return page_size
