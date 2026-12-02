from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from common.choices import (
    FeeChangeRequestStatus,
    PaymentMode,
    PaymentStatus,
    ReceiptStatus,
)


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


class ReceiptSequence(models.Model):
    """Organization-wide MOT receipt counter (P016-B1 / C31). Never resets."""

    key = models.CharField(max_length=32, unique=True)
    prefix = models.CharField(max_length=16, default="MOT")
    next_number = models.PositiveBigIntegerField(
        help_text="Next integer to allocate (e.g. 20270 → MOT20270).",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Receipt number sequence"
        verbose_name_plural = "Receipt number sequences"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_number__gte=1),
                name="finance_receiptsequence_next_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.prefix} next={self.next_number}"


class Receipt(models.Model):
    """Official MOT fee receipt for one Payment (P016-B1). Snapshots are immutable."""

    receipt_number = models.CharField(max_length=32, unique=True, editable=False)
    payment = models.OneToOneField(
        Payment,
        on_delete=models.PROTECT,
        related_name="official_receipt",
    )
    status = models.CharField(
        max_length=20,
        choices=ReceiptStatus.choices,
        default=ReceiptStatus.ISSUED,
        db_index=True,
    )
    issued_at = models.DateTimeField()
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="receipts_issued",
    )
    template_version = models.CharField(max_length=32, default="receipt-v1")

    # Issuance-time snapshots (never live-joined for the printed face).
    student_name_snapshot = models.CharField(max_length=150)
    admission_number_snapshot = models.CharField(max_length=32)
    course_name_snapshot = models.CharField(max_length=150)
    batch_number_snapshot = models.CharField(
        max_length=64,
        blank=True,
        help_text="Payment-time batch number, or blank when historically unknown.",
    )
    standard_fee_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Null means unknown historical standard fee — never invent zero.",
    )
    agreed_fee_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    previous_valid_paid_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    payment_amount_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    total_valid_paid_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    outstanding_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    payment_mode_snapshot = models.CharField(max_length=20)
    external_reference_snapshot = models.CharField(max_length=64, blank=True)
    payment_date_snapshot = models.DateField()
    payment_number_snapshot = models.CharField(max_length=24)
    company_name_snapshot = models.CharField(max_length=200)
    centre_name_snapshot = models.CharField(max_length=100)

    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="receipts_voided",
    )
    void_reason = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-issued_at", "-id"]
        verbose_name = "Official receipt"
        verbose_name_plural = "Official receipts"
        indexes = [
            models.Index(fields=["status", "issued_at"]),
            models.Index(fields=["payment_date_snapshot"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(payment_amount_snapshot__gte=Decimal("0.01")),
                name="finance_receipt_payment_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(previous_valid_paid_snapshot__gte=0)
                    & models.Q(total_valid_paid_snapshot__gte=0)
                    & models.Q(outstanding_snapshot__gte=0)
                    & models.Q(agreed_fee_snapshot__gte=0)
                ),
                name="finance_receipt_snapshot_non_negative",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status=ReceiptStatus.ISSUED)
                        & models.Q(voided_by__isnull=True)
                        & models.Q(voided_at__isnull=True)
                        & models.Q(void_reason="")
                    )
                    | (
                        models.Q(status=ReceiptStatus.VOID)
                        & models.Q(voided_by__isnull=False)
                        & models.Q(voided_at__isnull=False)
                        & ~models.Q(void_reason="")
                    )
                ),
                name="finance_receipt_void_metadata_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.receipt_number} ({self.status})"

    def save(self, *args, **kwargs):
        # Controlled ISSUED→VOID only via void_official_receipt (sets this flag).
        allow_void_transition = bool(
            getattr(self, "_allow_official_void_transition", False)
        )
        try:
            if self.pk:
                previous = Receipt.objects.filter(pk=self.pk).first()
                if previous:
                    # Freeze identity, association, issuance, and financial face.
                    self.receipt_number = previous.receipt_number
                    self.payment_id = previous.payment_id
                    self.issued_at = previous.issued_at
                    self.issued_by_id = previous.issued_by_id
                    self.template_version = previous.template_version
                    self.student_name_snapshot = previous.student_name_snapshot
                    self.admission_number_snapshot = previous.admission_number_snapshot
                    self.course_name_snapshot = previous.course_name_snapshot
                    self.batch_number_snapshot = previous.batch_number_snapshot
                    self.standard_fee_snapshot = previous.standard_fee_snapshot
                    self.agreed_fee_snapshot = previous.agreed_fee_snapshot
                    self.previous_valid_paid_snapshot = (
                        previous.previous_valid_paid_snapshot
                    )
                    self.payment_amount_snapshot = previous.payment_amount_snapshot
                    self.total_valid_paid_snapshot = previous.total_valid_paid_snapshot
                    self.outstanding_snapshot = previous.outstanding_snapshot
                    self.payment_mode_snapshot = previous.payment_mode_snapshot
                    self.external_reference_snapshot = (
                        previous.external_reference_snapshot
                    )
                    self.payment_date_snapshot = previous.payment_date_snapshot
                    self.payment_number_snapshot = previous.payment_number_snapshot
                    self.company_name_snapshot = previous.company_name_snapshot
                    self.centre_name_snapshot = previous.centre_name_snapshot
                    if previous.status == ReceiptStatus.VOID:
                        # Terminal VOID: status and void metadata immutable.
                        self.status = previous.status
                        self.voided_by_id = previous.voided_by_id
                        self.voided_at = previous.voided_at
                        self.void_reason = previous.void_reason
                    elif allow_void_transition:
                        # Authorized lifecycle: ISSUED → VOID with complete metadata.
                        if previous.status != ReceiptStatus.ISSUED:
                            raise ValidationError(
                                "Only ISSUED receipts can transition to VOID."
                            )
                        if self.status != ReceiptStatus.VOID:
                            raise ValidationError(
                                "Authorized void transition requires VOID status."
                            )
                        if (
                            not self.voided_by_id
                            or not self.voided_at
                            or not (self.void_reason or "").strip()
                        ):
                            raise ValidationError(
                                "VOID requires voided_by, voided_at, and void_reason."
                            )
                    else:
                        # ISSUED: ordinary saves cannot void or attach void metadata.
                        self.status = ReceiptStatus.ISSUED
                        self.voided_by = None
                        self.voided_at = None
                        self.void_reason = ""
            super().save(*args, **kwargs)
        finally:
            if hasattr(self, "_allow_official_void_transition"):
                self._allow_official_void_transition = False
