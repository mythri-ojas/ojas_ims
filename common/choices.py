from django.db import models


class EnquirySource(models.TextChoices):
    WALK_IN = "WALK_IN", "Walk-in"
    PHONE = "PHONE", "Phone"
    WHATSAPP = "WHATSAPP", "WhatsApp"
    WEBSITE = "WEBSITE", "Website"
    SOCIAL_MEDIA = "SOCIAL_MEDIA", "Social Media"
    REFERRAL = "REFERRAL", "Referral"


class EnquiryStatus(models.TextChoices):
    NEW = "NEW", "New"
    CONTACTED = "CONTACTED", "Contacted"
    FOLLOW_UP = "FOLLOW_UP", "Follow-up"
    INTERESTED = "INTERESTED", "Interested"
    NOT_INTERESTED = "NOT_INTERESTED", "Not Interested"
    CONVERTED = "CONVERTED", "Joined/Converted"
    CLOSED = "CLOSED", "Closed"


class FollowUpAction(models.TextChoices):
    CALLED = "CALLED", "Called"
    WHATSAPP = "WHATSAPP", "WhatsApp"
    VISIT = "VISIT", "Visit"
    EMAIL = "EMAIL", "Email"
    OTHER = "OTHER", "Other"


class FacultyType(models.TextChoices):
    FULL_TIME = "FULL_TIME", "Full-time"
    PART_TIME = "PART_TIME", "Part-time"
    VISITING = "VISITING", "Visiting"


class BatchStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", "Scheduled"
    ONGOING = "ONGOING", "Ongoing"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class AdmissionStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    CANCELLED = "CANCELLED", "Cancelled"


class PaymentMode(models.TextChoices):
    CASH = "CASH", "Cash"
    UPI = "UPI", "UPI"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
    CARD = "CARD", "Card"


class PaymentStatus(models.TextChoices):
    POSTED = "POSTED", "Posted"
    REVERSED = "REVERSED", "Reversed"


class AdmissionPaymentStatus(models.TextChoices):
    UNPAID = "UNPAID", "Unpaid"
    PARTIALLY_PAID = "PARTIALLY_PAID", "Partially Paid"
    FULLY_PAID = "FULLY_PAID", "Fully Paid"
    NO_FEE_DUE = "NO_FEE_DUE", "No Fee Due"


class FeeChangeRequestStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class ReceiptStatus(models.TextChoices):
    ISSUED = "ISSUED", "Issued"
    VOID = "VOID", "Void"


class FeeScheduleStatus(models.TextChoices):
    """Lifecycle for FeeSchedule headers (P017-B2.1). Review Required is separate."""

    DRAFT = "DRAFT", "Draft"
    ACTIVE = "ACTIVE", "Active"
    SUPERSEDED = "SUPERSEDED", "Superseded"
    CANCELLED = "CANCELLED", "Cancelled"


class PaymentAllocationStatus(models.TextChoices):
    """Lifecycle for PaymentAllocation attribution rows (P017-B2.3)."""

    ACTIVE = "ACTIVE", "Active"
    REVERSED = "REVERSED", "Reversed"


class FeeScheduleReviewEventType(models.TextChoices):
    """Review-trigger classification for FeeScheduleReviewEvent (P017-B2.4)."""

    BASELINE_PAYMENT_REVERSED = "BASELINE_PAYMENT_REVERSED", "Baseline payment reversed"
    ALLOCATED_PAYMENT_REVERSED = "ALLOCATED_PAYMENT_REVERSED", "Allocated payment reversed"
    PARTIAL_ALLOCATION_PAYMENT_REVERSED = (
        "PARTIAL_ALLOCATION_PAYMENT_REVERSED",
        "Partially allocated payment reversed",
    )
    UNATTRIBUTED_PAYMENT_REVERSED = (
        "UNATTRIBUTED_PAYMENT_REVERSED",
        "Unattributed payment reversed",
    )
    FEE_INCREASED = "FEE_INCREASED", "Agreed fee increased"
    FEE_DECREASED = "FEE_DECREASED", "Agreed fee decreased"
    DIRECT_FEE_CHANGED = "DIRECT_FEE_CHANGED", "Direct authorized fee change"
    PAYMENT_DURING_REVIEW = "PAYMENT_DURING_REVIEW", "Payment collected during review"
    ADDITIONAL_EVENT_DURING_REVIEW = (
        "ADDITIONAL_EVENT_DURING_REVIEW",
        "Additional financial event during review",
    )


class FeeScheduleReviewEventStatus(models.TextChoices):
    """Lifecycle of an individual review-event row (not schedule lifecycle)."""

    OPEN = "OPEN", "Open"
    RESOLVED = "RESOLVED", "Resolved"


class FeeFollowUpStatus(models.TextChoices):
    """Lifecycle for FeeFollowUp tasks (P017-B3.1 / FU). Communication outcomes are separate."""

    OPEN = "OPEN", "Open"
    CLOSED = "CLOSED", "Closed"


class FeeFollowUpPriority(models.TextChoices):
    """Manual follow-up priority (FU04). Not derived from overdue aging."""

    HIGH = "HIGH", "High"
    MEDIUM = "MEDIUM", "Medium"
    LOW = "LOW", "Low"


