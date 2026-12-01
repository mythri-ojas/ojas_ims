from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from common.choices import AdmissionStatus
from common.validators import validate_indian_mobile


class Admission(models.Model):
    """Enrolled student against a training batch. admission_number is immutable."""

    admission_number = models.CharField(max_length=20, unique=True, editable=False)
    student_name = models.CharField(max_length=150)
    mobile = models.CharField(max_length=10, validators=[validate_indian_mobile])
    email = models.EmailField(blank=True)
    qualification = models.CharField(max_length=150, blank=True)
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.PROTECT,
        related_name="admissions",
    )
    batch = models.ForeignKey(
        "batches.Batch",
        on_delete=models.PROTECT,
        related_name="admissions",
    )
    enquiry = models.ForeignKey(
        "enquiries.Enquiry",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="admissions",
    )
    admission_date = models.DateField()
    agreed_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    standard_fee_at_admission = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Snapshot of Course.standard_fee at create time; null if unknown.",
    )
    status = models.CharField(
        max_length=20,
        choices=AdmissionStatus.choices,
        default=AdmissionStatus.ACTIVE,
        db_index=True,
    )
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="admissions_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="admissions_updated",
    )

    class Meta:
        ordering = ["-admission_date", "-id"]
        verbose_name = "Admission"
        verbose_name_plural = "Admissions"
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["admission_date"]),
            models.Index(fields=["mobile"]),
            models.Index(fields=["course", "status"]),
            models.Index(fields=["batch", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["enquiry"],
                condition=models.Q(enquiry__isnull=False),
                name="uniq_admission_enquiry_when_set",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.admission_number} — {self.student_name}"

    def clean(self):
        super().clean()
        if self.batch_id and self.course_id and self.batch.course_id != self.course_id:
            raise ValidationError(
                {"course": "Course must match the selected batch course."}
            )
        if self.agreed_fee is not None and self.agreed_fee < 0:
            raise ValidationError({"agreed_fee": "Agreed fee cannot be negative."})
