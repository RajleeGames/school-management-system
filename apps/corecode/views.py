# apps/corecode/views.py
from collections import defaultdict

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render, get_object_or_404
from django.urls import reverse_lazy
from django.views.generic import ListView, TemplateView, View
from django.views.generic.edit import CreateView, DeleteView, UpdateView
from django.views import View as GenericView
from apps.staffs.models import Staff
from django.contrib.auth.models import Group

from apps.students.models import Student
from apps.corecode.models import (
    AcademicSession,
    AcademicTerm,
    SiteConfig,
    StudentClass,
    Subject,
)
from .forms import (
    AcademicSessionForm,
    AcademicTermForm,
    CurrentSessionForm,
    SiteConfigForm,
    StudentClassForm,
    SubjectForm,
)

# Import result models/forms (these should exist in apps.result)
from apps.result.models import Result
# corrected form names to match forms.py in apps.result
from apps.result.forms import CreateResults, EditResults


# -----------------------
# Core CRUD views (sessions, terms, classes, subjects)
# -----------------------
class IndexView(LoginRequiredMixin, TemplateView):
    template_name = "index.html"


class SiteConfigView(LoginRequiredMixin, View):
    """Site Config View"""

    form_class = SiteConfigForm
    template_name = "corecode/siteconfig.html"

    def get(self, request, *args, **kwargs):
        formset = self.form_class(queryset=SiteConfig.objects.all())
        context = {"formset": formset}
        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        formset = self.form_class(request.POST)
        if formset.is_valid():
            formset.save()
            messages.success(request, "Configurations successfully updated")
        context = {"formset": formset, "title": "Configuration"}
        return render(request, self.template_name, context)


class SessionListView(LoginRequiredMixin, SuccessMessageMixin, ListView):
    model = AcademicSession
    template_name = "corecode/session_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = AcademicSessionForm()
        return context


class SessionCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = AcademicSession
    form_class = AcademicSessionForm
    template_name = "corecode/mgt_form.html"
    success_url = reverse_lazy("sessions")
    success_message = "New session successfully added"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "Add new session"
        return context


class SessionUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = AcademicSession
    form_class = AcademicSessionForm
    success_url = reverse_lazy("sessions")
    success_message = "Session successfully updated."
    template_name = "corecode/mgt_form.html"

    def form_valid(self, form):
        obj = self.object
        if obj.current is False:
            exists_other = AcademicSession.objects.filter(current=True).exclude(
                name=obj.name
            ).exists()
            if not exists_other:
                messages.warning(
                    self.request,
                    "You must set a session to current before unsetting this one.",
                )
                return redirect("sessions")
        return super().form_valid(form)


class SessionDeleteView(LoginRequiredMixin, DeleteView):
    model = AcademicSession
    success_url = reverse_lazy("sessions")
    template_name = "corecode/core_confirm_delete.html"
    success_message = "The session {} has been deleted with all its attached content"

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.current is True:
            messages.warning(request, "Cannot delete session as it is set to current")
            return redirect("sessions")
        messages.success(self.request, self.success_message.format(obj.name))
        return super(SessionDeleteView, self).delete(request, *args, **kwargs)


class TermListView(LoginRequiredMixin, SuccessMessageMixin, ListView):
    model = AcademicTerm
    template_name = "corecode/term_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = AcademicTermForm()
        return context


class TermCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = AcademicTerm
    form_class = AcademicTermForm
    template_name = "corecode/mgt_form.html"
    success_url = reverse_lazy("terms")
    success_message = "New term successfully added"


class TermUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = AcademicTerm
    form_class = AcademicTermForm
    success_url = reverse_lazy("terms")
    success_message = "Term successfully updated."
    template_name = "corecode/mgt_form.html"

    def form_valid(self, form):
        obj = self.object
        if obj.current is False:
            exists_other = AcademicTerm.objects.filter(current=True).exclude(
                name=obj.name
            ).exists()
            if not exists_other:
                messages.warning(self.request, "You must set a term to current.")
                return redirect("terms")
        return super().form_valid(form)


class TermDeleteView(LoginRequiredMixin, DeleteView):
    model = AcademicTerm
    success_url = reverse_lazy("terms")
    template_name = "corecode/core_confirm_delete.html"
    success_message = "The term {} has been deleted with all its attached content"

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.current is True:
            messages.warning(request, "Cannot delete term as it is set to current")
            return redirect("terms")
        messages.success(self.request, self.success_message.format(obj.name))
        return super(TermDeleteView, self).delete(request, *args, **kwargs)


