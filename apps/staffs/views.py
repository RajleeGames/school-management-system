# apps/staffs/views.py
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.messages.views import SuccessMessageMixin
from django.db import transaction
from django.forms import widgets
from django.urls import reverse_lazy
from django.views.generic import DetailView, ListView
from django.views.generic.edit import CreateView, UpdateView, DeleteView

from .models import Staff
from .utils import create_or_get_user  # must be the robust helper we discussed

User = get_user_model()


class StaffListView(ListView):
    model = Staff
    template_name = "staffs/staff_list.html"
    context_object_name = "staffs"
    paginate_by = 25


class StaffDetailView(DetailView):
    model = Staff
    template_name = "staffs/staff_detail.html"
    context_object_name = "staff"


class StaffCreateView(SuccessMessageMixin, CreateView):
    model = Staff
    fields = "__all__"
    template_name = "staffs/staff_form.html"
    success_message = "New staff successfully added"
    success_url = reverse_lazy("staff-list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Provide available groups (roles) from admin — use groups already created
        context["roles"] = Group.objects.all().order_by("name")
        return context

    def get_form(self):
        form = super().get_form()
        # Add date pickers and nicer textareas
        if "date_of_birth" in form.fields:
            form.fields["date_of_birth"].widget = widgets.DateInput(attrs={"type": "date"})
        if "date_of_admission" in form.fields:
            form.fields["date_of_admission"].widget = widgets.DateInput(attrs={"type": "date"})
        if "address" in form.fields:
            form.fields["address"].widget = widgets.Textarea(attrs={"rows": 1})
        if "others" in form.fields:
            form.fields["others"].widget = widgets.Textarea(attrs={"rows": 1})
        return form

    def form_valid(self, form):
        """
        After saving the Staff instance, ensure a linked User exists (or is updated)
        and is a member of the selected Group. Uses create_or_get_user helper which
        must ensure the password is usable (hashed) and the Group membership is set.
        """
        response = super().form_valid(form)
        staff = self.object
        request = self.request

        # Read model fields (note: model uses firstname/surname)
        first_name = getattr(staff, "firstname", "") or ""
        last_name = getattr(staff, "surname", "") or ""
        email = getattr(staff, "email", "") or ""
        group = getattr(staff, "group", None)  # Group instance or None

        try:
            with transaction.atomic():
                if group:
                    # create_or_get_user will:
                    # - find existing user by email or username
                    # - create a new user if needed using create_user (hashed password)
                    # - set default password if user has no usable password
                    # - assign the user to the provided group (it may clear other groups)
                    user = create_or_get_user(first_name, last_name, email=email, group_or_name=group)

                    # Link staff to the returned/created user
                    if staff.user != user:
                        staff.user = user
                        staff.save(update_fields=["user"])

                    messages.success(request, f"User created/linked: {user.username} — added to group {group.name}")
                else:
                    messages.info(request, "Staff saved but no group/role selected; no user created.")
        except Exception as ex:
            messages.error(request, f"Staff saved but failed to create/link user: {ex}")

        return response


class StaffUpdateView(SuccessMessageMixin, UpdateView):
    model = Staff
    fields = "__all__"
    template_name = "staffs/staff_form.html"
    success_message = "Staff record successfully updated"
    success_url = reverse_lazy("staff-list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["roles"] = Group.objects.all().order_by("name")
        return context

    def get_form(self):
        form = super().get_form()
        if "date_of_birth" in form.fields:
            form.fields["date_of_birth"].widget = widgets.DateInput(attrs={"type": "date"})
        if "date_of_admission" in form.fields:
            form.fields["date_of_admission"].widget = widgets.DateInput(attrs={"type": "date"})
        if "address" in form.fields:
            form.fields["address"].widget = widgets.Textarea(attrs={"rows": 1})
        if "others" in form.fields:
            form.fields["others"].widget = widgets.Textarea(attrs={"rows": 1})
        return form

    def form_valid(self, form):
        """
        When updating a Staff record, re-run create_or_get_user if a group is selected
        (this will update group membership and set a password if missing). If the group
        is removed, clear the linked user's groups for safety.
        """
        response = super().form_valid(form)
        staff = self.object
        request = self.request

        first_name = getattr(staff, "firstname", "") or ""
        last_name = getattr(staff, "surname", "") or ""
        email = getattr(staff, "email", "") or ""
        group = getattr(staff, "group", None)

        try:
            with transaction.atomic():
                if group:
                    user = create_or_get_user(first_name, last_name, email=email, group_or_name=group)
                    if staff.user != user:
                        staff.user = user
                        staff.save(update_fields=["user"])
                    messages.success(request, f"User created/linked/updated: {user.username} — group: {group.name}")
                else:
                    # Group removed: clear linked user's groups (safe default)
                    if staff.user:
                        staff.user.groups.clear()
                        messages.info(request, "Group removed from staff; user's groups cleared.")
                    messages.info(request, "Staff updated but no group selected; no new user created.")
        except Exception as ex:
            messages.error(request, f"Staff updated but failed to create/link user: {ex}")

        return response


class StaffDeleteView(DeleteView):
    model = Staff
    success_url = reverse_lazy("staff-list")
