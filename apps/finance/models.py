from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from common.choices import PaymentMode, PaymentStatus


class Payment(models.Model):
    """Posted collection against an admission. Identifiers and rows are immutable."""

    payment_number = models.CharField(max_length=24, unique=True, editable=False)
    admission = models.ForeignKey(
        "admissions.Admission",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    payment_date = models.DateField()
    mode = models.CharField(max_length=20, choices=PaymentMode.choices)
    external_reference = models.CharField(max_length=64, blank=True)
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.POSTED,
        db_index=True,
    )
    remarks = models.TextField(blank=True)
    collected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments_collected",
    )
    idempotency_key = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
        help_text="Durable duplicate-submission token for Collect Payment.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-payment_date", "-id"]
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
        indexes = [
            models.Index(fields=["payment_date"]),
            models.Index(fields=["admission", "payment_date"]),
            models.Index(fields=["status", "payment_date"]),
            models.Index(fields=["mode", "payment_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.payment_number} — {self.amount}"

    def save(self, *args, **kwargs):
        if self.pk:
            previous = Payment.objects.filter(pk=self.pk).first()
            if previous and previous.payment_number:
                self.payment_number = previous.payment_number
        super().save(*args, **kwargs)