class ClassListView(LoginRequiredMixin, SuccessMessageMixin, ListView):
    model = StudentClass
    template_name = "corecode/class_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = StudentClassForm()
        return context


class ClassCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = StudentClass
    form_class = StudentClassForm
    template_name = "corecode/mgt_form.html"
    success_url = reverse_lazy("classes")
    success_message = "New class successfully added"


class ClassUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = StudentClass
    fields = ["name"]
    success_url = reverse_lazy("classes")
    success_message = "class successfully updated."
    template_name = "corecode/mgt_form.html"


class ClassDeleteView(LoginRequiredMixin, DeleteView):
    model = StudentClass
    success_url = reverse_lazy("classes")
    template_name = "corecode/core_confirm_delete.html"
    success_message = "The class {} has been deleted with all its attached content"

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        messages.success(self.request, self.success_message.format(obj.name))
        return super(ClassDeleteView, self).delete(request, *args, **kwargs)


class SubjectListView(LoginRequiredMixin, SuccessMessageMixin, ListView):
    model = Subject
    template_name = "corecode/subject_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = SubjectForm()
        return context


class SubjectCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Subject
    form_class = SubjectForm
    template_name = "corecode/mgt_form.html"
    success_url = reverse_lazy("subjects")
    success_message = "New subject successfully added"


class SubjectUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Subject
    fields = ["name"]
    success_url = reverse_lazy("subjects")
    success_message = "Subject successfully updated."
    template_name = "corecode/mgt_form.html"


class SubjectDeleteView(LoginRequiredMixin, DeleteView):
    model = Subject
    success_url = reverse_lazy("subjects")
    template_name = "corecode/core_confirm_delete.html"
    success_message = "The subject {} has been deleted with all its attached content"

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        messages.success(self.request, self.success_message.format(obj.name))
        return super(SubjectDeleteView, self).delete(request, *args, **kwargs)


# -----------------------
# Current session/term view (safe lookups)
# -----------------------
class CurrentSessionAndTermView(LoginRequiredMixin, View):
    """Current Session and Term (safe when none exist)"""

    form_class = CurrentSessionForm
    template_name = "corecode/current_session.html"

    def get(self, request, *args, **kwargs):
        current_session = AcademicSession.objects.filter(current=True).first()
        current_term = AcademicTerm.objects.filter(current=True).first()

        form_initial = {}
        if current_session:
            form_initial["current_session"] = current_session
        if current_term:
            form_initial["current_term"] = current_term

        form = self.form_class(initial=form_initial)
        return render(request, self.template_name, {"form": form})

    def post(self, request, *args, **kwargs):
        current_session = AcademicSession.objects.filter(current=True).first()
        current_term = AcademicTerm.objects.filter(current=True).first()

        form = self.form_class(
            request.POST,
            initial={
                "current_session": current_session,
                "current_term": current_term,
            },
        )
        if form.is_valid():
            session = form.cleaned_data["current_session"]
            term = form.cleaned_data["current_term"]
            # set chosen session/term as current (safe-checks)
            if session:
                AcademicSession.objects.filter(name=session).update(current=True)
                AcademicSession.objects.exclude(name=session).update(current=False)
            if term:
                AcademicTerm.objects.filter(name=term).update(current=True)
                AcademicTerm.objects.exclude(name=term).update(current=False)

            messages.success(request, "Current session and term updated.")
        return render(request, self.template_name, {"form": form})


