# apps/finance/templatetags/finance_tags.py
from django import template
from apps.finance.models import Invoice
from apps.students.models import Student

register = template.Library()

PAYMENT_ROLE_NAMES = ["Head", "Cashier", "Secretary", "Admin"]


def _user_in_groups(user, group_names):
    return user.groups.filter(name__in=group_names).exists()


def _is_payment_user(user):
    return user.is_superuser or _user_in_groups(user, PAYMENT_ROLE_NAMES)


def _is_parent_user(user):
    try:
        return hasattr(user, "parent_profile") and user.parent_profile is not None
    except Exception:
        return False


@register.inclusion_tag("finance/_invoices_partial.html", takes_context=True)
def show_user_invoices(context, limit=5):
    """
    Render a small invoices list appropriate for the logged-in user.
    - payment users: latest invoices (limit)
    - parent: latest invoices for their children
    - others: empty list
    """
    request = context.get("request")
    user = getattr(request, "user", None)
    qs = Invoice.objects.select_related("student", "session", "term", "class_for").order_by("-id")

    if user is None or not user.is_authenticated:
        invoices = Invoice.objects.none()
    elif _is_payment_user(user):
        invoices = qs[:limit]
    elif _is_parent_user(user):
        try:
            students = user.parent_profile.students.all()
            invoices = qs.filter(student__in=students)[:limit]
        except Exception:
            invoices = Invoice.objects.none()
    else:
        invoices = Invoice.objects.none()

    return {"invoices": invoices, "request": request}
