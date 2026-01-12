from django import template

register = template.Library()

@register.filter
def has_group(user, group_name):
    """Return True if the user is in the given group name."""
    if not user or not user.is_authenticated:
        return False
    return user.groups.filter(name=group_name).exists()

@register.filter
def has_any_group(user, group_names):
    """
    Usage: {% if user|has_any_group:"Head,Teacher" %}
    Pass comma-separated group names.
    """
    if not user or not user.is_authenticated:
        return False
    names = [n.strip() for n in group_names.split(",")]
    return user.groups.filter(name__in=names).exists()
