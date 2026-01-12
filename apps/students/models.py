from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.corecode.models import StudentClass

# Use settings.AUTH_USER_MODEL for compatibility
USER_MODEL = settings.AUTH_USER_MODEL


class Student(models.Model):
    """
    Student model.
    Stores guardian info.
    Optionally linked to a Django User for student login.
    """

    # Optional student login account
    user = models.OneToOneField(
        USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="student_profile",
    )

    STATUS_CHOICES = (
        ("active", "Active"),
        ("inactive", "Inactive"),
    )

    GENDER_CHOICES = (
        ("male", "Male"),
        ("female", "Female"),
    )

    # -----------------------
    # Student basic info
    # -----------------------
    current_status = models.CharField(
        max_length=10, choices=STATUS_CHOICES, default="active"
    )

    registration_number = models.CharField(max_length=200, unique=True)
    surname = models.CharField(max_length=200)
    firstname = models.CharField(max_length=200)
    other_name = models.CharField(max_length=200, blank=True)

    gender = models.CharField(
        max_length=10, choices=GENDER_CHOICES, default="male"
    )

    date_of_birth = models.DateField(default=timezone.now)

    current_class = models.ForeignKey(
        StudentClass,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )

    date_of_admission = models.DateField(default=timezone.now)

    address = models.TextField(blank=True)
    others = models.TextField(blank=True)

    passport = models.ImageField(
        upload_to="students/passports/",
        blank=True,
        null=True,
    )

    # -----------------------
    # Guardian information
    # (SOURCE OF TRUTH)
    # -----------------------
    guardian_first_name = models.CharField(max_length=100, default ="unknown")
    guardian_last_name = models.CharField(max_length=100, default = "unknown")

    mobile_num_regex = RegexValidator(
        regex=r"^[0-9]{10,15}$",
        message="Entered mobile number isn't in the correct format!",
    )

    guardian_phone = models.CharField(
    validators=[mobile_num_regex],
    max_length=15,
    blank=True,
    null=True,
    help_text="Parent / Guardian phone number",
)

    guardian_email = models.EmailField(blank=True, null=True)

    class Meta:
        ordering = ["surname", "firstname", "other_name"]
        verbose_name = "Student"
        verbose_name_plural = "Students"

    def __str__(self):
        return f"{self.surname} {self.firstname} {self.other_name} ({self.registration_number})"

    def get_absolute_url(self):
        return reverse("student-detail", kwargs={"pk": self.pk})


class StudentBulkUpload(models.Model):
    """
    Stores CSV uploads for bulk student creation.
    """
    csv_file = models.FileField(upload_to="students/bulkupload/")
    date_uploaded = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Student Bulk Upload"
        verbose_name_plural = "Student Bulk Uploads"

    def __str__(self):
        return f"Upload on {self.date_uploaded.strftime('%Y-%m-%d %H:%M')}"


class Parent(models.Model):
    """
    Parent login account (Django User).
    Created automatically from guardian info.
    A parent can be linked to multiple students.
    """

    user = models.OneToOneField(
        USER_MODEL,
        on_delete=models.CASCADE,
        related_name="parent_profile",
    )

    students = models.ManyToManyField(
        Student,
        related_name="parents",
        blank=True,
    )

    phone = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    others = models.TextField(blank=True)

    class Meta:
        verbose_name = "Parent"
        verbose_name_plural = "Parents"
        ordering = ["user__username"]

    def __str__(self):
        return self.user.get_full_name() or self.user.username
