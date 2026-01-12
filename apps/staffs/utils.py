# apps/staffs/utils.py
import re
from typing import Optional, Union

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

User = get_user_model()


def make_username(first_name: str, last_name: str) -> str:
    """
    Generate a username of the form 'firstname.lastname'.
    If it already exists, append a small integer suffix.
    """
    left = (first_name or "").strip().lower()
    right = (last_name or "").strip().lower() or "staff"
    left = re.sub(r"\W+", "", left) or "staff"
    right = re.sub(r"\W+", "", right) or "staff"

    base = f"{left}.{right}"[:24]  # leave room for numeric suffix
    username = base
    counter = 1
    while User.objects.filter(username=username).exists():
        counter += 1
        username = f"{base}{counter}"
        if len(username) > 30:
            username = username[:30]
    return username


def _resolve_group(group_or_name: Optional[Union[Group, str]]):
    """Return a Group instance or None from either Group or name."""
    if not group_or_name:
        return None
    if isinstance(group_or_name, Group):
        return group_or_name
    try:
        return Group.objects.get(name=str(group_or_name))
    except Group.DoesNotExist:
        return None


def get_password_for_group(group: Optional[Group]) -> str:
    """
    Return the default password for the given group.
    Looks up settings.DEFAULT_PASSWORDS (dict) with keys = Group.name.
    Falls back to settings.DEFAULT_PARENT_PASSWORD, then a hardcoded default.
    """
    # Primary source: DEFAULT_PASSWORDS dict in settings.py
    defaults = getattr(settings, "DEFAULT_PASSWORDS", None)
    if defaults and group and isinstance(group, Group):
        pw = defaults.get(group.name)
        if pw:
            return pw

    # Secondary fallback: DEFAULT_PARENT_PASSWORD (keeps parity with parent flow)
    if hasattr(settings, "DEFAULT_PARENT_PASSWORD"):
        return settings.DEFAULT_PARENT_PASSWORD

    # Final fallback (shouldn't normally be used; change in production)
    return "ChangeMe123!"


def create_or_get_user(first_name: str, last_name: str, email: str = "", group_or_name: Optional[Union[Group, str]] = None) -> User:
    """
    Create or return an existing user. Ensure the user is a member of the provided Group.
    - Prefer matching by email (case-insensitive) if provided.
    - Otherwise try to find by username (firstname.surname).
    - If existing user has no usable password, set the group's default password.
    - Replace group membership with only the provided group (clear previous groups).
    """
    group = _resolve_group(group_or_name)
    user = None

    # 1) Try match by email if provided
    if email:
        user = User.objects.filter(email__iexact=email).first()

    # 2) If not found by email, try by username base
    if not user:
        base_username = make_username(first_name, last_name)
        user = User.objects.filter(username=base_username).first()

    # 3) If still not found, create
    if not user:
        username = make_username(first_name, last_name)
        # decide password from group (or fallback)
        password = get_password_for_group(group)
        user = User.objects.create_user(
            username=username,
            first_name=first_name or "",
            last_name=last_name or "",
            email=email or "",
            password=password,
            is_active=True,
        )

    # Ensure a usable password exists (set default only if missing)
    if not user.has_usable_password():
        pw = get_password_for_group(group)
        user.set_password(pw)
        user.save()

    # Ensure group membership — replace membership so the user's role matches staff.group
    if group:
        user.groups.clear()           # remove previous role groups (if you want multiple, remove this)
        user.groups.add(group)
        user.save()

    return user