# -----------------------
# Results: create / edit / list
# -----------------------
class CreateResultView(LoginRequiredMixin, View):
    """
    Two-step create flow:
      - GET: show all students (select checkboxes)
      - POST without 'finish': user selected students -> show step2 form (session/term/subjects)
      - POST with 'finish': create blank Result rows (test/exam defaults to 0)
    """
    # Use the templates your project expects. Adjust paths if needed.
    template_step1 = "corecode/create_result.html"
    template_step2 = "corecode/create_result_page2.html"

    def get(self, request, *args, **kwargs):
        students = Student.objects.all().order_by("surname", "firstname")
        # instantiate empty form prefilled with middleware current session/term if present
        initial = {}
        if hasattr(request, "current_session"):
            initial["session"] = request.current_session
        if hasattr(request, "current_term"):
            initial["term"] = request.current_term
        form = CreateResults(initial=initial)
        return render(request, self.template_step1, {"students": students, "form": form})

    def post(self, request, *args, **kwargs):
        # Step 2 final submit
        if "finish" in request.POST:
            form = CreateResults(request.POST)
            students_csv = request.POST.get("students", "")
            # create a students queryset to re-render if form invalid
            selected_ids = [s for s in students_csv.split(",") if s.strip()]
            students_qs = Student.objects.filter(pk__in=selected_ids).order_by("surname", "firstname") if selected_ids else Student.objects.none()

            if form.is_valid():
                subjects = form.cleaned_data["subjects"]
                session = form.cleaned_data["session"]
                term = form.cleaned_data["term"]
                created = 0
                to_create = []
                for sid in selected_ids:
                    try:
                        stu = Student.objects.get(pk=int(sid))
                    except (Student.DoesNotExist, ValueError):
                        continue
                    # skip students with no class (optional)
                    if not stu.current_class:
                        continue
                    for subject in subjects:
                        exists = Result.objects.filter(
                            session=session,
                            term=term,
                            current_class=stu.current_class,
                            subject=subject,
                            student=stu,
                        ).exists()
                        if not exists:
                            to_create.append(
                                Result(
                                    session=session,
                                    term=term,
                                    current_class=stu.current_class,
                                    subject=subject,
                                    student=stu,
                                )
                            )
                            created += 1
                if to_create:
                    Result.objects.bulk_create(to_create)
                messages.success(request, f"{created} result records created (if any).")
                return redirect("edit-results")
            else:
                messages.error(request, "Please correct errors on the form.")
                # re-render step2 with student objects and the CSV string for hidden input
                return render(
                    request,
                    self.template_step2,
                    {
                        "form": form,
                        "students": students_qs,
                        "students_csv": students_csv,
                        "count": len(selected_ids),
                    },
                )

        # Step 1 submit (selected students)
        id_list = request.POST.getlist("students")
        if id_list:
            initial = {}
            if hasattr(request, "current_session"):
                initial["session"] = request.current_session
            if hasattr(request, "current_term"):
                initial["term"] = request.current_term
            form = CreateResults(initial=initial)
            # fetch student objects to pass to template (so {% for student in students %} works)
            students_qs = Student.objects.filter(pk__in=id_list).order_by("surname", "firstname")
            studentlist = ",".join(id_list)
            return render(
                request,
                self.template_step2,
                {"students": students_qs, "form": form, "count": len(id_list), "students_csv": studentlist},
            )
        else:
            messages.warning(request, "You didn't select any student.")
            return redirect("create-result")


def edit_results(request):
    """
    Edit existing results for the current session & term using a modelformset.
    """
    session = getattr(request, "current_session", None)
    term = getattr(request, "current_term", None)

    if request.method == "POST":
        formset = EditResults(request.POST)
        if formset.is_valid():
            formset.save()
            messages.success(request, "Results successfully updated.")
            return redirect("edit-results")
        else:
            messages.error(request, "Please fix errors in the results form.")
    else:
        if session and term:
            queryset = Result.objects.filter(session=session, term=term)
        else:
            queryset = Result.objects.all()
        formset = EditResults(queryset=queryset)

    return render(request, "result/edit_results.html", {"formset": formset})


class ResultListView(GenericView):
    template_name = "result/all_results.html"

    def get(self, request, *args, **kwargs):
        session = getattr(request, "current_session", None)
        term = getattr(request, "current_term", None)

        if session and term:
            results = Result.objects.filter(session=session, term=term).select_related("student", "subject")
        else:
            results = Result.objects.all().select_related("student", "subject")

        grouped = defaultdict(list)
        for r in results:
            grouped[r.student.id].append(r)

        bulk = {}
        for sid, res_list in grouped.items():
            test_total = sum(r.test_score for r in res_list)
            exam_total = sum(r.exam_score for r in res_list)
            bulk[sid] = {
                "student": res_list[0].student,
                "subjects": res_list,
                "test_total": test_total,
                "exam_total": exam_total,
                "total_total": test_total + exam_total,
            }

        return render(request, self.template_name, {"results": bulk})


# -----------------------
# Role redirect and dashboards
# -----------------------
@login_required
def role_redirect(request):
    user = request.user
    if user.is_superuser or user.groups.filter(name="Head").exists():
        return redirect("head-dashboard")
    if user.groups.filter(name="Teacher").exists():
        return redirect("teacher-dashboard")
    if user.groups.filter(name="Parent").exists():
        return redirect("parent-dashboard")
    if user.groups.filter(name__in=["Staff", "Admin", "AdminStaff"]).exists():
        return redirect("staff-dashboard")
    return redirect("home")

# top of apps/corecode/views.py (add these)
from django.contrib.auth import get_user_model

