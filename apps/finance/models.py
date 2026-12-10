from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from apps.finance.private_storage import private_expense_storage
from common.choices import (
    FeeChangeRequestStatus,
    FeeFollowUpChangeEventType,
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpClosureType,
    FeeFollowUpContactMethod,
    FeeFollowUpInteractionOutcome,
    FeeFollowUpPaymentPromiseLifecycle,
    FeeFollowUpPriority,
    FeeFollowUpPromiseFulfillmentBasis,
    FeeFollowUpPromiseFulfillmentLabel,
    FeeFollowUpReopenResolutionType,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpReopenTriggerType,
    FeeFollowUpStatus,
    FeeScheduleReviewEventStatus,
    FeeScheduleReviewEventType,
    FeeScheduleStatus,
    PaymentAllocationStatus,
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


class FeeSchedule(models.Model):
    """Versioned installment schedule header for one admission (P017-B2.1 / C34).

    Snapshot fields capture financial context at schedule activation/creation time.
    They are historical evidence only — never current authoritative balances.
    Authoritative money remains Admission.agreed_fee and POSTED Payment totals.
    """

    admission = models.ForeignKey(
        "admissions.Admission",
        on_delete=models.PROTECT,
        related_name="fee_schedules",
    )
    version = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Monotonic schedule version per admission.",
    )
    status = models.CharField(
        max_length=20,
        choices=FeeScheduleStatus.choices,
        default=FeeScheduleStatus.DRAFT,
        db_index=True,
    )
    supersedes = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="superseded_by_schedules",
        help_text="Prior schedule version for the same admission, if any.",
    )
    revision_reason = models.TextField(
        blank=True,
        help_text="Mandatory when replacing a prior schedule (version > 1 or supersedes set).",
    )
    # Historical snapshots — not live balances.
    agreed_fee_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Admission.agreed_fee captured when this schedule baseline was set.",
    )
    valid_paid_baseline_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Sum of POSTED payments already accounted for before this schedule.",
    )
    outstanding_baseline_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Agreed fee snapshot minus valid paid baseline at schedule baseline time.",
    )
    total_scheduled_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Sum of installment commitments on this schedule version.",
    )
    baseline_last_payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_schedules_as_baseline_boundary",
        help_text=(
            "Highest-PK POSTED payment included in valid_paid_baseline_snapshot "
            "at activation. Null when no payments existed. Retained as a summary "
            "pointer; durable membership is FeeScheduleBaselinePayment (P017-B2.3)."
        ),
    )
    activated_at = models.DateTimeField(null=True, blank=True)
    activated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_schedules_activated",
    )
    # Final activation snapshots (unset on ordinary drafts; immutable after activation).
    # Draft-time values remain in agreed_fee_snapshot / valid_paid_* / outstanding_*.
    activation_agreed_fee_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Agreed fee captured at successful activation (not draft-time).",
    )
    activation_valid_paid_baseline_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Valid POSTED paid captured at successful activation.",
    )
    activation_outstanding_baseline_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.00"))],
        help_text="Outstanding captured at successful activation.",
    )
    draft_basis_max_payment_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text=(
            "Highest payment PK (any status) at draft create — identity frontier. "
            "Any newer payment invalidates the draft; also revalidate "
            "agreed/paid/outstanding and POSTED sums under this frontier."
        ),
    )
    draft_basis_max_fee_change_request_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text=(
            "Highest APPROVED FeeChangeRequest PK at draft create (0 when none). "
            "Any later approved fee-change invalidates the draft even if final "
            "balances match the original basis."
        ),
    )
    draft_basis_max_review_event_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
        help_text=(
            "Highest FeeScheduleReviewEvent PK for the admission at draft create "
            "(0 when none). Later review events invalidate review-resolution drafts."
        ),
    )
    superseded_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_schedules_cancelled",
    )
    cancellation_reason = models.TextField(blank=True)
    # Review Required is independent of lifecycle (ACTIVE may still need review).
    review_required = models.BooleanField(default=False, db_index=True)
    review_reason = models.TextField(blank=True)
    review_flagged_at = models.DateTimeField(null=True, blank=True)
    review_resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_schedules_review_resolved",
    )
    review_resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_remarks = models.TextField(blank=True)
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_schedules_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fee_schedules_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["admission_id", "-version", "-id"]
        verbose_name = "Fee schedule"
        verbose_name_plural = "Fee schedules"
        indexes = [
            models.Index(fields=["admission", "status"]),
            models.Index(fields=["status", "review_required"]),
            models.Index(fields=["review_required", "review_flagged_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["admission", "version"],
                name="finance_feeschedule_unique_version_per_admission",
            ),
            models.UniqueConstraint(
                fields=["admission"],
                condition=models.Q(status=FeeScheduleStatus.ACTIVE),
                name="finance_feeschedule_one_active_per_admission",
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1),
                name="finance_feeschedule_version_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(agreed_fee_snapshot__gte=0)
                    & models.Q(valid_paid_baseline_snapshot__gte=0)
                    & models.Q(outstanding_baseline_snapshot__gte=0)
                    & models.Q(total_scheduled_amount__gte=0)
                ),
                name="finance_feeschedule_money_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"FeeSchedule v{self.version} admission={self.admission_id} "
            f"({self.status})"
        )

    def clean(self):
        super().clean()
        errors = {}
        if self.supersedes_id:
            prior = self.supersedes
            if prior.admission_id != self.admission_id:
                errors["supersedes"] = (
                    "Previous schedule must belong to the same admission."
                )
            if not (self.revision_reason or "").strip():
                errors["revision_reason"] = (
                    "Revision reason is required when superseding a prior schedule."
                )
        elif self.version and self.version > 1 and not (self.revision_reason or "").strip():
            errors["revision_reason"] = (
                "Revision reason is required for schedule versions greater than 1."
            )
        if (
            self.agreed_fee_snapshot is not None
            and self.valid_paid_baseline_snapshot is not None
            and self.outstanding_baseline_snapshot is not None
        ):
            expected = self.agreed_fee_snapshot - self.valid_paid_baseline_snapshot
            if expected != self.outstanding_baseline_snapshot:
                errors["outstanding_baseline_snapshot"] = (
                    "Outstanding baseline must equal agreed fee snapshot minus "
                    "valid paid baseline snapshot."
                )
        if (
            self.total_scheduled_amount is not None
            and self.outstanding_baseline_snapshot is not None
            and self.total_scheduled_amount > self.outstanding_baseline_snapshot
        ):
            errors["total_scheduled_amount"] = (
                "Total scheduled amount cannot exceed outstanding baseline snapshot."
            )
        if self.baseline_last_payment_id:
            payment = self.baseline_last_payment
            if payment.admission_id != self.admission_id:
                errors["baseline_last_payment"] = (
                    "Baseline boundary payment must belong to the same admission."
                )
        if (
            self.activation_agreed_fee_snapshot is not None
            and self.activation_valid_paid_baseline_snapshot is not None
            and self.activation_outstanding_baseline_snapshot is not None
        ):
            expected_act = (
                self.activation_agreed_fee_snapshot
                - self.activation_valid_paid_baseline_snapshot
            )
            if expected_act != self.activation_outstanding_baseline_snapshot:
                errors["activation_outstanding_baseline_snapshot"] = (
                    "Activation outstanding must equal activation agreed fee minus "
                    "activation valid paid."
                )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.pk:
            previous = FeeSchedule.objects.filter(pk=self.pk).first()
            if previous and previous.activated_at:
                # Freeze final activation snapshots and actor/time after activation.
                self.activation_agreed_fee_snapshot = previous.activation_agreed_fee_snapshot
                self.activation_valid_paid_baseline_snapshot = (
                    previous.activation_valid_paid_baseline_snapshot
                )
                self.activation_outstanding_baseline_snapshot = (
                    previous.activation_outstanding_baseline_snapshot
                )
                self.activated_at = previous.activated_at
                self.activated_by_id = previous.activated_by_id
                # Preserve draft-time snapshots once activated.
                self.agreed_fee_snapshot = previous.agreed_fee_snapshot
                self.valid_paid_baseline_snapshot = previous.valid_paid_baseline_snapshot
                self.outstanding_baseline_snapshot = previous.outstanding_baseline_snapshot
                self.draft_basis_max_payment_id = previous.draft_basis_max_payment_id
                self.draft_basis_max_fee_change_request_id = (
                    previous.draft_basis_max_fee_change_request_id
                )
                self.draft_basis_max_review_event_id = (
                    previous.draft_basis_max_review_event_id
                )
        super().save(*args, **kwargs)


