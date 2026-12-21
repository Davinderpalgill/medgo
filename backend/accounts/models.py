from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from django.db.models.functions import Lower


class StaffRole(models.Model):
    """Job title of floor staff (Helper, Courier, Wardboy ...). Only an admin defines these."""

    name = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        PLACE_ADMIN = "place_admin", "Place admin"
        MANAGER = "manager", "Manager"
        HELPER = "helper", "Floor staff"

    role = models.CharField(max_length=12, choices=Role.choices, default=Role.HELPER)
    staff_role = models.ForeignKey(
        StaffRole, null=True, blank=True, on_delete=models.PROTECT, related_name="users"
    )
    phone = models.CharField(max_length=30, blank=True)
    # Who they report to: floor staff -> manager -> place admin. Place admins and admins have no parent
    # (a place admin is tied to their place from the Place side, see tasks.Location.admin).
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="team"
    )
    is_available = models.BooleanField(default=True)

    class Meta(AbstractUser.Meta):
        constraints = [
            # one account per email address, whatever the capitalisation (blank = legacy rows)
            models.UniqueConstraint(Lower("email"), condition=~models.Q(email=""), name="unique_email_ci"),
        ]

    @property
    def place(self):
        """The place this person belongs to: their own (place admin), or their boss's, or their boss's boss's."""
        node = self
        for _ in range(3):
            if node is None:
                return None
            if node.role == User.Role.PLACE_ADMIN:
                try:
                    return node.place_administered
                except ObjectDoesNotExist:
                    return None
            node = node.parent
        return None

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    def __str__(self):
        return f"{self.display_name} ({self.role})"
