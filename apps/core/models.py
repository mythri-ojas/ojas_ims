"""Core domain models (Centre Foundation — P018-CF)."""

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class Centre(models.Model):
    """Organization centre / location master (P018-CF-B1 / EX18 prerequisite)."""

    code = models.CharField(max_length=16)
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=80, blank=True, default="")
    state = models.CharField(max_length=80, blank=True, default="")
    postal_code = models.CharField(max_length=16, blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="centres_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="centres_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        verbose_name = "Centre"
        verbose_name_plural = "Centres"
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="core_centre_name_ci_uniq",
            ),
            models.UniqueConstraint(
                fields=["code"],
                name="core_centre_code_uniq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["is_active", "name"],
                name="core_centre_active_name_idx",
            ),
            models.Index(
                fields=["is_active", "code"],
                name="core_centre_active_code_idx",
            ),
        ]

    def __str__(self):
        return f"{self.code} — {self.name}"


class UserCentreMembership(models.Model):
    """Active/inactive assignment of a user to a centre (P018-CF-B2)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="centre_memberships",
    )
    centre = models.ForeignKey(
        Centre,
        on_delete=models.PROTECT,
        related_name="memberships",
    )
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="centre_memberships_assigned",
    )
    assigned_at = models.DateTimeField(auto_now_add=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="centre_memberships_updated",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["user_id", "centre_id"]
        verbose_name = "User centre membership"
        verbose_name_plural = "User centre memberships"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "centre"],
                name="core_ucm_user_centre_uniq",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_active"],
                name="core_ucm_user_active_idx",
            ),
            models.Index(
                fields=["centre", "is_active"],
                name="core_ucm_centre_active_idx",
            ),
        ]

    def __str__(self):
        status = "active" if self.is_active else "inactive"
        return f"{self.user_id}@{self.centre_id} ({status})"