class FeeFollowUpClosureType(models.TextChoices):
    """How a CLOSED follow-up was closed (metadata only until B3.4 services)."""

    MANUAL_APPROVED = "MANUAL_APPROVED", "Approved manual closure"
    AUTOMATIC_SETTLEMENT = "AUTOMATIC_SETTLEMENT", "Automatic financial settlement"


class FeeFollowUpInteractionOutcome(models.TextChoices):
    """Communication outcomes (FU). CLOSED outcome is history-only via approved closure process."""

    CONTACTED = "CONTACTED", "Contacted"
    NOT_REACHABLE = "NOT_REACHABLE", "Not Reachable"
    PROMISED_TO_PAY = "PROMISED_TO_PAY", "Promised to Pay"
    RESCHEDULED = "RESCHEDULED", "Rescheduled"
    DISPUTED = "DISPUTED", "Disputed"
    CLOSED = "CLOSED", "Closed"


class FeeFollowUpContactMethod(models.TextChoices):
    """Manual contact methods (FU05). No external messaging integration."""

    PHONE = "PHONE", "Phone"
    WHATSAPP = "WHATSAPP", "WhatsApp"
    EMAIL = "EMAIL", "Email"
    IN_PERSON = "IN_PERSON", "In Person"
    OTHER = "OTHER", "Other"


class FeeFollowUpClosureRequestStatus(models.TextChoices):
    """Closure request workflow status (FU08 / CL04–CL05). PENDING does not close the task."""

    PENDING = "PENDING", "Pending"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    WITHDRAWN = "WITHDRAWN", "Withdrawn"
    SUPERSEDED_BY_SETTLEMENT = "SUPERSEDED_BY_SETTLEMENT", "Superseded by settlement"


class FeeFollowUpReopenTriggerType(models.TextChoices):
    """Financial events that reopen outstanding after settlement (FU09)."""

    PAYMENT_REVERSAL = "PAYMENT_REVERSAL", "Payment reversal"
    FEE_INCREASE = "FEE_INCREASE", "Fee increase"


class FeeFollowUpReopenReviewStatus(models.TextChoices):
    """Management review of reopened outstanding after settlement."""

    PENDING = "PENDING", "Pending"
    RESOLVED = "RESOLVED", "Resolved"


class FeeFollowUpReopenResolutionType(models.TextChoices):
    """How a reopened outstanding review was resolved (P017-B3.4 / CL12–CL14)."""

    NEW_FOLLOWUP_CREATED = "NEW_FOLLOWUP_CREATED", "New follow-up created"
    EXISTING_OPEN_FOLLOWUP_ACKNOWLEDGED = (
        "EXISTING_OPEN_FOLLOWUP_ACKNOWLEDGED",
        "Existing open follow-up acknowledged",
    )
    RESOLVED_WITHOUT_FOLLOWUP = "RESOLVED_WITHOUT_FOLLOWUP", "Resolved without follow-up"
    AUTOMATICALLY_SETTLED = "AUTOMATICALLY_SETTLED", "Automatically settled"


class FeeFollowUpChangeEventType(models.TextChoices):
    """Administrative metadata change evidence (P017-B3.2 / FC03). Not assignment history."""

    CREATED_WITH_PAST_DATE = "CREATED_WITH_PAST_DATE", "Created with past next date"
    PRIORITY_CHANGED = "PRIORITY_CHANGED", "Priority changed"
    NEXT_DATE_CHANGED = "NEXT_DATE_CHANGED", "Next follow-up date changed"
    PRIORITY_AND_NEXT_DATE_CHANGED = (
        "PRIORITY_AND_NEXT_DATE_CHANGED",
        "Priority and next follow-up date changed",
    )


class FeeFollowUpPaymentPromiseLifecycle(models.TextChoices):
    """Applicability lifecycle for payment promises (P017-B3.3 / FP01–FP03 / CL07).

    Distinct from dynamic fulfillment classification (Pending / Missed / Fulfilled).
    """

    CURRENT = "CURRENT", "Current"
    REPLACED = "REPLACED", "Replaced"
    CANCELLED = "CANCELLED", "Cancelled"
    ENDED_BY_FOLLOWUP_CLOSURE = (
        "ENDED_BY_FOLLOWUP_CLOSURE",
        "Ended by follow-up closure",
    )


class FeeFollowUpPromiseFulfillmentLabel(models.TextChoices):
    """Closure-time promise fulfillment position labels (P017-B3.4 / TC04)."""

    PENDING = "PENDING", "Pending"
    PARTIAL = "PARTIAL", "Partial"
    FULFILLED = "FULFILLED", "Fulfilled"
    MISSED = "MISSED", "Missed"
    SETTLEMENT_TIMING_UNAVAILABLE = (
        "SETTLEMENT_TIMING_UNAVAILABLE",
        "Settlement timing unavailable",
    )


class FeeFollowUpPromiseFulfillmentBasis(models.TextChoices):
    """Closure-time fulfillment basis codes (P017-B3.4 / TC04)."""

    PAYMENT_THRESHOLD = "PAYMENT_THRESHOLD", "Payment threshold"
    OUTSTANDING_ZERO = "OUTSTANDING_ZERO", "Outstanding zero"
    UNSPECIFIED_FIRST_PAYMENT = "UNSPECIFIED_FIRST_PAYMENT", "Unspecified first payment"
    NONE = "NONE", "None"