class FeeInstallment(models.Model):
    """Immutable installment commitment line on a FeeSchedule version (P017-B2.1)."""

    schedule = models.ForeignKey(
        FeeSchedule,
        on_delete=models.PROTECT,
        related_name="installments",
    )
    sequence = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Deterministic order within the schedule (FIFO tie-break).",
    )
    installment_number = models.CharField(
        max_length=32,
        blank=True,
        help_text="Optional display label (e.g. INST-1).",
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    due_date = models.DateField(
        help_text="Manual due date. Past dates are structurally allowed.",
    )
    past_due_date_reason = models.TextField(
        blank=True,
        help_text=(
            "Required by future schedule services when due_date is before local "
            "today at creation time (D-P017-06). Not enforced as a DB NOT NULL."
        ),
    )
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_installments_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["schedule_id", "due_date", "sequence", "id"]
        verbose_name = "Fee installment"
        verbose_name_plural = "Fee installments"
        indexes = [
            models.Index(fields=["due_date"]),
            models.Index(fields=["schedule", "due_date", "sequence"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "sequence"],
                name="finance_feeinstallment_unique_sequence_per_schedule",
            ),
            models.CheckConstraint(
                condition=models.Q(sequence__gte=1),
                name="finance_feeinstallment_sequence_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=Decimal("0.01")),
                name="finance_feeinstallment_amount_positive",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Installment {self.sequence} schedule={self.schedule_id} "
            f"{self.amount} due {self.due_date}"
        )

    def clean(self):
        super().clean()
        if self.amount is not None and self.amount < Decimal("0.01"):
            raise ValidationError(
                {"amount": "Installment amount must be at least 0.01."}
            )
        if self.sequence is not None and self.sequence < 1:
            raise ValidationError(
                {"sequence": "Installment sequence must be a positive integer."}
            )


class FeeScheduleBaselinePayment(models.Model):
    """Durable identity of a POSTED payment accounted for at schedule baseline.

    Attribution / identity only — not a second collection ledger.
    Amount is derived from the immutable Payment.amount (Payment.save freezes
    original financial facts). Same-admission is a cross-record invariant
    enforced in capture services under the Admission lock; clean() alone does
    not protect all write paths (raw SQL / QuerySet.update).
    """

    schedule = models.ForeignKey(
        FeeSchedule,
        on_delete=models.PROTECT,
        related_name="baseline_payments",
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="fee_schedule_baselines",
    )
    captured_at = models.DateTimeField(auto_now_add=True)
    captured_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_schedule_baselines_captured",
    )

    class Meta:
        ordering = ["schedule_id", "payment_id"]
        verbose_name = "Fee schedule baseline payment"
        verbose_name_plural = "Fee schedule baseline payments"
        indexes = [
            models.Index(fields=["schedule", "payment"]),
            models.Index(fields=["payment"]),
            models.Index(fields=["schedule", "captured_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "payment"],
                name="finance_feeschedulebaseline_unique_schedule_payment",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Baseline schedule={self.schedule_id} payment={self.payment_id}"
        )

    def clean(self):
        super().clean()
        if self.schedule_id and self.payment_id:
            if self.schedule.admission_id != self.payment.admission_id:
                raise ValidationError(
                    {
                        "payment": (
                            "Baseline payment must belong to the same admission "
                            "as the fee schedule."
                        )
                    }
                )


class PaymentAllocation(models.Model):
    """Attribution of a POSTED payment amount to a FeeInstallment (P017-B2.3).

    Not a second collection ledger. Schedule and admission are derived through
    installment.schedule. An ACTIVE row is financially valid only while its
    Payment remains POSTED (defensive checks in allocation calculations).
    """

    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    installment = models.ForeignKey(
        FeeInstallment,
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    allocated_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=PaymentAllocationStatus.choices,
        default=PaymentAllocationStatus.ACTIVE,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="payment_allocations_created",
    )
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payment_allocations_reversed",
    )
    reversal_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-allocated_at", "-id"]
        verbose_name = "Payment allocation"
        verbose_name_plural = "Payment allocations"
        indexes = [
            models.Index(fields=["payment", "status"]),
            models.Index(fields=["installment", "status"]),
            models.Index(fields=["status", "allocated_at"]),
            models.Index(fields=["payment", "installment"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["payment", "installment"],
                name="finance_paymentallocation_unique_payment_installment",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=Decimal("0.01")),
                name="finance_paymentallocation_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status=PaymentAllocationStatus.ACTIVE)
                        & models.Q(reversed_by__isnull=True)
                        & models.Q(reversed_at__isnull=True)
                        & models.Q(reversal_reason="")
                    )
                    | (
                        models.Q(status=PaymentAllocationStatus.REVERSED)
                        & models.Q(reversed_by__isnull=False)
                        & models.Q(reversed_at__isnull=False)
                        & ~models.Q(reversal_reason="")
                    )
                ),
                name="finance_paymentallocation_reversal_metadata_consistent",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Allocation payment={self.payment_id} installment={self.installment_id} "
            f"{self.amount} ({self.status})"
        )

    def clean(self):
        super().clean()
        errors = {}
        if self.amount is not None and self.amount < Decimal("0.01"):
            errors["amount"] = "Allocation amount must be at least 0.01."
        if self.payment_id and self.installment_id:
            payment_admission = self.payment.admission_id
            schedule_admission = self.installment.schedule.admission_id
            if payment_admission != schedule_admission:
                errors["installment"] = (
                    "Payment and installment must belong to the same admission."
                )
        if self.status == PaymentAllocationStatus.ACTIVE:
            if self.reversed_by_id or self.reversed_at or (self.reversal_reason or "").strip():
                errors["status"] = (
                    "ACTIVE allocations cannot carry reversal metadata."
                )
        elif self.status == PaymentAllocationStatus.REVERSED:
            if not self.reversed_by_id or not self.reversed_at or not (
                self.reversal_reason or ""
            ).strip():
                errors["status"] = (
                    "REVERSED allocations require reversed_by, reversed_at, "
                    "and reversal_reason."
                )
        if errors:
            raise ValidationError(errors)


class FeeScheduleReviewEvent(models.Model):
    """Durable multi-event schedule review history (P017-B2.4 / RC10–RC11).

    Attribution / reconciliation metadata only — not a financial ledger.
    Amounts on Payment / Admission remain authoritative.
    """

    schedule = models.ForeignKey(
        FeeSchedule,
        on_delete=models.PROTECT,
        related_name="review_events",
    )
    admission = models.ForeignKey(
        "admissions.Admission",
        on_delete=models.PROTECT,
        related_name="fee_schedule_review_events",
    )
    event_type = models.CharField(
        max_length=64,
        choices=FeeScheduleReviewEventType.choices,
        db_index=True,
    )
    status = models.CharField(
        max_length=20,
        choices=FeeScheduleReviewEventStatus.choices,
        default=FeeScheduleReviewEventStatus.OPEN,
        db_index=True,
    )
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_schedule_review_events_triggered",
    )
    triggered_at = models.DateTimeField()
    reason = models.TextField()
    source_payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_schedule_review_events",
    )
    source_fee_change_request = models.ForeignKey(
        FeeChangeRequest,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_schedule_review_events",
    )
    source_event_key = models.CharField(max_length=128, unique=True)
    agreed_fee_before = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    agreed_fee_after = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    valid_paid_before = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    valid_paid_after = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    outstanding_before = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    outstanding_after = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_schedule_review_events_resolved",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_remarks = models.TextField(blank=True)
    replacement_schedule = models.ForeignKey(
        FeeSchedule,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="resolved_review_events",
    )

    class Meta:
        ordering = ["-triggered_at", "-id"]
        verbose_name = "Fee schedule review event"
        verbose_name_plural = "Fee schedule review events"
        indexes = [
            models.Index(fields=["schedule", "triggered_at"]),
            models.Index(fields=["admission", "status"]),
            models.Index(fields=["status", "triggered_at"]),
            models.Index(fields=["source_payment"]),
            models.Index(fields=["source_fee_change_request"]),
            models.Index(fields=["event_type", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status=FeeScheduleReviewEventStatus.OPEN)
                        & models.Q(resolved_by__isnull=True)
                        & models.Q(resolved_at__isnull=True)
                        & models.Q(resolution_remarks="")
                        & models.Q(replacement_schedule__isnull=True)
                    )
                    | (
                        models.Q(status=FeeScheduleReviewEventStatus.RESOLVED)
                        & models.Q(resolved_by__isnull=False)
                        & models.Q(resolved_at__isnull=False)
                    )
                ),
                name="finance_feeschreview_resolution_metadata_consistent",
            ),
            models.CheckConstraint(
                condition=~models.Q(reason=""),
                name="finance_feeschreview_reason_required",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"ReviewEvent {self.event_type} schedule={self.schedule_id} "
            f"({self.status})"
        )

    def clean(self):
        super().clean()
        errors = {}
        if self.schedule_id and self.admission_id:
            if self.schedule.admission_id != self.admission_id:
                errors["admission"] = (
                    "Review event admission must match the schedule admission."
                )
        if not (self.reason or "").strip():
            errors["reason"] = "A review reason is required."
        if self.source_payment_id and self.source_fee_change_request_id:
            errors["source_payment"] = (
                "A review event cannot reference both a payment and a fee-change "
                "request as source."
            )
        if self.source_payment_id and self.admission_id:
            if self.source_payment.admission_id != self.admission_id:
                errors["source_payment"] = (
                    "Source payment must belong to the same admission."
                )
        if self.source_fee_change_request_id and self.admission_id:
            if self.source_fee_change_request.admission_id != self.admission_id:
                errors["source_fee_change_request"] = (
                    "Source fee-change request must belong to the same admission."
                )
        if self.replacement_schedule_id and self.admission_id:
            if self.replacement_schedule.admission_id != self.admission_id:
                errors["replacement_schedule"] = (
                    "Replacement schedule must belong to the same admission."
                )
        if self.status == FeeScheduleReviewEventStatus.OPEN:
            if (
                self.resolved_by_id
                or self.resolved_at
                or (self.resolution_remarks or "").strip()
                or self.replacement_schedule_id
            ):
                errors["status"] = "OPEN review events cannot carry resolution metadata."
        elif self.status == FeeScheduleReviewEventStatus.RESOLVED:
            if not self.resolved_by_id or not self.resolved_at:
                errors["status"] = (
                    "RESOLVED review events require resolved_by and resolved_at."
                )
        if errors:
            raise ValidationError(errors)


class FeeFollowUpSequence(models.Model):
    """Annual organization-wide FUP-YYYY-#### counter foundation (P017-B3.1 / FU10).

    Allocation service is deferred to B3.2. Migration must not consume numbers.
    Distinct from MOT ReceiptSequence.
    """

    year = models.PositiveIntegerField(unique=True)
    next_value = models.PositiveBigIntegerField(
        default=1,
        help_text="Next integer to allocate for FUP-{year}-#### (padding ≥ 4).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Fee follow-up number sequence"
        verbose_name_plural = "Fee follow-up number sequences"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_value__gte=1),
                name="finance_feefollowupsequence_next_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(year__gte=2000),
                name="finance_feefollowupsequence_year_plausible",
            ),
        ]

    def __str__(self) -> str:
        return f"FUP-{self.year} next={self.next_value}"


class FeeFollowUp(models.Model):
    """Admission fee collection follow-up task (P017-B3.1). Not a financial ledger."""

    follow_up_number = models.CharField(max_length=32, unique=True, editable=False)
    admission = models.ForeignKey(
        "admissions.Admission",
        on_delete=models.PROTECT,
        related_name="fee_follow_ups",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_follow_ups_assigned",
    )
    priority = models.CharField(
        max_length=16,
        choices=FeeFollowUpPriority.choices,
    )
    status = models.CharField(
        max_length=16,
        choices=FeeFollowUpStatus.choices,
        default=FeeFollowUpStatus.OPEN,
        db_index=True,
    )
    next_follow_up_date = models.DateField(
        null=True,
        blank=True,
        help_text="Required while OPEN. Preserved historically when CLOSED.",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_follow_ups_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fee_follow_ups_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_follow_ups_closed",
        help_text="Set for MANUAL_APPROVED closure; null for AUTOMATIC_SETTLEMENT.",
    )
    closure_type = models.CharField(
        max_length=32,
        choices=FeeFollowUpClosureType.choices,
        blank=True,
    )
    closure_reason = models.TextField(blank=True)
    agreed_fee_at_closure = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Historical agreed fee at closure (CL16). Null on OPEN and legacy CLOSED.",
    )
    valid_paid_at_closure = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Historical valid POSTED paid at closure (CL16).",
    )
    outstanding_at_closure = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Historical outstanding at closure (CL16). May be positive for manual close.",
    )
    closure_source_event_identity = models.CharField(
        max_length=128,
        blank=True,
        default="",
        help_text="Durable financial source for automatic closure (e.g. PAY:{id}).",
    )
    closure_financial_actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_follow_ups_closure_financial",
        help_text="Responsible financial transaction actor for automatic closure (CL09/TC03).",
    )
    approved_closure_request = models.OneToOneField(
        "FeeFollowUpClosureRequest",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_follow_up_closure",
        help_text="Originating APPROVED closure request for manual closure.",
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Fee follow-up"
        verbose_name_plural = "Fee follow-ups"
        indexes = [
            models.Index(fields=["status", "next_follow_up_date"]),
            models.Index(fields=["assigned_to", "status"]),
            models.Index(fields=["admission", "status"]),
            models.Index(fields=["priority", "status"]),
            models.Index(fields=["status", "closed_at"]),
            models.Index(fields=["closure_type", "closed_at"]),
            models.Index(fields=["closure_source_event_identity"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["admission"],
                condition=models.Q(status=FeeFollowUpStatus.OPEN),
                name="finance_feefollowup_one_open_per_admission",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status=FeeFollowUpStatus.OPEN)
                        & models.Q(next_follow_up_date__isnull=False)
                        & models.Q(closed_at__isnull=True)
                        & models.Q(closed_by__isnull=True)
                        & models.Q(closure_type="")
                        & models.Q(closure_reason="")
                        & models.Q(agreed_fee_at_closure__isnull=True)
                        & models.Q(valid_paid_at_closure__isnull=True)
                        & models.Q(outstanding_at_closure__isnull=True)
                        & models.Q(closure_source_event_identity="")
                        & models.Q(closure_financial_actor__isnull=True)
                        & models.Q(approved_closure_request__isnull=True)
                    )
                    | (
                        models.Q(status=FeeFollowUpStatus.CLOSED)
                        & models.Q(closed_at__isnull=False)
                        & ~models.Q(closure_type="")
                        & ~models.Q(closure_reason="")
                        & (
                            (
                                models.Q(
                                    closure_type=FeeFollowUpClosureType.MANUAL_APPROVED
                                )
                                & models.Q(closed_by__isnull=False)
                            )
                            | (
                                models.Q(
                                    closure_type=FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT
                                )
                                & models.Q(closed_by__isnull=True)
                            )
                        )
                    )
                ),
                name="finance_feefollowup_lifecycle_metadata_consistent",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(agreed_fee_at_closure__isnull=True)
                        & models.Q(valid_paid_at_closure__isnull=True)
                        & models.Q(outstanding_at_closure__isnull=True)
                    )
                    | (
                        models.Q(agreed_fee_at_closure__isnull=False)
                        & models.Q(valid_paid_at_closure__isnull=False)
                        & models.Q(outstanding_at_closure__isnull=False)
                        & models.Q(agreed_fee_at_closure__gte=0)
                        & models.Q(valid_paid_at_closure__gte=0)
                        & models.Q(outstanding_at_closure__gte=0)
                        & models.Q(
                            outstanding_at_closure=(
                                models.F("agreed_fee_at_closure")
                                - models.F("valid_paid_at_closure")
                            )
                        )
                    )
                ),
                name="finance_feefollowup_closure_snapshots_consistent",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(agreed_fee_at_closure__isnull=True)
                    | (
                        models.Q(
                            closure_type=FeeFollowUpClosureType.MANUAL_APPROVED
                        )
                        & models.Q(approved_closure_request__isnull=False)
                        & models.Q(closed_by__isnull=False)
                        & models.Q(closure_source_event_identity="")
                        & models.Q(closure_financial_actor__isnull=True)
                    )
                    | (
                        models.Q(
                            closure_type=FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT
                        )
                        & models.Q(approved_closure_request__isnull=True)
                        & models.Q(closed_by__isnull=True)
                        & ~models.Q(closure_source_event_identity="")
                        & models.Q(closure_financial_actor__isnull=False)
                        & models.Q(outstanding_at_closure=Decimal("0.00"))
                    )
                ),
                name="finance_feefollowup_complete_closure_package",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.follow_up_number} ({self.status})"

    def save(self, *args, **kwargs):
        if self.pk:
            previous = FeeFollowUp.objects.filter(pk=self.pk).first()
            if previous and previous.status == FeeFollowUpStatus.CLOSED:
                # Terminal CLOSED rows: freeze closure evidence (TC07).
                self.status = previous.status
                self.closed_at = previous.closed_at
                self.closed_by_id = previous.closed_by_id
                self.closure_type = previous.closure_type
                self.closure_reason = previous.closure_reason
                self.agreed_fee_at_closure = previous.agreed_fee_at_closure
                self.valid_paid_at_closure = previous.valid_paid_at_closure
                self.outstanding_at_closure = previous.outstanding_at_closure
                self.closure_source_event_identity = previous.closure_source_event_identity
                self.closure_financial_actor_id = previous.closure_financial_actor_id
                self.approved_closure_request_id = previous.approved_closure_request_id
                self.follow_up_number = previous.follow_up_number
                self.admission_id = previous.admission_id
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        errors = {}
        if not self.assigned_to_id:
            errors["assigned_to"] = "An assigned staff member is required."
        if self.status == FeeFollowUpStatus.OPEN:
            if self.next_follow_up_date is None:
                errors["next_follow_up_date"] = (
                    "A next follow-up date is required while the task is open."
                )
            if (
                self.closed_at
                or self.closed_by_id
                or (self.closure_type or "").strip()
                or (self.closure_reason or "").strip()
                or self.agreed_fee_at_closure is not None
                or self.valid_paid_at_closure is not None
                or self.outstanding_at_closure is not None
                or (self.closure_source_event_identity or "").strip()
                or self.closure_financial_actor_id
                or self.approved_closure_request_id
            ):
                errors["status"] = "OPEN follow-ups cannot carry closure metadata."
        elif self.status == FeeFollowUpStatus.CLOSED:
            if not self.closed_at:
                errors["closed_at"] = "Closed follow-ups require closed_at."
            if not (self.closure_type or "").strip():
                errors["closure_type"] = "Closed follow-ups require a closure type."
            if not (self.closure_reason or "").strip():
                errors["closure_reason"] = "Closed follow-ups require a closure reason."
            if self.closure_type == FeeFollowUpClosureType.MANUAL_APPROVED:
                if not self.closed_by_id:
                    errors["closed_by"] = (
                        "Manual approved closure requires a closure actor."
                    )
            elif self.closure_type == FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT:
                if self.closed_by_id:
                    errors["closed_by"] = (
                        "Automatic settlement closure must not invent a human actor."
                    )
            # New-style complete package validation (services must always supply).
            has_any_snapshot = (
                self.agreed_fee_at_closure is not None
                or self.valid_paid_at_closure is not None
                or self.outstanding_at_closure is not None
            )
            if has_any_snapshot:
                if (
                    self.agreed_fee_at_closure is None
                    or self.valid_paid_at_closure is None
                    or self.outstanding_at_closure is None
                ):
                    errors["outstanding_at_closure"] = (
                        "Complete closure requires all three financial snapshots."
                    )
                else:
                    agreed = self.agreed_fee_at_closure
                    paid = self.valid_paid_at_closure
                    out = self.outstanding_at_closure
                    if agreed < 0 or paid < 0 or out < 0:
                        errors["outstanding_at_closure"] = (
                            "Closure financial snapshots cannot be negative."
                        )
                    elif out != agreed - paid:
                        errors["outstanding_at_closure"] = (
                            "Outstanding at closure must equal agreed fee minus valid paid."
                        )
                    if self.closure_type == FeeFollowUpClosureType.MANUAL_APPROVED:
                        if not self.approved_closure_request_id:
                            errors["approved_closure_request"] = (
                                "Manual closure requires the approved closure request."
                            )
                        if (self.closure_source_event_identity or "").strip():
                            errors["closure_source_event_identity"] = (
                                "Manual closure must not carry an automatic source identity."
                            )
                        if self.closure_financial_actor_id:
                            errors["closure_financial_actor"] = (
                                "Manual closure must not carry a financial actor."
                            )
                    elif self.closure_type == FeeFollowUpClosureType.AUTOMATIC_SETTLEMENT:
                        if not (self.closure_source_event_identity or "").strip():
                            errors["closure_source_event_identity"] = (
                                "Automatic closure requires a durable source identity."
                            )
                        if not self.closure_financial_actor_id:
                            errors["closure_financial_actor"] = (
                                "Automatic closure requires the financial actor."
                            )
                        if self.approved_closure_request_id:
                            errors["approved_closure_request"] = (
                                "Automatic closure must not link an approved request."
                            )
                        if out != Decimal("0.00"):
                            errors["outstanding_at_closure"] = (
                                "Automatic closure requires zero outstanding."
                            )
        if errors:
            raise ValidationError(errors)


