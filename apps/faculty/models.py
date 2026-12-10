from django.conf import settings
from django.db import models

from common.choices import FacultyType
from common.validators import validate_indian_mobile


class Faculty(models.Model):
    """Institute trainer catalogue. Not an authenticated User account."""

    name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=10, validators=[validate_indian_mobile])
    alternate_mobile = models.CharField(max_length=10, blank=True)
    email = models.EmailField(blank=True)
    qualification = models.CharField(max_length=100, blank=True)
    experience_years = models.PositiveSmallIntegerField(null=True, blank=True)
    faculty_type = models.CharField(
        max_length=20,
        choices=FacultyType.choices,
        blank=True,
    )
    joining_date = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    remarks = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    courses = models.ManyToManyField(
        "courses.Course",
        related_name="faculties",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_updated",
    )

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "Faculty"
        verbose_name_plural = "Faculty"
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["mobile"]),
            models.Index(fields=["is_active"]),
            models.Index(fields=["faculty_type"]),
        ]

    def __str__(self) -> str:
        return self.name

    def clean(self):
        from django.core.exceptions import ValidationError

        super().clean()
        if self.alternate_mobile:
            validate_indian_mobile(self.alternate_mobile)
        if self.experience_years is not None and self.experience_years > 80:
            raise ValidationError(
                {"experience_years": "Enter experience as years from 0 to 80."}
            )
