from django.contrib.auth.mixins import AccessMixin
from django.contrib.auth.models import Group
from django.shortcuts import redirect


class GroupRequiredMixin(AccessMixin):
    """
    CBV mixin to restrict access based on group name(s).
    Example:
        class SomeView(LoginRequiredMixin, GroupRequiredMixin, View):
            group_required = ['Head', 'Teacher']
    """
    group_required = []

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        if not bool(request.user.groups.filter(name__in=self.group_required)):
            return redirect("home")  # Redirect if user not in allowed groups

        return super().dispatch(request, *args, **kwargs)


class HeadRequiredMixin(GroupRequiredMixin):
    group_required = ["Head"]


class TeacherRequiredMixin(GroupRequiredMixin):
    group_required = ["Teacher"]


class StaffRequiredMixin(GroupRequiredMixin):
    group_required = ["Staff"]


class ParentRequiredMixin(GroupRequiredMixin):
    group_required = ["Parent"]
