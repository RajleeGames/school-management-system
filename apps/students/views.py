# apps/students/views.py

import csv
import io
import re
from typing import Optional

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.forms import widgets
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import reverse_lazy
from django.views.generic import DetailView, ListView, View
from django.views.generic.edit import CreateView, DeleteView, UpdateView

# optional imports (wrap StudentClass import so missing model won't crash import)
from apps.finance.models import Invoice  # optional: if invoices exist

try:
    from apps.corecode.models import StudentClass  # used for CSV lookups and primary class list
except Exception:
    StudentClass = None

from .models import Student, StudentBulkUpload, Parent

User = get_user_model()


# -----------------------
# Helper functions for Parent user creation
# -----------------------
def _make_parent_username(first_name: str, last_name: str) -> str:
    """
    Generate a reasonably unique username like 'firstname.lastname' (max 28 chars).
    If it exists, append a number.
    """
    first = re.sub(r"\W+", "", (first_name or "parent").strip().lower())
    last = re.sub(r"\W+", "", (last_name or "guardian").strip().lower())
    base = f"{first}.{last}"[:28]
    username = base
    counter = 1
    while User.objects.filter(username=username).exists():
        counter += 1
        username = f"{base[:24]}{counter}"
    return username


def _get_default_parent_password() -> str:
    """
    default parent password configurable via settings.DEFAULT_PARENT_PASSWORD
    """
    return getattr(settings, "DEFAULT_PARENT_PASSWORD", "Parent@1234")


def _create_or_get_parent_user_by_email_or_phone(email, phone, first_name, last_name) -> User:
    """
    Create or reuse a Parent user.
    Reuse only when an existing user with the same email is in Parent group.
    Otherwise create a new user and add to Parent group.
    """
    parent_group, _ = Group.objects.get_or_create(name="Parent")
    user = None

    if email:
        # Only reuse a user if they are in Parent group (avoid linking arbitrary staff)
        user = User.objects.filter(email__iexact=email, groups=parent_group).first()

    if user:
        return user

    username = _make_parent_username(first_name, last_name)
    password = _get_default_parent_password()

    user = User.objects.create_user(
        username=username,
        first_name=first_name or "Parent",
        last_name=last_name or "Guardian",
        email=email or "",
        password=password,
    )
    user.groups.add(parent_group)
    user.is_active = True
    user.save()
    return user


# -----------------------
# Student CRUD & related views
# -----------------------
class StudentListView(LoginRequiredMixin, ListView):
    """
    Student list with minimal filtering: search (q) and class (class).
    Keeps pagination for non-JS users.
    Ensures ctx['classes'] is always a list of dicts: {'id': id, 'name': name}
    """
    model = Student
    template_name = "students/student_list.html"
    paginate_by = 25
    context_object_name = "students"

    def get_queryset(self):
        qs = Student.objects.select_related("current_class").all().order_by("surname", "firstname")
        q = self.request.GET.get("q", "").strip()
        class_id = self.request.GET.get("class", "").strip()
        if q:
            qs = qs.filter(
                Q(surname__icontains=q)
                | Q(firstname__icontains=q)
                | Q(other_name__icontains=q)
                | Q(registration_number__icontains=q)
            )
        if class_id:
            qs = qs.filter(current_class_id=class_id)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # students count after filters (useful for display)
        ctx["students_count"] = self.get_queryset().count()

        # Provide classes for dropdown as list of dicts {'id': ..., 'name': ...}
        classes_list = []

        # Prefer StudentClass model if available
        if StudentClass is not None:
            try:
                qs = StudentClass.objects.all().order_by("name")
                classes_list = [{"id": getattr(c, "id"), "name": getattr(c, "name", str(c))} for c in qs]
            except Exception:
                classes_list = []

        # Fallback: derive classes from Student.current_class relations
        if not classes_list:
            derived = (
                Student.objects.select_related("current_class")
                .filter(current_class__isnull=False)
                .order_by("current_class__name")
                .values_list("current_class__id", "current_class__name")
                .distinct()
            )
            # derived is list of tuples (id, name)
            classes_list = [{"id": cid, "name": cname} for cid, cname in derived]

        ctx["classes"] = classes_list
        ctx["filter_q"] = self.request.GET.get("q", "")
        ctx["filter_class"] = self.request.GET.get("class", "")
        return ctx