class FeeFollowUpInteraction(models.Model):
    """Append-oriented communication history for a fee follow-up (P017-B3.1)."""

    follow_up = models.ForeignKey(
        FeeFollowUp,
        on_delete=models.PROTECT,
        related_name="interactions",
    )
    outcome = models.CharField(
        max_length=32,
        choices=FeeFollowUpInteractionOutcome.choices,
    )
    contact_method = models.CharField(
        max_length=16,
        choices=FeeFollowUpContactMethod.choices,
    )
    remarks = models.TextField()
    promised_payment_date = models.DateField(null=True, blank=True)
    promised_payment_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Optional promise amount — not collected money.",
    )
    next_follow_up_date = models.DateField(null=True, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_follow_up_interactions_recorded",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)
    idempotency_key = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
        help_text="Durable duplicate-submission token for interaction recording (P017-B3.3).",
    )

    class Meta:
        ordering = ["recorded_at", "id"]
        verbose_name = "Fee follow-up interaction"
        verbose_name_plural = "Fee follow-up interactions"
        indexes = [
            models.Index(fields=["follow_up", "recorded_at"]),
            models.Index(fields=["outcome", "recorded_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(remarks=""),
                name="finance_feefollowupinteraction_remarks_required",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(promised_payment_amount__isnull=True)
                    | models.Q(promised_payment_amount__gte=Decimal("0.01"))
                ),
                name="finance_feefollowupinteraction_promise_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(outcome=FeeFollowUpInteractionOutcome.PROMISED_TO_PAY)
                    | models.Q(promised_payment_date__isnull=False)
                ),
                name="finance_feefollowupinteraction_promise_date_required",
            ),
        ]

    def __str__(self) -> str:
        return f"Interaction {self.outcome} on {self.follow_up_id}"

    def clean(self):
        super().clean()
        errors = {}
        if not (self.remarks or "").strip():
            errors["remarks"] = "Remarks are required for every interaction."
        if self.outcome == FeeFollowUpInteractionOutcome.PROMISED_TO_PAY:
            if self.promised_payment_date is None:
                errors["promised_payment_date"] = (
                    "Promised to Pay requires a promised payment date."
                )
        else:
            if self.promised_payment_date is not None:
                errors["promised_payment_date"] = (
                    "Promised payment date is only valid for Promised to Pay."
                )
            if self.promised_payment_amount is not None:
                errors["promised_payment_amount"] = (
                    "Promised payment amount is only valid for Promised to Pay."
                )
        if self.promised_payment_amount is not None:
            if self.promised_payment_amount <= 0:
                errors["promised_payment_amount"] = (
                    "Promised amount must be strictly positive when supplied."
                )
        if errors:
            raise ValidationError(errors)


class FeeFollowUpAssignmentHistory(models.Model):
    """Durable owner assignment / reassignment history (P017-B3.1 / FU02–FU03)."""

    follow_up = models.ForeignKey(
        FeeFollowUp,
        on_delete=models.PROTECT,
        related_name="assignment_history",
    )
    previous_assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_follow_up_assignments_previous",
        help_text="Null for the initial assignment row.",
    )
    new_assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_follow_up_assignments_new",
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_follow_up_assignments_made",
    )
    assigned_at = models.DateTimeField()
    reason = models.TextField(blank=True)

    class Meta:
        ordering = ["assigned_at", "id"]
        verbose_name = "Fee follow-up assignment history"
        verbose_name_plural = "Fee follow-up assignment history"
        indexes = [
            models.Index(fields=["follow_up", "assigned_at"]),
        ]

    def __str__(self) -> str:
        return f"Assign history follow_up={self.follow_up_id} → {self.new_assigned_to_id}"

    def clean(self):
        super().clean()
        errors = {}
        if not self.new_assigned_to_id:
            errors["new_assigned_to"] = "New assigned owner is required."
        if (
            self.previous_assigned_to_id
            and self.new_assigned_to_id
            and self.previous_assigned_to_id == self.new_assigned_to_id
        ):
            errors["new_assigned_to"] = (
                "New assigned owner must differ from the previous owner."
            )
        if errors:
            raise ValidationError(errors)


class FeeFollowUpClosureRequest(models.Model):
    """Manual closure request (P017-B3.1 / B3.4 / FU08 / CL01–CL05). Saving does not close."""

    follow_up = models.ForeignKey(
        FeeFollowUp,
        on_delete=models.PROTECT,
        related_name="closure_requests",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_follow_up_closure_requests_made",
    )
    requested_at = models.DateTimeField()
    request_reason = models.TextField()
    status = models.CharField(
        max_length=32,
        choices=FeeFollowUpClosureRequestStatus.choices,
        default=FeeFollowUpClosureRequestStatus.PENDING,
        db_index=True,
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_follow_up_closure_requests_decided",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_reason = models.TextField(blank=True)
    withdrawn_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_follow_up_closure_requests_withdrawn",
    )
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    withdrawal_reason = models.TextField(blank=True)
    superseded_at = models.DateTimeField(null=True, blank=True)
    supersession_source_event_identity = models.CharField(
        max_length=128,
        blank=True,
        default="",
    )
    idempotency_key = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
        help_text="Optional durable duplicate-submission token.",
    )

    class Meta:
        ordering = ["-requested_at", "-id"]
        verbose_name = "Fee follow-up closure request"
        verbose_name_plural = "Fee follow-up closure requests"
        indexes = [
            models.Index(fields=["follow_up", "status"]),
            models.Index(fields=["status", "requested_at"]),
            models.Index(fields=["status", "superseded_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["follow_up"],
                condition=models.Q(status=FeeFollowUpClosureRequestStatus.PENDING),
                name="finance_feefollowupclosurereq_one_pending_per_followup",
            ),
            models.CheckConstraint(
                condition=~models.Q(request_reason=""),
                name="finance_feefollowupclosurereq_reason_required",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status=FeeFollowUpClosureRequestStatus.PENDING)
                        & models.Q(decided_by__isnull=True)
                        & models.Q(decided_at__isnull=True)
                        & models.Q(decision_reason="")
                        & models.Q(withdrawn_by__isnull=True)
                        & models.Q(withdrawn_at__isnull=True)
                        & models.Q(withdrawal_reason="")
                        & models.Q(superseded_at__isnull=True)
                        & models.Q(supersession_source_event_identity="")
                    )
                    | (
                        models.Q(
                            status__in=[
                                FeeFollowUpClosureRequestStatus.APPROVED,
                                FeeFollowUpClosureRequestStatus.REJECTED,
                            ]
                        )
                        & models.Q(decided_by__isnull=False)
                        & models.Q(decided_at__isnull=False)
                        & models.Q(withdrawn_by__isnull=True)
                        & models.Q(withdrawn_at__isnull=True)
                        & models.Q(withdrawal_reason="")
                        & models.Q(superseded_at__isnull=True)
                        & models.Q(supersession_source_event_identity="")
                        & (
                            ~models.Q(status=FeeFollowUpClosureRequestStatus.REJECTED)
                            | ~models.Q(decision_reason="")
                        )
                    )
                    | (
                        models.Q(status=FeeFollowUpClosureRequestStatus.WITHDRAWN)
                        & models.Q(withdrawn_by__isnull=False)
                        & models.Q(withdrawn_at__isnull=False)
                        & ~models.Q(withdrawal_reason="")
                        & models.Q(decided_by__isnull=True)
                        & models.Q(decided_at__isnull=True)
                        & models.Q(decision_reason="")
                        & models.Q(superseded_at__isnull=True)
                        & models.Q(supersession_source_event_identity="")
                    )
                    | (
                        models.Q(
                            status=FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT
                        )
                        & models.Q(superseded_at__isnull=False)
                        & ~models.Q(supersession_source_event_identity="")
                        & models.Q(decided_by__isnull=True)
                        & models.Q(decided_at__isnull=True)
                        & models.Q(decision_reason="")
                        & models.Q(withdrawn_by__isnull=True)
                        & models.Q(withdrawn_at__isnull=True)
                        & models.Q(withdrawal_reason="")
                    )
                ),
                name="finance_feefollowupclosurereq_decision_metadata_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"ClosureRequest {self.status} follow_up={self.follow_up_id}"

    def save(self, *args, **kwargs):
        if self.pk:
            previous = FeeFollowUpClosureRequest.objects.filter(pk=self.pk).first()
            if previous and previous.status != FeeFollowUpClosureRequestStatus.PENDING:
                self.follow_up_id = previous.follow_up_id
                self.requested_by_id = previous.requested_by_id
                self.requested_at = previous.requested_at
                self.request_reason = previous.request_reason
                self.status = previous.status
                self.decided_by_id = previous.decided_by_id
                self.decided_at = previous.decided_at
                self.decision_reason = previous.decision_reason
                self.withdrawn_by_id = previous.withdrawn_by_id
                self.withdrawn_at = previous.withdrawn_at
                self.withdrawal_reason = previous.withdrawal_reason
                self.superseded_at = previous.superseded_at
                self.supersession_source_event_identity = (
                    previous.supersession_source_event_identity
                )
                self.idempotency_key = previous.idempotency_key
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        errors = {}
        if not (self.request_reason or "").strip():
            errors["request_reason"] = "A closure request reason is required."
        if self.status == FeeFollowUpClosureRequestStatus.PENDING:
            if (
                self.decided_by_id
                or self.decided_at
                or (self.decision_reason or "").strip()
                or self.withdrawn_by_id
                or self.withdrawn_at
                or (self.withdrawal_reason or "").strip()
                or self.superseded_at
                or (self.supersession_source_event_identity or "").strip()
            ):
                errors["status"] = "PENDING requests cannot carry terminal metadata."
        elif self.status in (
            FeeFollowUpClosureRequestStatus.APPROVED,
            FeeFollowUpClosureRequestStatus.REJECTED,
        ):
            if not self.decided_by_id or not self.decided_at:
                errors["status"] = (
                    "Decided closure requests require decided_by and decided_at."
                )
            if (
                self.status == FeeFollowUpClosureRequestStatus.REJECTED
                and not (self.decision_reason or "").strip()
            ):
                errors["decision_reason"] = "A rejection reason is required."
        elif self.status == FeeFollowUpClosureRequestStatus.WITHDRAWN:
            if (
                not self.withdrawn_by_id
                or not self.withdrawn_at
                or not (self.withdrawal_reason or "").strip()
            ):
                errors["status"] = (
                    "Withdrawn requests require withdrawn_by, withdrawn_at, "
                    "and withdrawal_reason."
                )
        elif self.status == FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT:
            if not self.superseded_at or not (
                self.supersession_source_event_identity or ""
            ).strip():
                errors["status"] = (
                    "Superseded requests require superseded_at and source identity."
                )
        if errors:
            raise ValidationError(errors)


