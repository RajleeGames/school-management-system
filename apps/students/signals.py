# apps/students/signals.py
import re
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from .models import Student, Parent

User = get_user_model()
DEFAULT_PARENT_PASSWORD = getattr(settings, "DEFAULT_PARENT_PASSWORD", "Parent@1234")


# -----------------------
# Helper functions
# -----------------------
def _make_parent_username(first_name: str, last_name: str) -> str:
    """Generate a unique username like 'firstname.lastname'."""
    first_name = re.sub(r"\W+", "", (first_name or "parent").strip().lower())
    last_name = re.sub(r"\W+", "", (last_name or "guardian").strip().lower())
    base = f"{first_name}.{last_name}"[:28]  # keep space for counter
    username = base
    counter = 1
    while User.objects.filter(username=username).exists():
        counter += 1
        username = f"{base[:24]}{counter}"
    return username


def _get_default_parent_password() -> str:
    return DEFAULT_PARENT_PASSWORD


def _create_parent_user(first_name, last_name, email=None, phone=None) -> User:
    """
    Create a new Parent user with default password and Parent group.
    """
    parent_group, _ = Group.objects.get_or_create(name="Parent")
    username = _make_parent_username(first_name, last_name)
    user = User.objects.create_user(
        username=username,
        first_name=first_name or "Parent",
        last_name=last_name or "Guardian",
        email=email or "",
        password=_get_default_parent_password(),
    )
    user.groups.add(parent_group)
    user.is_active = True
    user.save()
    return user


# -----------------------
# Update parent when student changes
# -----------------------
@receiver(post_save, sender=Student)
def update_parent_on_student_change(sender, instance: Student, created, **kwargs):
    """
    When a Student is created or updated, sync guardian info:
      - Unlink old parent if info changed
      - Delete old parent if no other children
      - Create new parent for new info
    """
    # Only run if not a new student (new student handled separately)
    if created:
        return

    # Get new guardian info from student
    new_first = instance.guardian_first_name.strip() if getattr(instance, "guardian_first_name", None) else ""
    new_last = instance.guardian_last_name.strip() if getattr(instance, "guardian_last_name", None) else ""
    new_email = instance.guardian_email.strip() if getattr(instance, "guardian_email", None) else ""
    new_phone = instance.guardian_phone.strip() if getattr(instance, "guardian_phone", None) else ""

    # Nothing to do if all empty
    if not (new_first or new_last or new_email or new_phone):
        return

    # Check if student has any parents currently linked
    current_parents = instance.parent_set.all() if hasattr(instance, "parent_set") else instance.parents.all()
    for old_parent in current_parents:
        # Compare old parent info
        email_differs = old_parent.user.email.lower() != (new_email.lower() if new_email else "")
        phone_differs = old_parent.phone != (new_phone if new_phone else "")
        name_differs = (
            old_parent.user.first_name != new_first or old_parent.user.last_name != new_last
        )

        # If any info differs, unlink this student from old parent
        if email_differs or phone_differs or name_differs:
            old_parent.students.remove(instance)
            # Delete old parent if no other students
            if old_parent.students.count() == 0:
                old_parent.user.delete()
                old_parent.delete()

    # Now, create new parent and link student
    parent_user = _create_parent_user(new_first, new_last, new_email, new_phone)
    parent_profile, _ = Parent.objects.get_or_create(user=parent_user)
    if new_phone:
        parent_profile.phone = new_phone
    parent_profile.save()
    parent_profile.students.add(instance)
