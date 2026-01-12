# apps/students/utils.py
import re
from django.conf import settings
from django.contrib.auth import get_user_model

User = get_user_model()

def make_parent_username(first_name: str, last_name: str) -> str:
    """
    Create username like 'ally.miraji'. Ensure uniqueness by appending a number on collision.
    """
    left = (first_name or "").strip().lower()
    right = (last_name or "").strip().lower() or "parent"
    left = re.sub(r"\W+", "", left) or "parent"
    right = re.sub(r"\W+", "", right)
    base = f"{left}.{right}"[:28]  # keep space for numeric suffix
    username = base
    counter = 1
    while User.objects.filter(username=username).exists():
        counter += 1
        username = f"{base[:24]}{counter}"
    return username

def get_default_parent_password():
    """
    Fetch default password. By default it returns settings.DEFAULT_PARENT_PASSWORD
    or falls back to a secure-ish default. Change DEFAULT_PARENT_PASSWORD in settings.py.
    """
    return getattr(settings, "DEFAULT_PARENT_PASSWORD", "ChangeMe123!")