class FeeFollowUpReopenReview(models.Model):
    """Management review when settled outstanding reopens (P017-B3.1 / FU09).

    Distinct from FeeScheduleReviewEvent (installment reconciliation).
    Outstanding snapshots are historical evidence only — not authoritative balances.
    """

    admission = models.ForeignKey(
        "admissions.Admission",
        on_delete=models.PROTECT,
        related_name="fee_follow_up_reopen_reviews",
    )
    previous_closed_follow_up = models.ForeignKey(
        FeeFollowUp,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reopen_reviews_as_previous",
    )
    trigger_type = models.CharField(
        max_length=32,
        choices=FeeFollowUpReopenTriggerType.choices,
    )
    source_event_identity = models.CharField(
        max_length=128,
        unique=True,
        help_text="Durable source key (e.g. PAY_REV:{payment_id}, FEE_INC:{fcr_id}).",
    )
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_follow_up_reopen_reviews_triggered",
        help_text="Initiating actor when available; may be null for system-linked evidence.",
    )
    triggered_at = models.DateTimeField()
    reason = models.TextField()
    outstanding_before_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Historical evidence of outstanding before the reopening event.",
    )
    outstanding_after_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Historical evidence of outstanding after the reopening event.",
    )
    status = models.CharField(
        max_length=16,
        choices=FeeFollowUpReopenReviewStatus.choices,
        default=FeeFollowUpReopenReviewStatus.PENDING,
        db_index=True,
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_follow_up_reopen_reviews_resolved",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_reason = models.TextField(blank=True)
    replacement_follow_up = models.ForeignKey(
        FeeFollowUp,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reopen_reviews_as_replacement",
    )
    resolution_type = models.CharField(
        max_length=48,
        choices=FeeFollowUpReopenResolutionType.choices,
        blank=True,
        default="",
        help_text="TC01: max_length 48 fits EXISTING_OPEN_FOLLOWUP_ACKNOWLEDGED.",
    )
    settlement_source_event_identity = models.CharField(
        max_length=128,
        blank=True,
        default="",
    )
    settlement_financial_actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_follow_up_reopen_reviews_settled",
        help_text="Responsible financial actor for automatic settlement (TC03).",
    )
    resolution_idempotency_key = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
    )

    class Meta:
        ordering = ["-triggered_at", "-id"]
        verbose_name = "Fee follow-up reopen review"
        verbose_name_plural = "Fee follow-up reopen reviews"
        indexes = [
            models.Index(fields=["admission", "status"]),
            models.Index(fields=["status", "triggered_at"]),
            models.Index(fields=["trigger_type", "status"]),
            models.Index(fields=["resolution_type", "status"]),
            models.Index(fields=["settlement_source_event_identity"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(reason=""),
                name="finance_feefollowupreopen_reason_required",
            ),
            models.CheckConstraint(
                condition=~models.Q(source_event_identity=""),
                name="finance_feefollowupreopen_source_required",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(outstanding_before_snapshot__gte=0)
                    & models.Q(outstanding_after_snapshot__gte=0)
                ),
                name="finance_feefollowupreopen_snapshots_non_negative",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status=FeeFollowUpReopenReviewStatus.PENDING)
                        & models.Q(resolved_by__isnull=True)
                        & models.Q(resolved_at__isnull=True)
                        & models.Q(resolution_reason="")
                        & models.Q(replacement_follow_up__isnull=True)
                        & models.Q(resolution_type="")
                        & models.Q(settlement_source_event_identity="")
                        & models.Q(settlement_financial_actor__isnull=True)
                    )
                    | (
                        # Legacy RESOLVED without resolution_type (CL22/TC07).
                        models.Q(status=FeeFollowUpReopenReviewStatus.RESOLVED)
                        & models.Q(resolution_type="")
                        & models.Q(resolved_by__isnull=False)
                        & models.Q(resolved_at__isnull=False)
                        & models.Q(settlement_source_event_identity="")
                        & models.Q(settlement_financial_actor__isnull=True)
                    )
                    | (
                        models.Q(status=FeeFollowUpReopenReviewStatus.RESOLVED)
                        & models.Q(
                            resolution_type__in=[
                                FeeFollowUpReopenResolutionType.NEW_FOLLOWUP_CREATED,
                                FeeFollowUpReopenResolutionType.EXISTING_OPEN_FOLLOWUP_ACKNOWLEDGED,
                            ]
                        )
                        & models.Q(resolved_by__isnull=False)
                        & models.Q(resolved_at__isnull=False)
                        & ~models.Q(resolution_reason="")
                        & models.Q(replacement_follow_up__isnull=False)
                        & models.Q(settlement_source_event_identity="")
                        & models.Q(settlement_financial_actor__isnull=True)
                    )
                    | (
                        models.Q(status=FeeFollowUpReopenReviewStatus.RESOLVED)
                        & models.Q(
                            resolution_type=FeeFollowUpReopenResolutionType.RESOLVED_WITHOUT_FOLLOWUP
                        )
                        & models.Q(resolved_by__isnull=False)
                        & models.Q(resolved_at__isnull=False)
                        & ~models.Q(resolution_reason="")
                        & models.Q(replacement_follow_up__isnull=True)
                        & models.Q(settlement_source_event_identity="")
                        & models.Q(settlement_financial_actor__isnull=True)
                    )
                    | (
                        models.Q(status=FeeFollowUpReopenReviewStatus.RESOLVED)
                        & models.Q(
                            resolution_type=FeeFollowUpReopenResolutionType.AUTOMATICALLY_SETTLED
                        )
                        & models.Q(resolved_by__isnull=True)
                        & models.Q(resolved_at__isnull=False)
                        & ~models.Q(resolution_reason="")
                        & models.Q(replacement_follow_up__isnull=True)
                        & ~models.Q(settlement_source_event_identity="")
                        & models.Q(settlement_financial_actor__isnull=False)
                    )
                ),
                name="finance_feefollowupreopen_resolution_metadata_consistent",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"ReopenReview {self.trigger_type} admission={self.admission_id} "
            f"({self.status})"
        )

    def clean(self):
        super().clean()
        errors = {}
        if not (self.reason or "").strip():
            errors["reason"] = "A reopen review reason is required."
        if not (self.source_event_identity or "").strip():
            errors["source_event_identity"] = "A durable source-event identity is required."
        if self.previous_closed_follow_up_id and self.admission_id:
            if self.previous_closed_follow_up.admission_id != self.admission_id:
                errors["previous_closed_follow_up"] = (
                    "Previous closed follow-up must belong to the same admission."
                )
            if self.previous_closed_follow_up.status != FeeFollowUpStatus.CLOSED:
                errors["previous_closed_follow_up"] = (
                    "Previous follow-up reference must be CLOSED."
                )
        if self.replacement_follow_up_id and self.admission_id:
            if self.replacement_follow_up.admission_id != self.admission_id:
                errors["replacement_follow_up"] = (
                    "Replacement follow-up must belong to the same admission."
                )
            if (
                self.previous_closed_follow_up_id
                and self.replacement_follow_up_id == self.previous_closed_follow_up_id
            ):
                errors["replacement_follow_up"] = (
                    "Replacement follow-up cannot be the previous closed follow-up."
                )
        if self.status == FeeFollowUpReopenReviewStatus.PENDING:
            if (
                self.resolved_by_id
                or self.resolved_at
                or (self.resolution_reason or "").strip()
                or self.replacement_follow_up_id
                or (self.resolution_type or "").strip()
                or (self.settlement_source_event_identity or "").strip()
                or self.settlement_financial_actor_id
            ):
                errors["status"] = "PENDING reopen reviews cannot carry resolution metadata."
        elif self.status == FeeFollowUpReopenReviewStatus.RESOLVED:
            rtype = (self.resolution_type or "").strip()
            if not self.resolved_at:
                errors["resolved_at"] = "RESOLVED reopen reviews require resolved_at."
            if not rtype:
                # Legacy branch: human resolver required.
                if not self.resolved_by_id:
                    errors["status"] = (
                        "Legacy RESOLVED reviews require resolved_by and resolved_at."
                    )
            elif rtype == FeeFollowUpReopenResolutionType.AUTOMATICALLY_SETTLED:
                if self.resolved_by_id:
                    errors["resolved_by"] = (
                        "Automatic settlement must not invent a human resolver."
                    )
                if not self.settlement_financial_actor_id:
                    errors["settlement_financial_actor"] = (
                        "Automatic settlement requires the financial actor."
                    )
                if not (self.settlement_source_event_identity or "").strip():
                    errors["settlement_source_event_identity"] = (
                        "Automatic settlement requires a durable source identity."
                    )
                if not (self.resolution_reason or "").strip():
                    errors["resolution_reason"] = (
                        "Automatic settlement requires a system resolution reason."
                    )
            else:
                if not self.resolved_by_id:
                    errors["resolved_by"] = "Management resolution requires resolved_by."
                if not (self.resolution_reason or "").strip():
                    errors["resolution_reason"] = (
                        "A resolution reason is required for management resolution."
                    )
                if rtype in (
                    FeeFollowUpReopenResolutionType.NEW_FOLLOWUP_CREATED,
                    FeeFollowUpReopenResolutionType.EXISTING_OPEN_FOLLOWUP_ACKNOWLEDGED,
                ):
                    if not self.replacement_follow_up_id:
                        errors["replacement_follow_up"] = (
                            "This resolution path requires a follow-up reference."
                        )
                elif rtype == FeeFollowUpReopenResolutionType.RESOLVED_WITHOUT_FOLLOWUP:
                    if self.replacement_follow_up_id:
                        errors["replacement_follow_up"] = (
                            "Resolve-without-follow-up cannot reference a follow-up."
                        )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.pk:
            previous = FeeFollowUpReopenReview.objects.filter(pk=self.pk).first()
            if previous and previous.status == FeeFollowUpReopenReviewStatus.RESOLVED:
                self.admission_id = previous.admission_id
                self.previous_closed_follow_up_id = previous.previous_closed_follow_up_id
                self.trigger_type = previous.trigger_type
                self.source_event_identity = previous.source_event_identity
                self.triggered_by_id = previous.triggered_by_id
                self.triggered_at = previous.triggered_at
                self.reason = previous.reason
                self.outstanding_before_snapshot = previous.outstanding_before_snapshot
                self.outstanding_after_snapshot = previous.outstanding_after_snapshot
                self.status = previous.status
                self.resolved_by_id = previous.resolved_by_id
                self.resolved_at = previous.resolved_at
                self.resolution_reason = previous.resolution_reason
                self.replacement_follow_up_id = previous.replacement_follow_up_id
                self.resolution_type = previous.resolution_type
                self.settlement_source_event_identity = (
                    previous.settlement_source_event_identity
                )
                self.settlement_financial_actor_id = previous.settlement_financial_actor_id
                self.resolution_idempotency_key = previous.resolution_idempotency_key
        super().save(*args, **kwargs)


