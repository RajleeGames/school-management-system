from functools import wraps
from django.shortcuts import redirect

def group_required(group_names):
    """
    FBV decorator to restrict access based on group names.
    Usage:
        @group_required(['Head', 'Teacher'])
        def my_view(request):
            ...
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("login")
            if not request.user.groups.filter(name__in=group_names).exists():
                return redirect("home")
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator
