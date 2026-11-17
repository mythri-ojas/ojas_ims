from django.conf import settings
from django.db import models
from django.db.models import Max
from django.utils import timezone

from common.choices import EnquirySource, EnquiryStatus, FollowUpAction
from common.validators import validate_indian_mobile


TERMINAL_ENQUIRY_STATUSES = (
    EnquiryStatus.CONVERTED,
    EnquiryStatus.CLOSED,
    EnquiryStatus.NOT_INTERESTED,
)


class EnquiryQuerySet(models.QuerySet):
    def overdue_follow_ups(self):
        now = timezone.now()
        return (
            self.filter(
                next_follow_up_at__isnull=False,
                next_follow_up_at__lte=now,
            )
            .exclude(status__in=TERMINAL_ENQUIRY_STATUSES)
            .select_related("course", "assigned_to")
            .order_by("next_follow_up_at")
        )


class Enquiry(models.Model):
    enquiry_code = models.CharField(max_length=20, unique=True, editable=False)
    candidate_name = models.CharField(max_length=150)
    mobile = models.CharField(max_length=10, validators=[validate_indian_mobile])
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.PROTECT,
        related_name="enquiries",
    )
    source = models.CharField(
        max_length=20,
        choices=EnquirySource.choices,
        default=EnquirySource.WALK_IN,
    )
    status = models.CharField(
        max_length=20,
        choices=EnquiryStatus.choices,
        default=EnquiryStatus.NEW,
        db_index=True,
    )
    remarks = models.TextField(blank=True)
    next_follow_up_at = models.DateTimeField(null=True, blank=True, db_index=True)
    next_follow_up_action = models.CharField(
        max_length=20,
        choices=FollowUpAction.choices,
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enquiries_created",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enquiries_assigned",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = EnquiryQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Enquiry"
        verbose_name_plural = "Enquiries"
        indexes = [
            models.Index(fields=["status", "next_follow_up_at"]),
            models.Index(fields=["mobile"]),
        ]

    def __str__(self) -> str:
        return f"{self.enquiry_code} — {self.candidate_name}"

    @property
    def is_follow_up_overdue(self) -> bool:
        if not self.next_follow_up_at:
            return False
        if self.status in TERMINAL_ENQUIRY_STATUSES:
            return False
        return self.next_follow_up_at < timezone.now()

    def save(self, *args, **kwargs):
        if not self.enquiry_code:
            self.enquiry_code = self._generate_enquiry_code()
        self.mobile = str(self.mobile).strip()
        super().save(*args, **kwargs)

    @classmethod
    def _generate_enquiry_code(cls) -> str:
        year = timezone.localdate().year
        prefix = f"ENQ-{year}-"
        latest = (
            cls.objects.filter(enquiry_code__startswith=prefix)
            .aggregate(Max("enquiry_code"))
            .get("enquiry_code__max")
        )
        next_number = 1
        if latest:
            try:
                next_number = int(latest.rsplit("-", 1)[-1]) + 1
            except ValueError:
                next_number = cls.objects.filter(
                    enquiry_code__startswith=prefix
                ).count() + 1
        return f"{prefix}{next_number:04d}"


class EnquiryFollowUp(models.Model):
    enquiry = models.ForeignKey(
        Enquiry,
        on_delete=models.CASCADE,
        related_name="follow_ups",
    )
    action = models.CharField(
        max_length=20,
        choices=FollowUpAction.choices,
        default=FollowUpAction.CALLED,
    )
    remarks = models.TextField()
    status_after = models.CharField(
        max_length=20,
        choices=EnquiryStatus.choices,
    )
    next_follow_up_at = models.DateTimeField(null=True, blank=True)
    next_follow_up_action = models.CharField(
        max_length=20,
        choices=FollowUpAction.choices,
        blank=True,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enquiry_follow_ups",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Enquiry Follow-up"
        verbose_name_plural = "Enquiry Follow-ups"

    def __str__(self) -> str:
        return f"{self.enquiry.enquiry_code} follow-up @ {self.created_at:%Y-%m-%d}"