class FeeFollowUpChangeEvent(models.Model):
    """Append-only administrative metadata change evidence (P017-B3.2 / FC03 / C42).

    Not a financial ledger. Not assignment, interaction, closure, or reopen history.
    """

    follow_up = models.ForeignKey(
        FeeFollowUp,
        on_delete=models.PROTECT,
        related_name="change_events",
    )
    event_type = models.CharField(
        max_length=48,
        choices=FeeFollowUpChangeEventType.choices,
    )
    previous_priority = models.CharField(
        max_length=16,
        choices=FeeFollowUpPriority.choices,
        blank=True,
    )
    new_priority = models.CharField(
        max_length=16,
        choices=FeeFollowUpPriority.choices,
        blank=True,
    )
    previous_next_follow_up_date = models.DateField(null=True, blank=True)
    new_next_follow_up_date = models.DateField(null=True, blank=True)
    reason = models.TextField(
        blank=True,
        help_text="Mandatory for past next-date events; optional otherwise.",
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_follow_up_change_events",
    )
    changed_at = models.DateTimeField()

    class Meta:
        ordering = ["changed_at", "id"]
        verbose_name = "Fee follow-up change event"
        verbose_name_plural = "Fee follow-up change events"
        indexes = [
            models.Index(fields=["follow_up", "changed_at"]),
            models.Index(fields=["follow_up", "id"]),
            models.Index(fields=["event_type", "changed_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    event_type__in=[
                        FeeFollowUpChangeEventType.CREATED_WITH_PAST_DATE,
                        FeeFollowUpChangeEventType.PRIORITY_CHANGED,
                        FeeFollowUpChangeEventType.NEXT_DATE_CHANGED,
                        FeeFollowUpChangeEventType.PRIORITY_AND_NEXT_DATE_CHANGED,
                    ]
                ),
                name="finance_feefollowupchange_event_type_valid",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(
                            event_type=FeeFollowUpChangeEventType.CREATED_WITH_PAST_DATE
                        )
                        & models.Q(previous_priority="")
                        & models.Q(previous_next_follow_up_date__isnull=True)
                        & ~models.Q(new_priority="")
                        & models.Q(new_next_follow_up_date__isnull=False)
                        & ~models.Q(reason="")
                    )
                    | (
                        models.Q(event_type=FeeFollowUpChangeEventType.PRIORITY_CHANGED)
                        & ~models.Q(previous_priority="")
                        & ~models.Q(new_priority="")
                        & models.Q(previous_next_follow_up_date__isnull=True)
                        & models.Q(new_next_follow_up_date__isnull=True)
                        & ~models.Q(previous_priority=models.F("new_priority"))
                    )
                    | (
                        models.Q(
                            event_type=FeeFollowUpChangeEventType.NEXT_DATE_CHANGED
                        )
                        & models.Q(previous_priority="")
                        & models.Q(new_priority="")
                        & models.Q(previous_next_follow_up_date__isnull=False)
                        & models.Q(new_next_follow_up_date__isnull=False)
                        & ~models.Q(
                            previous_next_follow_up_date=models.F(
                                "new_next_follow_up_date"
                            )
                        )
                    )
                    | (
                        models.Q(
                            event_type=FeeFollowUpChangeEventType.PRIORITY_AND_NEXT_DATE_CHANGED
                        )
                        & ~models.Q(previous_priority="")
                        & ~models.Q(new_priority="")
                        & models.Q(previous_next_follow_up_date__isnull=False)
                        & models.Q(new_next_follow_up_date__isnull=False)
                        & (
                            ~models.Q(previous_priority=models.F("new_priority"))
                            | ~models.Q(
                                previous_next_follow_up_date=models.F(
                                    "new_next_follow_up_date"
                                )
                            )
                        )
                    )
                ),
                name="finance_feefollowupchange_payload_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"ChangeEvent {self.event_type} follow_up={self.follow_up_id}"

    def clean(self):
        super().clean()
        errors = {}
        if not self.changed_by_id:
            errors["changed_by"] = "Changed-by actor is required."
        if not self.changed_at:
            errors["changed_at"] = "Changed-at timestamp is required."
        if self.event_type == FeeFollowUpChangeEventType.CREATED_WITH_PAST_DATE:
            if not (self.reason or "").strip():
                errors["reason"] = "A past next-follow-up date requires a reason."
            if self.previous_priority or self.previous_next_follow_up_date is not None:
                errors["event_type"] = (
                    "Creation past-date events must not invent previous values."
                )
            if not self.new_priority or self.new_next_follow_up_date is None:
                errors["event_type"] = (
                    "Creation past-date events require new priority and next date."
                )
        elif self.event_type == FeeFollowUpChangeEventType.PRIORITY_CHANGED:
            if not self.previous_priority or not self.new_priority:
                errors["event_type"] = "Priority changes require previous and new values."
            elif self.previous_priority == self.new_priority:
                errors["event_type"] = "Priority change events require an actual change."
            if (
                self.previous_next_follow_up_date is not None
                or self.new_next_follow_up_date is not None
            ):
                errors["event_type"] = (
                    "Priority-only events must not carry next-date values."
                )
        elif self.event_type == FeeFollowUpChangeEventType.NEXT_DATE_CHANGED:
            if (
                self.previous_next_follow_up_date is None
                or self.new_next_follow_up_date is None
            ):
                errors["event_type"] = (
                    "Next-date changes require previous and new dates."
                )
            elif self.previous_next_follow_up_date == self.new_next_follow_up_date:
                errors["event_type"] = "Next-date change events require an actual change."
            if self.previous_priority or self.new_priority:
                errors["event_type"] = (
                    "Next-date-only events must not carry priority values."
                )
        elif self.event_type == FeeFollowUpChangeEventType.PRIORITY_AND_NEXT_DATE_CHANGED:
            if not self.previous_priority or not self.new_priority:
                errors["priority"] = "Combined changes require priority values."
            if (
                self.previous_next_follow_up_date is None
                or self.new_next_follow_up_date is None
            ):
                errors["next_follow_up_date"] = (
                    "Combined changes require next-date values."
                )
            elif (
                self.previous_priority == self.new_priority
                and self.previous_next_follow_up_date == self.new_next_follow_up_date
            ):
                errors["event_type"] = "Combined change events require an actual change."
        if errors:
            raise ValidationError(errors)


class FeeFollowUpPaymentPromise(models.Model):
    """Applicable and historical payment promise lifecycle (P017-B3.3 / FP01–FP03).

    Not a financial ledger. Dynamic fulfillment is calculated at read time.
    """

    follow_up = models.ForeignKey(
        FeeFollowUp,
        on_delete=models.PROTECT,
        related_name="payment_promises",
    )
    source_interaction = models.OneToOneField(
        FeeFollowUpInteraction,
        on_delete=models.PROTECT,
        related_name="payment_promise",
    )
    lifecycle_status = models.CharField(
        max_length=32,
        choices=FeeFollowUpPaymentPromiseLifecycle.choices,
        default=FeeFollowUpPaymentPromiseLifecycle.CURRENT,
        db_index=True,
    )
    promised_payment_date = models.DateField()
    promised_payment_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Optional promised amount — not collected money.",
    )
    past_promised_date_reason = models.TextField(blank=True)
    replaced_promise = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="replaced_by_promises",
    )
    replaced_at = models.DateTimeField(null=True, blank=True)
    replaced_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_followup_promises_replaced",
    )
    cancellation_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fee_followup_promises_cancelled",
    )
    ended_by_closure_at = models.DateTimeField(null=True, blank=True)
    closure_eligible_paid_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    closure_remaining_promise_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )
    closure_fulfillment_label = models.CharField(
        max_length=32,
        choices=FeeFollowUpPromiseFulfillmentLabel.choices,
        blank=True,
        default="",
    )
    closure_fulfillment_basis = models.CharField(
        max_length=32,
        choices=FeeFollowUpPromiseFulfillmentBasis.choices,
        blank=True,
        default="",
    )
    closure_fulfillment_on_time = models.BooleanField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_followup_promises_created",
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Fee follow-up payment promise"
        verbose_name_plural = "Fee follow-up payment promises"
        indexes = [
            models.Index(fields=["follow_up", "lifecycle_status"]),
            models.Index(fields=["follow_up", "id"]),
            models.Index(fields=["lifecycle_status", "promised_payment_date"]),
            models.Index(fields=["lifecycle_status", "ended_by_closure_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["follow_up"],
                condition=models.Q(
                    lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT
                ),
                name="finance_fupromise_one_current_per_followup",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(promised_payment_amount__isnull=True)
                    | models.Q(promised_payment_amount__gte=Decimal("0.01"))
                ),
                name="finance_fupromise_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(
                            lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT
                        )
                        & models.Q(cancellation_reason="")
                        & models.Q(cancelled_at__isnull=True)
                        & models.Q(cancelled_by__isnull=True)
                        & models.Q(replaced_at__isnull=True)
                        & models.Q(replaced_by__isnull=True)
                        & models.Q(ended_by_closure_at__isnull=True)
                        & models.Q(closure_eligible_paid_snapshot__isnull=True)
                        & models.Q(closure_remaining_promise_snapshot__isnull=True)
                        & models.Q(closure_fulfillment_label="")
                        & models.Q(closure_fulfillment_basis="")
                        & models.Q(closure_fulfillment_on_time__isnull=True)
                    )
                    | (
                        models.Q(
                            lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.REPLACED
                        )
                        & models.Q(cancellation_reason="")
                        & models.Q(cancelled_at__isnull=True)
                        & models.Q(cancelled_by__isnull=True)
                        & models.Q(replaced_at__isnull=False)
                        & models.Q(replaced_by__isnull=False)
                        & models.Q(ended_by_closure_at__isnull=True)
                        & models.Q(closure_eligible_paid_snapshot__isnull=True)
                        & models.Q(closure_remaining_promise_snapshot__isnull=True)
                        & models.Q(closure_fulfillment_label="")
                        & models.Q(closure_fulfillment_basis="")
                        & models.Q(closure_fulfillment_on_time__isnull=True)
                    )
                    | (
                        models.Q(
                            lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CANCELLED
                        )
                        & ~models.Q(cancellation_reason="")
                        & models.Q(cancelled_at__isnull=False)
                        & models.Q(cancelled_by__isnull=False)
                        & models.Q(replaced_at__isnull=True)
                        & models.Q(replaced_by__isnull=True)
                        & models.Q(ended_by_closure_at__isnull=True)
                        & models.Q(closure_eligible_paid_snapshot__isnull=True)
                        & models.Q(closure_remaining_promise_snapshot__isnull=True)
                        & models.Q(closure_fulfillment_label="")
                        & models.Q(closure_fulfillment_basis="")
                        & models.Q(closure_fulfillment_on_time__isnull=True)
                    )
                    | (
                        models.Q(
                            lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE
                        )
                        & models.Q(cancellation_reason="")
                        & models.Q(cancelled_at__isnull=True)
                        & models.Q(cancelled_by__isnull=True)
                        & models.Q(replaced_at__isnull=True)
                        & models.Q(replaced_by__isnull=True)
                        & models.Q(ended_by_closure_at__isnull=False)
                        & models.Q(closure_eligible_paid_snapshot__isnull=False)
                        & models.Q(closure_eligible_paid_snapshot__gte=0)
                        & ~models.Q(closure_fulfillment_label="")
                        & ~models.Q(closure_fulfillment_basis="")
                        & (
                            (
                                models.Q(promised_payment_amount__isnull=True)
                                & models.Q(closure_remaining_promise_snapshot__isnull=True)
                            )
                            | (
                                models.Q(promised_payment_amount__isnull=False)
                                & models.Q(
                                    closure_remaining_promise_snapshot__isnull=False
                                )
                                & models.Q(closure_remaining_promise_snapshot__gte=0)
                            )
                        )
                    )
                ),
                name="finance_fupromise_lifecycle_metadata_consistent",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"Promise {self.pk} follow_up={self.follow_up_id} ({self.lifecycle_status})"
        )

    def save(self, *args, **kwargs):
        if self.pk:
            previous = FeeFollowUpPaymentPromise.objects.filter(pk=self.pk).first()
            if previous:
                self.follow_up_id = previous.follow_up_id
                self.source_interaction_id = previous.source_interaction_id
                self.promised_payment_date = previous.promised_payment_date
                self.promised_payment_amount = previous.promised_payment_amount
                self.past_promised_date_reason = previous.past_promised_date_reason
                self.created_by_id = previous.created_by_id
                if previous.lifecycle_status != FeeFollowUpPaymentPromiseLifecycle.CURRENT:
                    self.lifecycle_status = previous.lifecycle_status
                    self.replaced_promise_id = previous.replaced_promise_id
                    self.replaced_at = previous.replaced_at
                    self.replaced_by_id = previous.replaced_by_id
                    self.cancellation_reason = previous.cancellation_reason
                    self.cancelled_at = previous.cancelled_at
                    self.cancelled_by_id = previous.cancelled_by_id
                    self.ended_by_closure_at = previous.ended_by_closure_at
                    self.closure_eligible_paid_snapshot = (
                        previous.closure_eligible_paid_snapshot
                    )
                    self.closure_remaining_promise_snapshot = (
                        previous.closure_remaining_promise_snapshot
                    )
                    self.closure_fulfillment_label = previous.closure_fulfillment_label
                    self.closure_fulfillment_basis = previous.closure_fulfillment_basis
                    self.closure_fulfillment_on_time = previous.closure_fulfillment_on_time
                elif previous.lifecycle_status == FeeFollowUpPaymentPromiseLifecycle.CURRENT:
                    allowed = {
                        FeeFollowUpPaymentPromiseLifecycle.CURRENT,
                        FeeFollowUpPaymentPromiseLifecycle.REPLACED,
                        FeeFollowUpPaymentPromiseLifecycle.CANCELLED,
                        FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE,
                    }
                    if self.lifecycle_status not in allowed:
                        self.lifecycle_status = previous.lifecycle_status
                    if self.lifecycle_status == FeeFollowUpPaymentPromiseLifecycle.CURRENT:
                        self.replaced_promise_id = previous.replaced_promise_id
                        self.replaced_at = previous.replaced_at
                        self.replaced_by_id = previous.replaced_by_id
                        self.cancellation_reason = previous.cancellation_reason
                        self.cancelled_at = previous.cancelled_at
                        self.cancelled_by_id = previous.cancelled_by_id
                        self.ended_by_closure_at = previous.ended_by_closure_at
                        self.closure_eligible_paid_snapshot = (
                            previous.closure_eligible_paid_snapshot
                        )
                        self.closure_remaining_promise_snapshot = (
                            previous.closure_remaining_promise_snapshot
                        )
                        self.closure_fulfillment_label = previous.closure_fulfillment_label
                        self.closure_fulfillment_basis = previous.closure_fulfillment_basis
                        self.closure_fulfillment_on_time = (
                            previous.closure_fulfillment_on_time
                        )
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        errors = {}
        if not self.follow_up_id:
            errors["follow_up"] = "A follow-up is required."
        if not self.source_interaction_id:
            errors["source_interaction"] = "A source interaction is required."
        elif self.source_interaction.outcome != FeeFollowUpInteractionOutcome.PROMISED_TO_PAY:
            errors["source_interaction"] = (
                "Payment promises require a Promised to Pay interaction."
            )
        elif (
            self.source_interaction.follow_up_id
            and self.follow_up_id
            and self.source_interaction.follow_up_id != self.follow_up_id
        ):
            errors["source_interaction"] = (
                "Source interaction must belong to the same follow-up."
            )
        if self.promised_payment_date is None:
            errors["promised_payment_date"] = "A promised payment date is required."
        if self.promised_payment_amount is not None and self.promised_payment_amount <= 0:
            errors["promised_payment_amount"] = (
                "Promised amount must be strictly positive when supplied."
            )
        if self.lifecycle_status == FeeFollowUpPaymentPromiseLifecycle.CANCELLED:
            if not (self.cancellation_reason or "").strip():
                errors["cancellation_reason"] = "A cancellation reason is required."
            if not self.cancelled_by_id or not self.cancelled_at:
                errors["lifecycle_status"] = (
                    "Cancelled promises require cancelled_by and cancelled_at."
                )
        if self.lifecycle_status == FeeFollowUpPaymentPromiseLifecycle.REPLACED:
            if not self.replaced_by_id or not self.replaced_at:
                errors["lifecycle_status"] = (
                    "Replaced promises require replaced_by and replaced_at."
                )
        if self.replaced_promise_id and self.replaced_promise_id == self.pk:
            errors["replaced_promise"] = "A promise cannot replace itself."
        if errors:
            raise ValidationError(errors)


