# apps/staffs/models.py
from django.conf import settings
from django.contrib.auth.models import Group
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.corecode.models import StudentClass, Subject  # ensure these exist


STATUS = [("active", "Active"), ("inactive", "Inactive")]
GENDER = [("male", "Male"), ("female", "Female")]


class Staff(models.Model):
    """
    Staff model.

    - 'group' is a ForeignKey to django.contrib.auth.models.Group and acts as the role selector.
      The admin should only select groups that already exist (e.g. Head, Teacher, Parent, Admin).
    - 'user' is an optional OneToOne link to the auth user created/linked for the staff.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="staff_profile",
    )

    # Use Group as the source-of-truth for roles (Head, Teacher, Admin, etc)
    group = models.ForeignKey(
        Group,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        help_text="Select the role/Group for this staff (e.g. Head, Teacher, Admin).",
    )

    current_status = models.CharField(max_length=10, choices=STATUS, default="active")

    surname = models.CharField(max_length=200)
    firstname = models.CharField(max_length=200)
    other_name = models.CharField(max_length=200, blank=True)

    gender = models.CharField(max_length=10, choices=GENDER, default="male")
    date_of_birth = models.DateField(default=timezone.now)
    date_of_admission = models.DateField(default=timezone.now)

    mobile_num_regex = RegexValidator(
        regex=r"^[0-9]{10,15}$",
        message="Entered mobile number isn't in a right format!",
    )
    mobile_number = models.CharField(validators=[mobile_num_regex], max_length=15, blank=True)

    # Optional email used to match/create the User account
    email = models.EmailField(blank=True, help_text="Optional staff email used to create/login the user account")

    address = models.TextField(blank=True)
    others = models.TextField(blank=True)

    # Which subjects this staff teaches (optional)
    subjects = models.ManyToManyField(Subject, blank=True, related_name="teachers")

    # Which classes this teacher is responsible for (optional)
    classes = models.ManyToManyField(StudentClass, blank=True, related_name="teachers")

    class Meta:
        ordering = ["surname", "firstname"]
        verbose_name = "Staff"
        verbose_name_plural = "Staff"

    def __str__(self):
        parts = [self.surname, self.firstname]
        if self.other_name:
            parts.append(self.other_name)
        return " ".join(p for p in parts if p)

    def get_full_name(self):
        """Return 'Firstname Surname' for username generation, display etc."""
        return f"{self.firstname} {self.surname}".strip()

    def get_absolute_url(self):
        return reverse("staff-detail", kwargs={"pk": self.pk})
