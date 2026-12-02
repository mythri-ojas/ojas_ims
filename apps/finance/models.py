from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from common.choices import FeeChangeRequestStatus, PaymentMode, PaymentStatus


class Payment(models.Model):
    """Posted collection against an admission. Identifiers and rows are immutable."""

    payment_number = models.CharField(max_length=24, unique=True, editable=False)
    admission = models.ForeignKey(
        "admissions.Admission",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    # Payment-time batch snapshot (P015-B2F). Null = unknown historical attribution.
    # Set only by record_payment from the locked admission; never from request input.
    batch_at_payment = models.ForeignKey(
        "batches.Batch",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payments_attributed",
        help_text="Batch at the moment the payment was posted. Null means unknown historical attribution.",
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
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payments_reversed",
    )
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversal_reason = models.TextField(blank=True)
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
            models.Index(fields=["batch_at_payment", "payment_date"]),
            models.Index(fields=["status", "reversed_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status=PaymentStatus.POSTED)
                        & models.Q(reversed_by__isnull=True)
                        & models.Q(reversed_at__isnull=True)
                        & models.Q(reversal_reason="")
                    )
                    | (
                        models.Q(status=PaymentStatus.REVERSED)
                        & models.Q(reversed_by__isnull=False)
                        & models.Q(reversed_at__isnull=False)
                        & ~models.Q(reversal_reason="")
                    )
                ),
                name="finance_payment_reversal_metadata_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.payment_number} — {self.amount}"

    def save(self, *args, **kwargs):
        if self.pk:
            previous = Payment.objects.filter(pk=self.pk).first()
            if previous:
                # Freeze original financial facts (application paths; not DB triggers).
                if previous.payment_number:
                    self.payment_number = previous.payment_number
                self.admission_id = previous.admission_id
                self.batch_at_payment_id = previous.batch_at_payment_id
                self.amount = previous.amount
                self.payment_date = previous.payment_date
                self.mode = previous.mode
                self.external_reference = previous.external_reference
                self.remarks = previous.remarks
                self.collected_by_id = previous.collected_by_id
                self.idempotency_key = previous.idempotency_key
                if previous.status == PaymentStatus.REVERSED:
                    # Terminal reversal: status and metadata immutable.
                    self.status = previous.status
                    self.reversed_by_id = previous.reversed_by_id
                    self.reversed_at = previous.reversed_at
                    self.reversal_reason = previous.reversal_reason
                elif self.status != PaymentStatus.REVERSED:
                    # Ordinary updates cannot flip status or attach reversal metadata.
                    self.status = previous.status
                    self.reversed_by = None
                    self.reversed_at = None
                    self.reversal_reason = ""
        super().save(*args, **kwargs)


class FeeChangeRequest(models.Model):
    """Post-payment agreed-fee change request (P015-B3 / B8). Audit record is permanent."""

    admission = models.ForeignKey(
        "admissions.Admission",
        on_delete=models.PROTECT,
        related_name="fee_change_requests",
    )
    original_agreed_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Agreed fee captured from the locked admission at request time.",
    )
    proposed_agreed_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=FeeChangeRequestStatus.choices,
        default=FeeChangeRequestStatus.PENDING,
        db_index=True,
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_change_requests_created",
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_change_requests_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["-requested_at", "-id"]
        verbose_name = "Fee change request"
        verbose_name_plural = "Fee change requests"
        indexes = [
            models.Index(fields=["status", "requested_at"]),
            models.Index(fields=["admission", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(original_agreed_fee__gte=0)
                & models.Q(proposed_agreed_fee__gte=0),
                name="finance_feechange_fees_non_negative",
            ),
            models.UniqueConstraint(
                fields=["admission"],
                condition=models.Q(status=FeeChangeRequestStatus.PENDING),
                name="finance_feechange_one_pending_per_admission",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Fee change {self.pk} — {self.admission_id} "
            f"{self.original_agreed_fee}→{self.proposed_agreed_fee} ({self.status})"
        )

    def save(self, *args, **kwargs):
        if self.pk:
            previous = FeeChangeRequest.objects.filter(pk=self.pk).first()
            if previous and previous.status != FeeChangeRequestStatus.PENDING:
                # Terminal rows are immutable through ordinary saves.
                self.admission_id = previous.admission_id
                self.original_agreed_fee = previous.original_agreed_fee
                self.proposed_agreed_fee = previous.proposed_agreed_fee
                self.reason = previous.reason
                self.status = previous.status
                self.requested_by_id = previous.requested_by_id
                self.reviewed_by_id = previous.reviewed_by_id
                self.reviewed_at = previous.reviewed_at
                self.review_remarks = previous.review_remarks
        super().save(*args, **kwargs)
