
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
