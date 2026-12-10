from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Course(models.Model):
    name = models.CharField(max_length=100, unique=True)
    course_code = models.CharField(
        max_length=2,
        unique=True,
        help_text="Stable two-letter code used in batch numbers (B5).",
    )
    standard_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Catalogue fee. Null means not configured; never invent amounts.",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Course"
        verbose_name_plural = "Courses"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if self.course_code:
            self.course_code = self.course_code.strip().upper()
        super().save(*args, **kwargs)