class FeeFollowUpPromiseBaselinePayment(models.Model):
    """Durable Payment identities existing when a promise was recorded (P017-B3.3 / FP04).

    Identity boundary only — not a second collection ledger.
    """

    promise = models.ForeignKey(
        FeeFollowUpPaymentPromise,
        on_delete=models.PROTECT,
        related_name="baseline_payments",
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name="fee_followup_promise_baselines",
    )
    captured_at = models.DateTimeField(auto_now_add=True)
    captured_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_followup_promise_baselines_captured",
    )

    class Meta:
        ordering = ["promise_id", "payment_id"]
        verbose_name = "Fee follow-up promise baseline payment"
        verbose_name_plural = "Fee follow-up promise baseline payments"
        indexes = [
            models.Index(fields=["promise", "payment"]),
            models.Index(fields=["payment"]),
            models.Index(fields=["promise", "captured_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["promise", "payment"],
                name="finance_fupromisebaseline_unique_promise_payment",
            ),
        ]

    def __str__(self) -> str:
        return f"PromiseBaseline promise={self.promise_id} payment={self.payment_id}"

    def clean(self):
        super().clean()
        if self.promise_id and self.payment_id:
            admission_id = self.promise.follow_up.admission_id
            if self.payment.admission_id != admission_id:
                raise ValidationError(
                    {
                        "payment": (
                            "Baseline payment must belong to the same admission "
                            "as the promise follow-up."
                        )
                    }
                )


class FeeFollowUpInteractionCorrection(models.Model):
    """Append-only correction to communication fields (P017-B3.3 / FP12).

    Does not mutate the original interaction or operative promises.
    """

    original_interaction = models.ForeignKey(
        FeeFollowUpInteraction,
        on_delete=models.PROTECT,
        related_name="corrections",
    )
    corrected_contact_method = models.CharField(
        max_length=16,
        choices=FeeFollowUpContactMethod.choices,
        blank=True,
    )
    corrected_remarks = models.TextField(blank=True)
    correction_reason = models.TextField()
    corrected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fee_followup_interaction_corrections",
    )
    corrected_at = models.DateTimeField()

    class Meta:
        ordering = ["corrected_at", "id"]
        verbose_name = "Fee follow-up interaction correction"
        verbose_name_plural = "Fee follow-up interaction corrections"
        indexes = [
            models.Index(fields=["original_interaction", "corrected_at"]),
            models.Index(fields=["original_interaction", "id"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(correction_reason=""),
                name="finance_fuinteractioncorrection_reason_required",
            ),
        ]

    def __str__(self) -> str:
        return f"Correction interaction={self.original_interaction_id} id={self.pk}"

    def clean(self):
        super().clean()
        errors = {}
        if not (self.correction_reason or "").strip():
            errors["correction_reason"] = "A correction reason is required."
        method = (self.corrected_contact_method or "").strip()
        remarks = (self.corrected_remarks or "").strip()
        if not method and not remarks:
            errors["corrected_remarks"] = (
                "Provide a corrected contact method and/or corrected remarks."
            )
        if method:
            valid = {c.value for c in FeeFollowUpContactMethod}
            if method not in valid:
                errors["corrected_contact_method"] = "Select a valid contact method."
        if not self.corrected_by_id:
            errors["corrected_by"] = "Correction actor is required."
        if not self.corrected_at:
            errors["corrected_at"] = "Correction timestamp is required."
        if errors:
            raise ValidationError(errors)


class ExpenseCategory(models.Model):
    """Organization-wide operational expense category master (P018-B1 / EX01)."""

    name = models.CharField(max_length=120)
    code = models.CharField(max_length=32, null=True, blank=True)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expense_categories_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expense_categories_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "Expense category"
        verbose_name_plural = "Expense categories"
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="finance_expensecategory_name_ci_uniq",
            ),
            models.UniqueConstraint(
                fields=["code"],
                condition=models.Q(code__isnull=False),
                name="finance_expensecategory_code_uniq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["is_active", "name"],
                name="finance_expcat_active_name_idx",
            ),
        ]

    def __str__(self):
        return self.name


class ExpenseSequence(models.Model):
    """Annual EXP-YYYY-#### counter (P018-B2 / D-P018-06)."""

    year = models.PositiveIntegerField(unique=True)
    next_value = models.PositiveBigIntegerField(
        default=1,
        help_text="Next integer to allocate for EXP-{year}-#### (padding ≥ 4).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Expense number sequence"
        verbose_name_plural = "Expense number sequences"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_value__gte=1),
                name="finance_expensesequence_next_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(year__gte=2000),
                name="finance_expensesequence_year_plausible",
            ),
        ]

    def __str__(self) -> str:
        return f"EXP-{self.year} next={self.next_value}"


class Expense(models.Model):
    """Operational expense draft/submit foundation (P018-B2)."""

    class ApprovalStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_APPROVAL = "PENDING_APPROVAL", "Pending approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    class FundingClassification(models.TextChoices):
        ORG_OBLIGATION = "ORG_OBLIGATION", "Organization obligation"
        ORG_ALREADY_PAID = "ORG_ALREADY_PAID", "Already paid by organization"
        EMPLOYEE_FUNDED = "EMPLOYEE_FUNDED", "Employee funded (claim metadata)"

    expense_number = models.CharField(max_length=32, null=True, blank=True, unique=True)
    centre = models.ForeignKey(
        "core.Centre",
        on_delete=models.PROTECT,
        related_name="expenses",
    )
    centre_code_snapshot = models.CharField(max_length=16)
    centre_name_snapshot = models.CharField(max_length=120)
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.PROTECT,
        related_name="expenses",
    )
    category_name_snapshot = models.CharField(max_length=120)
    category_code_snapshot = models.CharField(max_length=32, blank=True, default="")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    expense_date = models.DateField(db_index=True)
    due_date = models.DateField(null=True, blank=True)
    vendor_name = models.CharField(max_length=200)
    vendor_contact = models.CharField(max_length=200, blank=True, default="")
    vendor_phone = models.CharField(max_length=20, blank=True, default="")
    vendor_email = models.EmailField(blank=True, default="")
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    supplier_gstin = models.CharField(max_length=15, blank=True, default="")
    invoice_number = models.CharField(max_length=64, blank=True, default="")
    invoice_date = models.DateField(null=True, blank=True)
    taxable_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    cgst_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    sgst_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    igst_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    other_charges = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    invoice_total = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    documents_available = models.BooleanField(default=False)
    missing_document_reason = models.TextField(blank=True, default="")
    backdated_reason = models.TextField(blank=True, default="")
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.DRAFT,
        db_index=True,
    )
    funding_classification = models.CharField(
        max_length=20,
        choices=FundingClassification.choices,
        default=FundingClassification.ORG_OBLIGATION,
    )
    is_capital = models.BooleanField(default=False)
    incurred_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_incurred",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_updated",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_submitted",
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_approved",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_rejected",
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses_cancelled",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default="")
    submission_version = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-expense_date", "-id"]
        verbose_name = "Expense"
        verbose_name_plural = "Expenses"
        indexes = [
            models.Index(fields=["expense_date"]),
            models.Index(fields=["approval_status"]),
            models.Index(fields=["centre"]),
            models.Index(fields=["category"]),
            models.Index(fields=["vendor_name"]),
            models.Index(fields=["approval_status", "expense_date"]),
            models.Index(fields=["created_by"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=Decimal("0.01")),
                name="finance_expense_amount_positive",
            ),
        ]

    def __str__(self) -> str:
        label = self.expense_number or f"draft#{self.pk}"
        return f"{label} — {self.title}"

    def clean(self):
        super().clean()
        errors = {}
        tax_fields = (
            self.taxable_amount,
            self.cgst_amount,
            self.sgst_amount,
            self.igst_amount,
            self.other_charges,
        )
        any_tax = any(v is not None for v in tax_fields) or self.invoice_total is not None
        if any_tax:
            taxable = self.taxable_amount or Decimal("0.00")
            cgst = self.cgst_amount or Decimal("0.00")
            sgst = self.sgst_amount or Decimal("0.00")
            igst = self.igst_amount or Decimal("0.00")
            other = self.other_charges or Decimal("0.00")
            parts_sum = taxable + cgst + sgst + igst + other
            if parts_sum != self.amount:
                errors["amount"] = (
                    "Taxable amount plus CGST, SGST, IGST, and other charges "
                    "must equal the expense amount."
                )
            if self.invoice_total is not None and self.invoice_total != self.amount:
                errors["invoice_total"] = "Invoice total must equal the expense amount."
        if errors:
            raise ValidationError(errors)


class ExpenseAttachment(models.Model):
    """Supporting document for an expense (P018-B2)."""

    class DocumentType(models.TextChoices):
        INVOICE = "INVOICE", "Invoice"
        PAYMENT_PROOF = "PAYMENT_PROOF", "Payment proof"
        OTHER = "OTHER", "Other"

    expense = models.ForeignKey(
        Expense,
        on_delete=models.PROTECT,
        related_name="attachments",
    )
    expense_payment = models.ForeignKey(
        "ExpensePayment",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="attachments",
    )
    document_type = models.CharField(max_length=20, choices=DocumentType.choices)
    file = models.FileField(
        upload_to="expenses/%Y/%m/",
        storage=private_expense_storage,
    )
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    byte_size = models.PositiveBigIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expense_attachments_uploaded",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-uploaded_at", "-id"]
        verbose_name = "Expense attachment"
        verbose_name_plural = "Expense attachments"
        indexes = [
            models.Index(fields=["expense", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.original_filename} ({self.document_type})"


class ExpenseApprovalHistory(models.Model):
    """Immutable approval lifecycle events for an expense (P018-B3)."""

    class EventType(models.TextChoices):
        SUBMIT = "SUBMIT", "Submit"
        WITHDRAW = "WITHDRAW", "Withdraw"
        APPROVE = "APPROVE", "Approve"
        REJECT = "REJECT", "Reject"
        REOPEN = "REOPEN", "Reopen"
        CANCEL = "CANCEL", "Cancel"

    expense = models.ForeignKey(
        Expense,
        on_delete=models.PROTECT,
        related_name="approval_history",
    )
    event_type = models.CharField(max_length=20, choices=EventType.choices)
    from_status = models.CharField(max_length=20)
    to_status = models.CharField(max_length=20)
    submission_version = models.PositiveIntegerField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expense_approval_actions",
    )
    acted_at = models.DateTimeField(auto_now_add=True)
    reason = models.TextField(blank=True, default="")
    amount_snapshot = models.DecimalField(max_digits=12, decimal_places=2)
    centre_id_snapshot = models.PositiveIntegerField(null=True, blank=True)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["acted_at", "id"]
        verbose_name = "Expense approval history"
        verbose_name_plural = "Expense approval histories"
        indexes = [
            models.Index(fields=["expense", "acted_at"]),
            models.Index(fields=["expense", "submission_version"]),
        ]

    def __str__(self) -> str:
        return f"{self.expense_id} {self.event_type} v{self.submission_version}"


class ExpensePaymentSequence(models.Model):
    """Annual EXPPAY-YYYY-#### counter (P018-B4 / D-P018-07)."""

    year = models.PositiveIntegerField(unique=True)
    next_value = models.PositiveBigIntegerField(
        default=1,
        help_text="Next integer to allocate for EXPPAY-{year}-#### (padding ≥ 4).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Expense payment number sequence"
        verbose_name_plural = "Expense payment number sequences"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_value__gte=1),
                name="finance_exppayseq_next_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(year__gte=2000),
                name="finance_exppayseq_year_plausible",
            ),
        ]

    def __str__(self) -> str:
        return f"EXPPAY-{self.year} next={self.next_value}"