class StudentDetailView(LoginRequiredMixin, DetailView):
    model = Student
    template_name = "students/student_detail.html"
    context_object_name = "student"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # include invoices/payments if Invoice model exists
        try:
            context["payments"] = Invoice.objects.filter(student=self.object)
        except Exception:
            context["payments"] = []
        return context


class StudentCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Student
    fields = "__all__"
    success_message = "New student successfully added."
    success_url = reverse_lazy("student-list")

    def get_form(self):
        form = super(StudentCreateView, self).get_form()
        if "date_of_birth" in form.fields:
            form.fields["date_of_birth"].widget = widgets.DateInput(attrs={"type": "date"})
        if "date_of_admission" in form.fields:
            form.fields["date_of_admission"].widget = widgets.DateInput(attrs={"type": "date"})
        if "address" in form.fields:
            form.fields["address"].widget = widgets.Textarea(attrs={"rows": 2})
        if "others" in form.fields:
            form.fields["others"].widget = widgets.Textarea(attrs={"rows": 2})
        return form

    def form_valid(self, form):
        response = super(StudentCreateView, self).form_valid(form)
        student = self.object
        request = self.request

        # guardian fields (optional)
        g_first = request.POST.get("guardian_first_name", "").strip()
        g_last = request.POST.get("guardian_last_name", "").strip()
        g_email = request.POST.get("guardian_email", "").strip()
        g_phone = request.POST.get("guardian_phone", "").strip()
        g_address = request.POST.get("guardian_address", "").strip()

        if g_first or g_last or g_email or g_phone:
            try:
                parent_user = _create_or_get_parent_user_by_email_or_phone(g_email, g_phone, g_first, g_last)
                parent_profile, _ = Parent.objects.get_or_create(user=parent_user)
                if g_phone:
                    parent_profile.phone = g_phone
                if g_address:
                    parent_profile.address = g_address
                parent_profile.save()
                parent_profile.students.add(student)
                messages.success(request, f"Parent account created/linked: {parent_user.username}")
            except Exception as ex:
                messages.error(request, f"Student saved but failed to create/link parent: {ex}")
        else:
            messages.info(request, "Student saved (no guardian details provided).")

        return response


class StudentUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Student
    fields = "__all__"
    success_message = "Record successfully updated."
    success_url = reverse_lazy("student-list")

    def get_form(self):
        form = super(StudentUpdateView, self).get_form()
        if "date_of_birth" in form.fields:
            form.fields["date_of_birth"].widget = widgets.DateInput(attrs={"type": "date"})
        if "date_of_admission" in form.fields:
            form.fields["date_of_admission"].widget = widgets.DateInput(attrs={"type": "date"})
        if "address" in form.fields:
            form.fields["address"].widget = widgets.Textarea(attrs={"rows": 2})
        if "others" in form.fields:
            form.fields["others"].widget = widgets.Textarea(attrs={"rows": 2})
        return form


class StudentDeleteView(LoginRequiredMixin, DeleteView):
    model = Student
    success_url = reverse_lazy("student-list")


# -----------------------
# AJAX simple filter endpoint (returns <tbody> fragment and count)
# -----------------------
def student_filter_ajax(request):
    """
    GET endpoint used by the simple auto-search / filter.
    Returns JSON: { html: '<tr>..</tr>', count: N }
    """
    q = request.GET.get("q", "").strip()
    class_id = request.GET.get("class", "").strip()

    qs = Student.objects.select_related("current_class").all().order_by("surname", "firstname")
    if q:
        qs = qs.filter(
            Q(surname__icontains=q)
            | Q(firstname__icontains=q)
            | Q(other_name__icontains=q)
            | Q(registration_number__icontains=q)
        )
    if class_id:
        qs = qs.filter(current_class_id=class_id)

    # safety cap for AJAX responses (optional). Remove slice to return all matched rows.
    students = qs[:500]

    html = render_to_string("students/_students_rows.html", {"students": students, "is_paginated": False}, request=request)
    return JsonResponse({"html": html, "count": qs.count()})


