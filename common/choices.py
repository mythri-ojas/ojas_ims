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
