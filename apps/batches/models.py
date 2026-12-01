from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from common.choices import BatchStatus


class Batch(models.Model):
    """Scheduled training group. batch_number is immutable after create."""

    batch_number = models.CharField(max_length=40, unique=True, editable=False)
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.PROTECT,
        related_name="batches",
    )
    faculty = models.ForeignKey(
        "faculty.Faculty",
        on_delete=models.PROTECT,
        related_name="batches",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_capacity = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=BatchStatus.choices,
        default=BatchStatus.SCHEDULED,
    )
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="batches_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="batches_updated",
    )

    class Meta:
        ordering = ["-start_date", "-id"]
        verbose_name = "Batch"
        verbose_name_plural = "Batches"
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["start_date"]),
            models.Index(fields=["course", "status"]),
            models.Index(fields=["batch_number"]),
        ]

    def __str__(self) -> str:
        return self.batch_number

    def clean(self):
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date cannot be before start date."})
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError(
                {"end_time": "End time must be after start time on the same day."}
            )
        if self.max_capacity is not None and self.max_capacity < 1:
            raise ValidationError({"max_capacity": "Capacity must be at least 1."})
