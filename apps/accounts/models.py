
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        MANAGER = "MANAGER", "Manager"
        FINANCE = "FINANCE", "Finance"
        COUNSELLOR = "COUNSELLOR", "Counsellor"
        COORDINATOR = "COORDINATOR", "Coordinator"
        DIRECTOR = "DIRECTOR", "Director"
        RECEPTIONIST = "RECEPTIONIST", "Receptionist"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.RECEPTIONIST,
    )

    phone_number = models.CharField(
        max_length=15,
        blank=True,
    )

    def __str__(self):
        return self.get_full_name() or self.username


class LoginThrottle(models.Model):
    """Cross-worker login failure / temporary restriction state (P021-B1)."""

    class Scope(models.TextChoices):
        USERNAME = "username", "Username"
        CLIENT = "client", "Client"

    scope = models.CharField(max_length=16, choices=Scope.choices)
    key = models.CharField(max_length=150)
    failed_count = models.PositiveIntegerField(default=0)
    window_started_at = models.DateTimeField(null=True, blank=True)
    restricted_until = models.DateTimeField(null=True, blank=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("scope", "key"),
                name="accounts_loginthrottle_scope_key_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=("scope", "key"), name="accounts_loginthrottle_sk"),
        ]

    def __str__(self) -> str:
        return f"{self.scope}:{self.key}"