class ExpensePayment(models.Model):
    """Posted settlement / retrospective / reimbursement for an approved expense (P018-B4)."""

    class Mode(models.TextChoices):
        CASH = "CASH", "Cash"
        UPI = "UPI", "UPI"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank transfer"
        CARD = "CARD", "Card"

    class PaymentKind(models.TextChoices):
        VENDOR_SETTLEMENT = "VENDOR_SETTLEMENT", "Vendor settlement"
        RETROSPECTIVE_ORG = "RETROSPECTIVE_ORG", "Retrospective organization payment"
        REIMBURSEMENT = "REIMBURSEMENT", "Employee reimbursement"

    class SourceOfFunds(models.TextChoices):
        ORG_CASH = "ORG_CASH", "Organization cash"
        ORG_BANK = "ORG_BANK", "Organization bank"
        EMPLOYEE_PERSONAL = "EMPLOYEE_PERSONAL", "Employee personal"

    class Status(models.TextChoices):
        POSTED = "POSTED", "Posted"
        REVERSED = "REVERSED", "Reversed"

    payment_number = models.CharField(max_length=32, unique=True)
    expense = models.ForeignKey(
        Expense,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    payment_date = models.DateField(db_index=True)
    mode = models.CharField(max_length=20, choices=Mode.choices)
    transaction_reference = models.CharField(max_length=64, blank=True, default="")
    recipient = models.CharField(max_length=200, blank=True, default="")
    payment_kind = models.CharField(
        max_length=24,
        choices=PaymentKind.choices,
        default=PaymentKind.VENDOR_SETTLEMENT,
    )
    source_of_funds = models.CharField(
        max_length=20,
        choices=SourceOfFunds.choices,
        blank=True,
        default="",
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.POSTED,
        db_index=True,
    )
    remarks = models.TextField(blank=True, default="")
    backdate_reason = models.TextField(blank=True, default="")
    is_retrospective = models.BooleanField(default=False)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expense_payments_recorded",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expense_payments_reversed",
    )
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversal_reason = models.TextField(blank=True, default="")
    expense_number_snapshot = models.CharField(max_length=32)
    centre_id_snapshot = models.PositiveIntegerField()
    centre_code_snapshot = models.CharField(max_length=16)
    centre_name_snapshot = models.CharField(max_length=120)
    approved_amount_snapshot = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["-payment_date", "-id"]
        verbose_name = "Expense payment"
        verbose_name_plural = "Expense payments"
        indexes = [
            models.Index(fields=["payment_date"]),
            models.Index(fields=["status"]),
            models.Index(fields=["expense", "status"]),
            models.Index(fields=["status", "payment_date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=Decimal("0.01")),
                name="finance_exppay_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status="POSTED")
                        & models.Q(reversed_by__isnull=True)
                        & models.Q(reversed_at__isnull=True)
                        & models.Q(reversal_reason="")
                    )
                    | (
                        models.Q(status="REVERSED")
                        & models.Q(reversed_by__isnull=False)
                        & models.Q(reversed_at__isnull=False)
                        & ~models.Q(reversal_reason="")
                    )
                ),
                name="finance_exppay_reversal_metadata_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.payment_number} ({self.amount})"

    def save(self, *args, **kwargs):
        """Freeze posted financial facts (application paths; not DB triggers). P021-B4 / F-FIN-01."""
        if self.pk:
            previous = ExpensePayment.objects.filter(pk=self.pk).first()
            if previous:
                self.payment_number = previous.payment_number
                self.expense_id = previous.expense_id
                self.amount = previous.amount
                self.payment_date = previous.payment_date
                self.mode = previous.mode
                self.transaction_reference = previous.transaction_reference
                self.recipient = previous.recipient
                self.payment_kind = previous.payment_kind
                self.source_of_funds = previous.source_of_funds
                self.remarks = previous.remarks
                self.backdate_reason = previous.backdate_reason
                self.is_retrospective = previous.is_retrospective
                self.recorded_by_id = previous.recorded_by_id
                self.idempotency_key = previous.idempotency_key
                self.expense_number_snapshot = previous.expense_number_snapshot
                self.centre_id_snapshot = previous.centre_id_snapshot
                self.centre_code_snapshot = previous.centre_code_snapshot
                self.centre_name_snapshot = previous.centre_name_snapshot
                self.approved_amount_snapshot = previous.approved_amount_snapshot
                if previous.status == self.Status.REVERSED:
                    self.status = previous.status
                    self.reversed_by_id = previous.reversed_by_id
                    self.reversed_at = previous.reversed_at
                    self.reversal_reason = previous.reversal_reason
                elif self.status != self.Status.REVERSED:
                    self.status = previous.status
                    self.reversed_by = None
                    self.reversed_at = None
                    self.reversal_reason = ""
        super().save(*args, **kwargs)


class RecurringExpenseSequence(models.Model):
    """Annual REC-YYYY-#### counter (P018-B5 / RE02)."""

    year = models.PositiveIntegerField(unique=True)
    next_value = models.PositiveBigIntegerField(
        default=1,
        help_text="Next integer to allocate for REC-{year}-#### (padding >= 4).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Recurring expense number sequence"
        verbose_name_plural = "Recurring expense number sequences"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_value__gte=1),
                name="finance_recexpseq_next_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(year__gte=2000),
                name="finance_recexpseq_year_plausible",
            ),
        ]

    def __str__(self) -> str:
        return f"REC-{self.year} next={self.next_value}"


class RecurringExpense(models.Model):
    """Centre-scoped recurring expense planning template (P018-B5). Not a liability."""

    class AmountType(models.TextChoices):
        FIXED = "FIXED", "Fixed"
        VARIABLE = "VARIABLE", "Variable"

    class Frequency(models.TextChoices):
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        HALF_YEARLY = "HALF_YEARLY", "Half-yearly"
        ANNUALLY = "ANNUALLY", "Annually"
        CUSTOM = "CUSTOM", "Custom"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        PAUSED = "PAUSED", "Paused"
        RETIRED = "RETIRED", "Retired"

    recurring_number = models.CharField(max_length=32, unique=True, editable=False)
    centre = models.ForeignKey(
        "core.Centre",
        on_delete=models.PROTECT,
        related_name="recurring_expenses",
    )
    centre_code_snapshot = models.CharField(max_length=16)
    centre_name_snapshot = models.CharField(max_length=120)
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.PROTECT,
        related_name="recurring_expenses",
    )
    category_name_snapshot = models.CharField(max_length=120)
    category_code_snapshot = models.CharField(max_length=32, blank=True, default="")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    vendor_name = models.CharField(max_length=200)
    vendor_contact = models.CharField(max_length=200, blank=True, default="")
    amount_type = models.CharField(
        max_length=16,
        choices=AmountType.choices,
        default=AmountType.FIXED,
    )
    expected_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    frequency = models.CharField(max_length=16, choices=Frequency.choices)
    custom_interval_days = models.PositiveIntegerField(null=True, blank=True)
    schedule_anchor_date = models.DateField(
        help_text="Calendar anchor for day-of-month / period alignment (Asia/Kolkata).",
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    next_due_date = models.DateField(null=True, blank=True, db_index=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
        db_index=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recurring_expenses_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recurring_expenses_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["next_due_date", "recurring_number", "id"]
        verbose_name = "Recurring expense"
        verbose_name_plural = "Recurring expenses"
        indexes = [
            models.Index(fields=["status", "next_due_date"]),
            models.Index(fields=["centre", "status"]),
            models.Index(fields=["category"]),
            models.Index(fields=["frequency"]),
            models.Index(fields=["vendor_name"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(amount_type="VARIABLE")
                    | models.Q(
                        amount_type="FIXED",
                        expected_amount__isnull=False,
                        expected_amount__gte=Decimal("0.01"),
                    )
                ),
                name="finance_recexp_fixed_amount_required",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(expected_amount__isnull=True)
                    | models.Q(expected_amount__gte=Decimal("0.01"))
                ),
                name="finance_recexp_expected_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(frequency="CUSTOM")
                        & models.Q(custom_interval_days__isnull=False)
                        & models.Q(custom_interval_days__gte=1)
                    )
                    | (
                        ~models.Q(frequency="CUSTOM")
                        & models.Q(custom_interval_days__isnull=True)
                    )
                ),
                name="finance_recexp_custom_interval_rules",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(end_date__isnull=True)
                    | models.Q(end_date__gte=models.F("start_date"))
                ),
                name="finance_recexp_end_after_start",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.recurring_number} — {self.title}"

    def clean(self):
        super().clean()
        errors = {}
        if self.amount_type == self.AmountType.FIXED and self.expected_amount is None:
            errors["expected_amount"] = "Expected amount is required for fixed templates."
        if self.frequency == self.Frequency.CUSTOM:
            if not self.custom_interval_days or self.custom_interval_days < 1:
                errors["custom_interval_days"] = "Custom interval must be a positive number of days."
        elif self.custom_interval_days is not None:
            errors["custom_interval_days"] = "Custom interval applies only to CUSTOM frequency."
        if self.end_date and self.start_date and self.end_date < self.start_date:
            errors["end_date"] = "End date cannot be before start date."
        if errors:
            raise ValidationError(errors)


class RecurringExpenseOccurrence(models.Model):
    """Stable period identity for a recurring template (P018-B5 / RE11)."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending generation"
        GENERATED = "GENERATED", "Generated"
        SKIPPED = "SKIPPED", "Skipped"

    recurring = models.ForeignKey(
        RecurringExpense,
        on_delete=models.PROTECT,
        related_name="occurrences",
    )
    period_key = models.CharField(
        max_length=64,
        help_text="Stable intended-period identity; independent of mutable due dates.",
    )
    series_index = models.PositiveIntegerField(
        help_text="0-based index in the template schedule series from start_date.",
    )
    due_date = models.DateField(db_index=True)
    original_due_date = models.DateField(
        help_text="Due date at first materialization; preserved after revisions.",
    )
    expected_amount_snapshot = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    expense = models.OneToOneField(
        Expense,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recurring_occurrence",
    )
    actual_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    amount_deviation_reason = models.TextField(blank=True, default="")
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recurring_occurrences_generated",
    )
    generated_at = models.DateTimeField(null=True, blank=True)
    skipped_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recurring_occurrences_skipped",
    )
    skipped_at = models.DateTimeField(null=True, blank=True)
    skip_reason = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["due_date", "series_index", "id"]
        verbose_name = "Recurring expense occurrence"
        verbose_name_plural = "Recurring expense occurrences"
        constraints = [
            models.UniqueConstraint(
                fields=["recurring", "period_key"],
                name="finance_recexpocc_period_uniq",
            ),
            models.UniqueConstraint(
                fields=["recurring", "series_index"],
                name="finance_recexpocc_series_uniq",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status="GENERATED")
                        & models.Q(expense__isnull=False)
                    )
                    | (
                        ~models.Q(status="GENERATED")
                        & models.Q(expense__isnull=True)
                    )
                ),
                name="finance_recexpocc_generated_expense_link",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status="SKIPPED")
                        & ~models.Q(skip_reason="")
                    )
                    | ~models.Q(status="SKIPPED")
                ),
                name="finance_recexpocc_skip_reason_required",
            ),
        ]
        indexes = [
            models.Index(fields=["recurring", "status", "due_date"]),
            models.Index(fields=["status", "due_date"]),
        ]

    def __str__(self) -> str:
        return f"{self.recurring_id}:{self.period_key} ({self.status})"


class RecurringExpenseChangeHistory(models.Model):
    """Append-only lifecycle and configuration history for recurring templates."""

    class EventType(models.TextChoices):
        CREATED = "CREATED", "Created"
        CONFIG_REVISED = "CONFIG_REVISED", "Configuration revised"
        PAUSED = "PAUSED", "Paused"
        RESUMED = "RESUMED", "Resumed"
        RETIRED = "RETIRED", "Retired"

    recurring = models.ForeignKey(
        RecurringExpense,
        on_delete=models.PROTECT,
        related_name="change_history",
    )
    event_type = models.CharField(max_length=20, choices=EventType.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recurring_expense_changes",
    )
    acted_at = models.DateTimeField(auto_now_add=True)
    reason = models.TextField(blank=True, default="")
    from_status = models.CharField(max_length=16, blank=True, default="")
    to_status = models.CharField(max_length=16, blank=True, default="")
    pause_start_date = models.DateField(null=True, blank=True)
    pause_end_date = models.DateField(null=True, blank=True)
    config_before = models.JSONField(default=dict, blank=True)
    config_after = models.JSONField(default=dict, blank=True)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["acted_at", "id"]
        verbose_name = "Recurring expense change history"
        verbose_name_plural = "Recurring expense change histories"
        indexes = [
            models.Index(fields=["recurring", "acted_at"]),
            models.Index(fields=["event_type", "acted_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.recurring_id} {self.event_type} @{self.acted_at}"


class FacultyCompensationAgreementSequence(models.Model):
    """Annual FCA-YYYY-#### counter (P019-B1 / D-P019-03)."""

    year = models.PositiveIntegerField(unique=True)
    next_value = models.PositiveBigIntegerField(
        default=1,
        help_text="Next integer to allocate for FCA-{year}-#### (padding ≥ 4).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Faculty compensation agreement sequence"
        verbose_name_plural = "Faculty compensation agreement sequences"

    def __str__(self) -> str:
        return f"FCA-{self.year}- next={self.next_value}"


class FacultyCompensationAgreement(models.Model):
    """Faculty compensation configuration master (P019-B1). Not an obligation or payout."""

    class Scheme(models.TextChoices):
        FIXED = "FIXED", "Fixed amount"
        PERCENT_COLLECTIONS = "PERCENT_COLLECTIONS", "Percent of attributed collections"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ACTIVE = "ACTIVE", "Active"
        SUPERSEDED = "SUPERSEDED", "Superseded"
        CANCELLED = "CANCELLED", "Cancelled"

    agreement_number = models.CharField(max_length=32, null=True, blank=True, unique=True)
    faculty = models.ForeignKey(
        "faculty.Faculty",
        on_delete=models.PROTECT,
        related_name="compensation_agreements",
    )
    centre = models.ForeignKey(
        "core.Centre",
        on_delete=models.PROTECT,
        related_name="faculty_compensation_agreements",
    )
    centre_code_snapshot = models.CharField(max_length=16)
    centre_name_snapshot = models.CharField(max_length=120)
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.PROTECT,
        related_name="faculty_compensation_agreements",
    )
    course_name_snapshot = models.CharField(max_length=120)
    course_code_snapshot = models.CharField(max_length=16, blank=True, default="")
    faculty_name_snapshot = models.CharField(max_length=100)
    scheme = models.CharField(max_length=24, choices=Scheme.choices)
    fixed_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    percent_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0.01")),
            MaxValueValidator(Decimal("100.00")),
        ],
    )
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )
    notes = models.TextField(blank=True, default="")
    activated_at = models.DateTimeField(null=True, blank=True)
    activated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_agreements_activated",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_agreements_cancelled",
    )
    cancellation_reason = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_agreements_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_agreements_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        verbose_name = "Faculty compensation agreement"
        verbose_name_plural = "Faculty compensation agreements"
        indexes = [
            models.Index(fields=["status", "effective_from"]),
            models.Index(fields=["faculty", "course", "centre", "status"]),
            models.Index(fields=["centre", "status"]),
            models.Index(fields=["scheme", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(scheme="FIXED")
                        & models.Q(fixed_amount__isnull=False)
                        & models.Q(percent_rate__isnull=True)
                    )
                    | (
                        models.Q(scheme="PERCENT_COLLECTIONS")
                        & models.Q(percent_rate__isnull=False)
                        & models.Q(fixed_amount__isnull=True)
                    )
                ),
                name="finance_fca_scheme_fields_consistent",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(effective_to__isnull=True)
                    | models.Q(effective_to__gte=models.F("effective_from"))
                ),
                name="finance_fca_effective_range_valid",
            ),
        ]

    def __str__(self) -> str:
        label = self.agreement_number or f"draft-{self.pk}"
        return f"{label} — {self.faculty_name_snapshot}"

    @property
    def is_active_status(self) -> bool:
        return self.status == self.Status.ACTIVE