# optional: some projects have a finance app; import if exists
try:
    from apps.finance.models import Invoice
except Exception:
    Invoice = None

# apps/corecode/views.py (imports at top of file)
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView

from apps.students.models import Student
from apps.result.models import Result
from apps.staffs.models import Staff

# finance invoice model if present (optional)
try:
    from apps.finance.models import Invoice
except Exception:
    Invoice = None


class HeadDashboardView(LoginRequiredMixin, TemplateView):
    """
    Head dashboard with accurate, de-duplicated counts.
    Use .distinct().count() for any queryset that might join to other tables
    (subjects, classes, results, etc.) to avoid double-counting rows.
    """
    template_name = "corecode/head_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # ---------- STUDENTS ----------
        # Use distinct() to avoid duplicates caused by joins (subjects/results/classes)
        context["students_count"] = Student.objects.distinct().count()

        # ---------- STAFF ----------
        # Counting Staff model rows (use distinct() to be safe)
        context["staff_count"] = Staff.objects.distinct().count()

        # ---------- TEACHERS ----------
        # Flexible match on group name (Teacher, Teachers, Senior Teacher, etc.)
        teachers_qs = Staff.objects.filter(group__name__icontains="teach").distinct()
        context["teachers"] = teachers_qs
        context["teachers_count"] = teachers_qs.count()

        # ---------- RESULTS ----------
        session = getattr(self.request, "current_session", None)
        term = getattr(self.request, "current_term", None)
        if session and term:
            results_qs = Result.objects.filter(session=session, term=term)
        else:
            results_qs = Result.objects.all()
        # results may join to student/subject — distinct for safety
        context["results_count"] = results_qs.distinct().count()

        # ---------- FINANCE ----------
        if Invoice is not None:
            context["invoices_count"] = Invoice.objects.distinct().count()
        else:
            context["invoices_count"] = 0

        return context


class TeacherDashboardView(LoginRequiredMixin, TemplateView):
    template_name = "corecode/teacher_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        # If StudentClass has a 'teacher' field, use it to filter.
        # Fallback: show all students (for now).
        teacher_classes = StudentClass.objects.none()
        if "teacher" in [f.name for f in StudentClass._meta.fields]:
            teacher_classes = StudentClass.objects.filter(teacher=user)

        if teacher_classes.exists():
            students_qs = Student.objects.filter(current_class__in=teacher_classes).order_by("surname", "firstname")
        else:
            students_qs = Student.objects.all().order_by("surname", "firstname")

        context["students"] = students_qs
        return context


class ParentDashboardView(LoginRequiredMixin, TemplateView):
    template_name = "corecode/parent_dashboard.html"


class StaffDashboardView(LoginRequiredMixin, TemplateView):
    template_name = "corecode/staff_dashboard.html"


# convenience home view that redirects depending on role
@login_required
def home(request):
    user = request.user
    if user.is_superuser or user.groups.filter(name="Head").exists():
        return redirect("head-dashboard")
    elif user.groups.filter(name="Teacher").exists():
        return redirect("teacher-dashboard")
    elif user.groups.filter(name="Parent").exists():
        return redirect("parent-dashboard")
    elif user.groups.filter(name="Staff").exists():
        return redirect("staff-dashboard")
    else:
        return render(request, "home.html")



# apps/corecode/views.py
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from apps.students.models import Student
from apps.result.models import Result
from apps.students.models import Student, Parent
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from apps.students.models import Student, Parent
from apps.result.models import Result

@login_required
def parent_dashboard(request):
    # Get the parent instance
    parent = request.user.parent_profile  # OneToOneField from User -> Parent

    # Get all children
    children = parent.students.all()

    children_data = []
    for child in children:
        # Fetch the latest results for the current session & term if needed
        latest_results = Result.objects.filter(student=child).order_by('-session__start_date', '-term__id')
        
        # Compute summary info (optional)
        if latest_results.exists():
            test_total = sum(r.test_score for r in latest_results)
            exam_total = sum(r.exam_score for r in latest_results)
            total = test_total + exam_total
            num_subjects = latest_results.count()
            average = total / num_subjects if num_subjects else 0
        else:
            test_total = exam_total = total = average = num_subjects = 0

        children_data.append({
            'student': child,
            'num_subjects': num_subjects,
            'average': round(average, 2),
            'test_total': test_total,
            'exam_total': exam_total,
            'total': total,
            'results': latest_results,
        })

    return render(request, "corecode/parent_dashboard.html", {
        "children_data": children_data,
    })