# -----------------------
# CSV bulk upload view
# -----------------------
class StudentBulkUploadView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = StudentBulkUpload
    template_name = "students/students_upload.html"
    fields = ["csv_file"]
    success_url = reverse_lazy("student-list")
    success_message = "Successfully uploaded students."

    def form_valid(self, form):
        upload_obj = form.save(commit=False)
        csv_file = form.cleaned_data.get("csv_file")
        if not csv_file:
            messages.error(self.request, "No file uploaded.")
            return redirect(self.success_url)

        try:
            decoded = csv_file.read().decode("utf-8-sig")
            sio = io.StringIO(decoded)
            reader = csv.DictReader(sio)
        except Exception as e:
            messages.error(self.request, f"Failed to read CSV file: {e}")
            return redirect(self.success_url)

        created_students = 0
        created_parents = 0
        errors = []

        for row_no, row in enumerate(reader, start=2):
            row = {k.strip(): (v or "").strip() for k, v in row.items()}

            reg_no = row.get("registration_number") or row.get("reg_no") or ""
            surname = row.get("surname") or ""
            firstname = row.get("firstname") or ""
            other_names = row.get("other_names") or row.get("other_name") or ""
            gender = row.get("gender") or "male"
            parent_number = row.get("parent_number") or row.get("parent_phone") or ""
            parent_email = row.get("parent_email") or ""
            address = row.get("address") or ""
            current_class_name = row.get("current_class") or row.get("class") or ""

            if not reg_no or not surname or not firstname:
                errors.append(f"Row {row_no}: missing reg_no/surname/firstname - skipped")
                continue

            student_class = None
            if current_class_name and StudentClass is not None:
                try:
                    student_class = StudentClass.objects.filter(name__iexact=current_class_name).first()
                except Exception:
                    student_class = None

            if Student.objects.filter(registration_number=reg_no).exists():
                errors.append(f"Row {row_no}: registration_number {reg_no} exists - skipped")
                continue

            student = Student.objects.create(
                registration_number=reg_no,
                surname=surname,
                firstname=firstname,
                other_name=other_names,
                gender=gender.lower() if gender else "male",
                current_class=student_class,
                address=address,
            )
            created_students += 1

            if parent_email or parent_number:
                try:
                    parent_user = _create_or_get_parent_user_by_email_or_phone(parent_email, parent_number, firstname, surname)
                    parent_profile, _ = Parent.objects.get_or_create(user=parent_user)
                    if parent_number:
                        parent_profile.phone = parent_number
                    if address:
                        parent_profile.address = address
                    parent_profile.save()
                    parent_profile.students.add(student)
                    created_parents += 1
                except Exception as ex:
                    errors.append(f"Row {row_no}: created student but failed to create parent: {ex}")

        upload_obj.save()

        if created_students:
            messages.success(self.request, f"Created {created_students} students.")
        if created_parents:
            messages.success(self.request, f"Created/linked {created_parents} parents.")
        if errors:
            if len(errors) > 6:
                messages.warning(self.request, f"Upload completed with {len(errors)} warnings (view server logs).")
                messages.info(self.request, "First 5 warnings: " + "; ".join(errors[:5]))
            else:
                for e in errors:
                    messages.warning(self.request, e)

        return redirect(self.success_url)


# -----------------------
# CSV Template download
# -----------------------
class DownloadCSVView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="student_template.csv"'
        writer = csv.writer(response)
        writer.writerow(
            [
                "registration_number",
                "surname",
                "firstname",
                "other_names",
                "gender",
                "parent_number",
                "parent_email",
                "address",
                "current_class",
            ]
        )
        return response


# -----------------------
# Parent listing
# -----------------------
class ParentListView(LoginRequiredMixin, ListView):
    model = Parent
    template_name = "students/parent_list.html"
    context_object_name = "parents"
    paginate_by = 50


# apps/students/views.py (add this near the other views)

from django.shortcuts import get_object_or_404

class ParentDetailView(LoginRequiredMixin, DetailView):
    """
    Simple detail page for a Parent profile.
    Shows parent contact and their children.
    """
    model = Parent
    template_name = "students/parent_detail.html"
    context_object_name = "parent"

    def get_queryset(self):
        # reduce queries: select related user and prefetch students and their classes
        return Parent.objects.select_related("user").prefetch_related(
            "students__current_class"
        ).all()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # children already prefetched via queryset; include ordered list
        children = list(self.object.students.select_related("current_class").order_by("surname", "firstname"))
        ctx["children"] = children
        return ctx