class FacultyCompensationAgreementChangeHistory(models.Model):
    """Append-only configuration lifecycle history (P019-B1)."""

    class EventType(models.TextChoices):
        CREATED = "CREATED", "Created"
        REVISED = "REVISED", "Revised"
        ACTIVATED = "ACTIVATED", "Activated"
        DEACTIVATED = "DEACTIVATED", "Deactivated"
        SUPERSEDED = "SUPERSEDED", "Superseded"

    agreement = models.ForeignKey(
        FacultyCompensationAgreement,
        on_delete=models.PROTECT,
        related_name="change_history",
    )
    event_type = models.CharField(max_length=20, choices=EventType.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_agreement_changes",
    )
    acted_at = models.DateTimeField(auto_now_add=True)
    reason = models.TextField(blank=True, default="")
    from_status = models.CharField(max_length=16, blank=True, default="")
    to_status = models.CharField(max_length=16, blank=True, default="")
    config_before = models.JSONField(default=dict, blank=True)
    config_after = models.JSONField(default=dict, blank=True)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["acted_at", "id"]
        verbose_name = "Faculty compensation agreement change history"
        verbose_name_plural = "Faculty compensation agreement change histories"
        indexes = [
            models.Index(fields=["agreement", "acted_at"]),
            models.Index(fields=["event_type", "acted_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.agreement_id} {self.event_type} @{self.acted_at}"


class FacultyCompensationEntitlementSequence(models.Model):
    """Annual FCE-YYYY-#### counter (P019-B2 / FC14 / D-P019-03)."""

    year = models.PositiveIntegerField(unique=True)
    next_value = models.PositiveBigIntegerField(
        default=1,
        help_text="Next integer to allocate for FCE-{year}-#### (padding ≥ 4).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Faculty compensation entitlement sequence"
        verbose_name_plural = "Faculty compensation entitlement sequences"

    def __str__(self) -> str:
        return f"FCE-{self.year}- next={self.next_value}"


class FacultyCompensationEntitlement(models.Model):
    """Draft/submitted faculty compensation obligation (P019-B2). Not a payout."""

    class ApprovalStatus(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING_APPROVAL = "PENDING_APPROVAL", "Pending approval"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    entitlement_number = models.CharField(max_length=32, null=True, blank=True, unique=True)
    agreement = models.ForeignKey(
        FacultyCompensationAgreement,
        on_delete=models.PROTECT,
        related_name="entitlements",
    )
    faculty = models.ForeignKey(
        "faculty.Faculty",
        on_delete=models.PROTECT,
        related_name="compensation_entitlements",
    )
    faculty_name_snapshot = models.CharField(max_length=100)
    centre = models.ForeignKey(
        "core.Centre",
        on_delete=models.PROTECT,
        related_name="faculty_compensation_entitlements",
    )
    centre_code_snapshot = models.CharField(max_length=16)
    centre_name_snapshot = models.CharField(max_length=120)
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.PROTECT,
        related_name="faculty_compensation_entitlements",
    )
    course_name_snapshot = models.CharField(max_length=120)
    course_code_snapshot = models.CharField(max_length=16, blank=True, default="")
    batch = models.ForeignKey(
        "batches.Batch",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="faculty_compensation_entitlements",
    )
    batch_number_snapshot = models.CharField(max_length=40, blank=True, default="")
    period_start = models.DateField()
    period_end = models.DateField()
    scheme_snapshot = models.CharField(
        max_length=24,
        choices=FacultyCompensationAgreement.Scheme.choices,
    )
    agreement_number_snapshot = models.CharField(max_length=32, blank=True, default="")
    fixed_amount_snapshot = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    percent_rate_snapshot = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    base_collections_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    calculated_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    base_payment_frontier = models.PositiveBigIntegerField(null=True, blank=True)
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.DRAFT,
        db_index=True,
    )
    submission_version = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True, default="")
    submitted_at = models.DateTimeField(null=True, blank=True)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_entitlements_submitted",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_entitlements_approved",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_entitlements_rejected",
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_entitlements_cancelled",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_entitlements_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_entitlements_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        verbose_name = "Faculty compensation entitlement"
        verbose_name_plural = "Faculty compensation entitlements"
        indexes = [
            models.Index(fields=["approval_status", "period_start"]),
            models.Index(fields=["faculty", "course", "centre", "approval_status"]),
            models.Index(fields=["agreement", "approval_status"]),
            models.Index(fields=["centre", "approval_status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="finance_fce_period_range_valid",
            ),
        ]

    def __str__(self) -> str:
        label = self.entitlement_number or f"draft-{self.pk}"
        return f"{label} — {self.faculty_name_snapshot}"


class FacultyCompensationApprovalHistory(models.Model):
    """Append-only entitlement lifecycle history (P019-B2+)."""

    class EventType(models.TextChoices):
        CREATED = "CREATED", "Created"
        REVISED = "REVISED", "Revised"
        SUBMITTED = "SUBMITTED", "Submitted"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        REOPENED = "REOPENED", "Reopened"
        CANCELLED = "CANCELLED", "Cancelled"

    entitlement = models.ForeignKey(
        FacultyCompensationEntitlement,
        on_delete=models.PROTECT,
        related_name="approval_history",
    )
    event_type = models.CharField(max_length=20, choices=EventType.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_approval_events",
    )
    acted_at = models.DateTimeField(auto_now_add=True)
    reason = models.TextField(blank=True, default="")
    from_status = models.CharField(max_length=20, blank=True, default="")
    to_status = models.CharField(max_length=20, blank=True, default="")
    amount_snapshot = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    base_snapshot = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    submission_version = models.PositiveIntegerField(default=0)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["acted_at", "id"]
        verbose_name = "Faculty compensation approval history"
        verbose_name_plural = "Faculty compensation approval histories"
        indexes = [
            models.Index(fields=["entitlement", "acted_at"]),
            models.Index(fields=["event_type", "acted_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.entitlement_id} {self.event_type} @{self.acted_at}"


class FacultyCompensationPayoutSequence(models.Model):
    """Annual FCPAY-YYYY-#### counter (P019-B4 / FC14)."""

    year = models.PositiveIntegerField(unique=True)
    next_value = models.PositiveBigIntegerField(
        default=1,
        help_text="Next integer to allocate for FCPAY-{year}-#### (padding ≥ 4).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Faculty compensation payout sequence"
        verbose_name_plural = "Faculty compensation payout sequences"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(next_value__gte=1),
                name="finance_fcpayseq_next_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(year__gte=2000),
                name="finance_fcpayseq_year_plausible",
            ),
        ]

    def __str__(self) -> str:
        return f"FCPAY-{self.year} next={self.next_value}"


class FacultyCompensationPayout(models.Model):
    """Posted faculty compensation payout (P019-B4). Not an ExpensePayment."""

    class Mode(models.TextChoices):
        CASH = "CASH", "Cash"
        UPI = "UPI", "UPI"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
        CARD = "CARD", "Card"

    class Status(models.TextChoices):
        POSTED = "POSTED", "Posted"
        REVERSED = "REVERSED", "Reversed"

    payout_number = models.CharField(max_length=32, unique=True, editable=False)
    entitlement = models.ForeignKey(
        FacultyCompensationEntitlement,
        on_delete=models.PROTECT,
        related_name="payouts",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    payment_date = models.DateField(db_index=True)
    mode = models.CharField(max_length=20, choices=Mode.choices)
    transaction_reference = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.POSTED,
        db_index=True,
    )
    remarks = models.TextField(blank=True, default="")
    backdate_reason = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_payouts_recorded",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="faculty_compensation_payouts_reversed",
    )
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversal_reason = models.TextField(blank=True, default="")
    # Historical attribution snapshots (FC15 / FPAY24).
    centre = models.ForeignKey(
        "core.Centre",
        on_delete=models.PROTECT,
        related_name="faculty_compensation_payouts",
    )
    centre_code_snapshot = models.CharField(max_length=16)
    centre_name_snapshot = models.CharField(max_length=120)
    faculty_id_snapshot = models.PositiveIntegerField()
    faculty_name_snapshot = models.CharField(max_length=100)
    course_id_snapshot = models.PositiveIntegerField()
    course_name_snapshot = models.CharField(max_length=120)
    course_code_snapshot = models.CharField(max_length=16, blank=True, default="")
    batch_id_snapshot = models.PositiveIntegerField(null=True, blank=True)
    batch_number_snapshot = models.CharField(max_length=40, blank=True, default="")
    entitlement_number_snapshot = models.CharField(max_length=32)
    agreement_number_snapshot = models.CharField(max_length=32, blank=True, default="")
    scheme_snapshot = models.CharField(max_length=24)
    approved_amount_snapshot = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["-payment_date", "-id"]
        verbose_name = "Faculty compensation payout"
        verbose_name_plural = "Faculty compensation payouts"
        indexes = [
            models.Index(fields=["payment_date"]),
            models.Index(fields=["status"]),
            models.Index(fields=["entitlement", "status"]),
            models.Index(fields=["centre", "status"]),
            models.Index(fields=["status", "payment_date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=Decimal("0.01")),
                name="finance_fcpay_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(status="POSTED")
                        & models.Q(reversed_by__isnull=True)
                        & models.Q(reversed_at__isnull=True)
                        & models.Q(reversal_reason="")
                    )
                    | (
                        models.Q(status="REVERSED")
                        & models.Q(reversed_by__isnull=False)
                        & models.Q(reversed_at__isnull=False)
                        & ~models.Q(reversal_reason="")
                    )
                ),
                name="finance_fcpay_reversal_metadata_consistent",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.payout_number} ({self.amount})"

    def save(self, *args, **kwargs):
        if self.pk:
            previous = FacultyCompensationPayout.objects.filter(pk=self.pk).first()
            if previous:
                self.payout_number = previous.payout_number
                self.entitlement_id = previous.entitlement_id
                self.amount = previous.amount
                self.payment_date = previous.payment_date
                self.mode = previous.mode
                self.transaction_reference = previous.transaction_reference
                self.remarks = previous.remarks
                self.backdate_reason = previous.backdate_reason
                self.recorded_by_id = previous.recorded_by_id
                self.idempotency_key = previous.idempotency_key
                self.centre_id = previous.centre_id
                self.centre_code_snapshot = previous.centre_code_snapshot
                self.centre_name_snapshot = previous.centre_name_snapshot
                self.faculty_id_snapshot = previous.faculty_id_snapshot
                self.faculty_name_snapshot = previous.faculty_name_snapshot
                self.course_id_snapshot = previous.course_id_snapshot
                self.course_name_snapshot = previous.course_name_snapshot
                self.course_code_snapshot = previous.course_code_snapshot
                self.batch_id_snapshot = previous.batch_id_snapshot
                self.batch_number_snapshot = previous.batch_number_snapshot
                self.entitlement_number_snapshot = previous.entitlement_number_snapshot
                self.agreement_number_snapshot = previous.agreement_number_snapshot
                self.scheme_snapshot = previous.scheme_snapshot
                self.approved_amount_snapshot = previous.approved_amount_snapshot
                if previous.status == self.Status.REVERSED:
                    self.status = previous.status
                    self.reversed_by_id = previous.reversed_by_id
                    self.reversed_at = previous.reversed_at
                    self.reversal_reason = previous.reversal_reason
                elif self.status != self.Status.REVERSED:
                    self.status = previous.status
                    self.reversed_by = None
                    self.reversed_at = None
                    self.reversal_reason = ""
        super().save(*args, **kwargs)
