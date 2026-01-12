from collections import defaultdict
import re
import json
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.views.generic import View
from django.db.models import Q

from apps.students.models import Student, Parent
from apps.staffs.models import Staff
from apps.corecode.models import StudentClass

from .forms import CreateResults, EditResults
from .models import Result

logger = logging.getLogger(__name__)

# ---------- Configurable grade scale ----------
# Change these thresholds as you prefer. Keys are letters and values are minimum percentages.
GRADE_SCALE = [
    ("A", 81.0),
    ("B", 61.0),
    ("C", 41.0),
    ("D", 31.0),
    ("F", 0.0),
]

# Maximum marks for test and exam components (adjust if your school's split differs)
TEST_MAX = 100.0
EXAM_MAX = 100.0


def grade_for_score(score):
    """Return letter grade for a numeric score (expecting percentage 0-100) using GRADE_SCALE."""
    try:
        s = float(score)
    except (TypeError, ValueError):
        return "N/A"
    for letter, thresh in GRADE_SCALE:
        if s >= thresh:
            return letter
    return "N/A"


def _user_is_head(user):
    return user.groups.filter(name__iexact="head").exists()


def _user_is_teacher(user):
    return user.groups.filter(name__iexact="teacher").exists()


def _parse_students_value(students_value):
    if not students_value:
        return []
    if re.fullmatch(r'[0-9,\s]+', students_value):
        parts = [p.strip() for p in students_value.split(',') if p.strip()]
        ids = []
        for p in parts:
            try:
                ids.append(int(p))
            except ValueError:
                continue
        return ids
    found = re.findall(r'\d+', students_value)
    ids = []
    for f in found:
        try:
            ids.append(int(f))
        except ValueError:
            continue
    return ids

@login_required
def create_result(request):
    # Permission
    if not (_user_is_teacher(request.user) or _user_is_head(request.user)):
        messages.error(request, "You don't have permission to create results.")
        return HttpResponseForbidden()

    # Allowed students depending on teacher/head
    allowed_classes = None
    if _user_is_teacher(request.user):
        staff = Staff.objects.filter(user=request.user).first()
        if staff:
            allowed_classes = staff.classes.all()
            students_qs = Student.objects.filter(current_class__in=allowed_classes).order_by("surname", "firstname")
        else:
            students_qs = Student.objects.none()
    else:
        students_qs = Student.objects.all().order_by("surname", "firstname")

    if request.method == "POST":
        # Final submit (step2)
        if "finish" in request.POST:
            form = CreateResults(request.POST)
            students_value = request.POST.get("students", "")
            selected_ids = _parse_students_value(students_value)
            selected_students = Student.objects.filter(pk__in=selected_ids).order_by("surname", "firstname") if selected_ids else Student.objects.none()

            if form.is_valid():
                subjects = form.cleaned_data.get("subjects", [])
                session = form.cleaned_data.get("session")
                term = form.cleaned_data.get("term")

                to_create = []
                created = 0
                for sid in selected_ids:
                    try:
                        stu = Student.objects.get(pk=int(sid))
                    except (Student.DoesNotExist, ValueError):
                        continue

                    if _user_is_teacher(request.user) and allowed_classes is not None:
                        if stu.current_class not in allowed_classes:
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
                # <-- NAMESPACED redirect (fixed)
                return redirect("result:edit-results")
            else:
                messages.error(request, "Please correct errors on the form.")
                return render(
                    request,
                    "result/create_result_page2.html",
                    {
                        "form": form,
                        "students": selected_students,
                        "students_csv": ",".join(str(i) for i in selected_ids),
                        "count": len(selected_ids),
                    },
                )

        # Step1 submit: checkboxes named 'students'
        id_list = request.POST.getlist("students")
        if not id_list and request.POST.get("students"):
            id_list = [str(i) for i in _parse_students_value(request.POST.get("students"))]

        if id_list:
            if _user_is_teacher(request.user) and allowed_classes is not None:
                id_list = list(
                    Student.objects.filter(pk__in=id_list, current_class__in=allowed_classes)
                    .order_by("surname", "firstname")
                    .values_list("pk", flat=True)
                )

            selected_students = Student.objects.filter(pk__in=id_list).order_by("surname", "firstname")
            form = CreateResults(initial={"session": getattr(request, "current_session", None), "term": getattr(request, "current_term", None)})
            students_csv = ",".join(str(i) for i in id_list)
            return render(
                request,
                "result/create_result_page2.html",
                {
                    "students": selected_students,
                    "form": form,
                    "count": selected_students.count(),
                    "students_csv": students_csv,
                },
            )
        else:
            messages.warning(request, "You didn't select any student.")
            return redirect("result:create-result")

    # GET
    return render(request, "result/create_result.html", {"students": students_qs})



@login_required
def edit_results(request):
    """
    Edit Results view:
    - Uses EditResults formset from apps/result/forms.py (includes id hidden field)
    - Shows server-side debug info (formset_debug) in template to help debugging
    """
    # permission check
    is_teacher = request.user.groups.filter(name__iexact="teacher").exists()
    is_head = request.user.groups.filter(name__iexact="head").exists()
    if not (is_teacher or is_head):
        messages.error(request, "You don't have permission to edit results.")
        return HttpResponseForbidden()

    # Build queryset (limit for teachers)
    if is_teacher:
        staff = Staff.objects.filter(user=request.user).first()
        allowed_classes = staff.classes.all() if staff else []
        results_qs = Result.objects.filter(
            session=getattr(request, "current_session", None),
            term=getattr(request, "current_term", None),
            current_class__in=allowed_classes,
        )
    else:
        results_qs = Result.objects.filter(
            session=getattr(request, "current_session", None),
            term=getattr(request, "current_term", None),
        )

    formset_debug = {}
    if request.method == "POST":
        # instantiate with POST data
        formset = EditResults(request.POST, queryset=results_qs)

        # collect debug info to show on the page (useful during dev)
        try:
            # raw POST payload (convert QueryDict to dict of lists for readable output)
            post_dict = dict(request.POST.lists())
            mgmt_vals = {
                "TOTAL_FORMS": request.POST.get("form-TOTAL_FORMS"),
                "INITIAL_FORMS": request.POST.get("form-INITIAL_FORMS"),
                "MIN_NUM_FORMS": request.POST.get("form-MIN_NUM_FORMS"),
                "MAX_NUM_FORMS": request.POST.get("form-MAX_NUM_FORMS"),
            }

            formset_debug = {
                "raw_post": post_dict,
                "management_values": mgmt_vals,
                "is_valid": None,
                "non_form_errors": [],
                "form_errors": [],
                "exception": None,
            }

            # validate and gather errors
            formset_debug["is_valid"] = formset.is_valid()
            formset_debug["non_form_errors"] = list(formset.non_form_errors())
            for idx, f in enumerate(formset):
                fe = {
                    "index": idx,
                    "errors": f.errors,
                    "non_field_errors": list(f.non_field_errors()),
                    "cleaned_data": getattr(f, "cleaned_data", None),
                    "has_changed": getattr(f, "has_changed", None),
                }
                formset_debug["form_errors"].append(fe)

            # log summary to server console / log
            logger.debug("edit_results: formset.is_valid=%s", formset_debug["is_valid"])
            logger.debug("edit_results: management=%s", json.dumps(mgmt_vals))
            logger.debug("edit_results: per-form errors=%s", json.dumps(formset_debug["form_errors"], default=str))

        except Exception as e:
            logger.exception("Error while preparing formset debug")
            formset_debug["exception"] = str(e)

        # Save if valid
        if formset_debug.get("is_valid"):
            try:
                with transaction.atomic():
                    formset.save()
                messages.success(request, "Results successfully updated")
                return redirect("result:edit-results")
            except Exception as e:
                logger.exception("Error saving formset")
                formset_debug["exception"] = str(e)
                messages.error(request, f"Error saving results: {e}")
        else:
            messages.error(request, "Please fix errors in the results form below. See debug box for details.")

    else:
        formset = EditResults(queryset=results_qs)

    return render(request, "result/edit_results.html", {"formset": formset, "formset_debug": formset_debug})


class ResultListView(LoginRequiredMixin, View):
    template_name = "result/all_results.html"

    def _compute_student_summary(self, rows, class_id, subject_positions_map):
        """
        rows: list of Result objects for a single student
        class_id: id of class the student belongs to (used to lookup subject positions)
        subject_positions_map: dict keyed by (class_id, subject_id, student_id) -> position
        returns dict with subjects list, totals, average_percent (0-100), overall_grade
        """
        subjects_list = []
        test_total = 0.0
        exam_total = 0.0

        # Order subjects for display - if subject has 'name' attribute use it
        rows_sorted = sorted(rows, key=lambda r: getattr(r.subject, "name", str(r.subject)))

        for r in rows_sorted:
            sub_test = float(r.test_score or 0)
            sub_exam = float(r.exam_score or 0)
            sub_total = sub_test + sub_exam
            test_total += sub_test
            exam_total += sub_exam

            # Compute subject percentage components
            subject_test_percent = (sub_test / TEST_MAX) * 100.0 if TEST_MAX else 0.0
            subject_exam_percent = (sub_exam / EXAM_MAX) * 100.0 if EXAM_MAX else 0.0
            subject_avg_percent = (subject_test_percent + subject_exam_percent) / 2.0

            # Subject grade is based on the subject's average percent (not raw sum)
            subject_grade = grade_for_score(subject_avg_percent)

            # subject id (support FK or raw value)
            subj_obj = getattr(r, "subject", None)
            subj_id = None
            if hasattr(subj_obj, "id"):
                subj_id = getattr(subj_obj, "id")
            else:
                # fall back to result field if you store subject as text/primitive
                subj_id = getattr(r, "subject_id", None) or None

            # lookup subject position for this class and subject
            subj_pos = None
            if subj_id is not None:
                subj_pos = subject_positions_map.get((class_id, subj_id, r.student.id))

            subjects_list.append({
                "result_obj": r,
                "subject": getattr(r.subject, "name", r.subject),
                "subject_id": subj_id,
                "test_score": sub_test,
                "exam_score": sub_exam,
                "total_score": sub_total,
                "subject_avg_percent": round(subject_avg_percent, 2),
                "grade": subject_grade,
                "subject_position": subj_pos,
            })

        num_subjects = len(rows_sorted)
        grand_total = test_total + exam_total

        # Compute overall percent: average of test% and exam% across all subjects
        if num_subjects > 0 and TEST_MAX and EXAM_MAX:
            test_avg_percent = (test_total / (num_subjects * TEST_MAX)) * 100.0
            exam_avg_percent = (exam_total / (num_subjects * EXAM_MAX)) * 100.0
            overall_average_percent = (test_avg_percent + exam_avg_percent) / 2.0
        else:
            test_avg_percent = 0.0
            exam_avg_percent = 0.0
            overall_average_percent = 0.0

        overall_grade = grade_for_score(overall_average_percent)

        return {
            "subjects": subjects_list,
            "test_total": round(test_total, 2),
            "exam_total": round(exam_total, 2),
            "grand_total": round(grand_total, 2),
            "num_subjects": num_subjects,
            "average": round(overall_average_percent, 2),  # percent 0-100
            "overall_grade": overall_grade,
        }

    def get(self, request, *args, **kwargs):
        session = getattr(request, "current_session", None)
        term = getattr(request, "current_term", None)

        class_id = request.GET.get("class_id") or request.GET.get("class")
        query = (request.GET.get("q") or "").strip()

        # Allowed classes for teacher
        if _user_is_teacher(request.user):
            staff = Staff.objects.filter(user=request.user).first()
            allowed_classes = staff.classes.all() if staff else StudentClass.objects.none()
        else:
            allowed_classes = None

        if _user_is_teacher(request.user) and allowed_classes is not None:
            classes = allowed_classes.order_by("name")
        else:
            classes = StudentClass.objects.all().order_by("name")

        # Prefetch related to reduce DB hits
        base_qs = (
            Result.objects.filter(session=session, term=term)
            .select_related("student", "subject", "current_class")
            .order_by("student__surname", "student__firstname", "subject__name")
        )

        class_obj = None
        if class_id:
            try:
                class_obj = StudentClass.objects.get(pk=int(class_id))
            except (ValueError, StudentClass.DoesNotExist):
                class_obj = None
            if class_obj:
                base_qs = base_qs.filter(current_class=class_obj)

        if _user_is_teacher(request.user) and allowed_classes is not None:
            base_qs = base_qs.filter(current_class__in=allowed_classes)

        # Robust student search across common student fields
        if query:
            candidate_fields = [
                "surname",
                "firstname",
                "last_name",
                "first_name",
                "reg_no",
                "regno",
                "registration_number",
                "name",
                "username",
            ]
            student_field_names = [f.name for f in Student._meta.fields]
            qfilter = Q()
            for field in candidate_fields:
                if field in student_field_names:
                    qfilter |= Q(**{f"student__{field}__icontains": query})
            if qfilter:
                base_qs = base_qs.filter(qfilter)

        # --------------------------
        # Build per-class per-subject score lists so we can compute subject positions
        # key: (class_id, subject_id) -> list of (student_id, total_score)
        per_class_subject_scores = defaultdict(list)
        # Also keep all results in memory from base_qs (we'll iterate again)
        base_results = list(base_qs)

        for r in base_results:
            cls_id = r.current_class.id if r.current_class else None
            # subject id resolution - support FK or plain field
            subj_obj = getattr(r, "subject", None)
            if hasattr(subj_obj, "id"):
                subj_id = getattr(subj_obj, "id")
            else:
                subj_id = getattr(r, "subject_id", None)
            # compute raw total for subject ranking (test + exam)
            total_score = float(r.test_score or 0) + float(r.exam_score or 0)
            per_class_subject_scores[(cls_id, subj_id)].append((r.student.id, total_score))

        # Now compute dense ranking per (class, subject)
        # subject_positions_map: (class_id, subject_id, student_id) -> position(int)
        subject_positions_map = {}
        for (cls_sub_key, records) in per_class_subject_scores.items():
            cls_id, subj_id = cls_sub_key
            # sort by total desc
            records_sorted = sorted(records, key=lambda t: t[1], reverse=True)
            prev_score = None
            dense_rank = 0
            for student_id, tot in records_sorted:
                if prev_score is None or tot != prev_score:
                    dense_rank += 1
                    prev_score = tot
                subject_positions_map[(cls_id, subj_id, student_id)] = dense_rank

        # Group results by (class_id, student_id)
        grouped = defaultdict(list)
        for r in base_results:
            cls_id = r.current_class.id if r.current_class else None
            grouped[(cls_id, r.student.id)].append(r)

        # Build per-class student summaries
        per_class_students = defaultdict(list)
        for (cls_id, sid), rows in grouped.items():
            summary = self._compute_student_summary(rows, cls_id, subject_positions_map)
            student_obj = rows[0].student
            class_obj_ref = rows[0].current_class
            per_class_students[cls_id].append({
                "student": student_obj,
                "student_id": sid,
                "class_obj": class_obj_ref,
                "subjects": summary["subjects"],
                "test_total": summary["test_total"],
                "exam_total": summary["exam_total"],
                "grand_total": summary["grand_total"],
                "num_subjects": summary["num_subjects"],
                "average": summary["average"],  # percent
                "overall_grade": summary["overall_grade"],
            })

        # Compute dense ranking per class based on average (descending).
        results_by_class = {}
        for cls_id, stud_list in per_class_students.items():
            # Sort by average then grand_total as tiebreaker
            sorted_list = sorted(
                stud_list,
                key=lambda s: (s["average"], s["grand_total"]),
                reverse=True,
            )
            prev_score = None
            dense_rank = 0
            for s in sorted_list:
                # Use average as the key for ranking
                current_score = s["average"]
                if prev_score is None or current_score != prev_score:
                    dense_rank += 1
                    prev_score = current_score
                s["position"] = dense_rank
            results_by_class[cls_id] = sorted_list

        rows_for_display = None
        if class_obj:
            rows_for_display = results_by_class.get(class_obj.id, [])

        context = {
            "classes": classes,
            "selected_class": class_obj,
            "query": query,
            "results_by_class": results_by_class,
            "rows_for_display": rows_for_display,
            "session": session,
            "term": term,
        }
        return render(request, self.template_name, context)


class ParentResultsView(LoginRequiredMixin, View):
    template_name = "result/parent_results.html"

    def get(self, request, *args, **kwargs):
        # Try to fetch Parent profile linked to this logged-in User
        try:
            parent = request.user.parent_profile
        except Exception:
            messages.error(request, "You are not registered as a parent. Contact admin.")
            return redirect("home")

        session = getattr(request, "current_session", None)
        term = getattr(request, "current_term", None)

        # fetch only results for this parent's students
        student_qs = parent.students.all()
        if not student_qs.exists():
            messages.info(request, "No student(s) linked to your account yet.")
            return render(request, self.template_name, {"results": [], "session": session, "term": term})

        results_qs = (
            Result.objects.filter(session=session, term=term, student__in=student_qs)
            .select_related("student", "subject", "current_class")
            .order_by("student__surname", "student__firstname", "subject__name")
        )

        # Group by student and compute totals/averages (same logic as other views)
        bulk = {}
        for res in results_qs:
            sid = res.student.id
            if sid not in bulk:
                bulk[sid] = {
                    "student": res.student,
                    "subjects": [],
                    "test_total": 0.0,
                    "exam_total": 0.0,
                }
            bulk[sid]["subjects"].append(res)
            bulk[sid]["test_total"] += float(res.test_score or 0)
            bulk[sid]["exam_total"] += float(res.exam_score or 0)

        # Convert to summary dicts
        summaries = []
        for sid, info in bulk.items():
            rows = info["subjects"]
            subjects_list = []
            for r in rows:
                sub_test = float(r.test_score or 0)
                sub_exam = float(r.exam_score or 0)
                sub_total = sub_test + sub_exam

                # percentage per subject
                subject_test_percent = (sub_test / TEST_MAX) * 100.0 if TEST_MAX else 0.0
                subject_exam_percent = (sub_exam / EXAM_MAX) * 100.0 if EXAM_MAX else 0.0
                subject_avg_percent = (subject_test_percent + subject_exam_percent) / 2.0
                subject_grade = grade_for_score(subject_avg_percent)

                subjects_list.append({
                    "result_obj": r,
                    "subject": getattr(r.subject, "name", r.subject),
                    "test_score": sub_test,
                    "exam_score": sub_exam,
                    "total_score": sub_total,
                    "subject_avg_percent": round(subject_avg_percent, 2),
                    "grade": subject_grade,
                })

            num_subjects = len(rows) or 0
            grand_total = info["test_total"] + info["exam_total"]

            if num_subjects > 0 and TEST_MAX and EXAM_MAX:
                test_avg_percent = (info["test_total"] / (num_subjects * TEST_MAX)) * 100.0
                exam_avg_percent = (info["exam_total"] / (num_subjects * EXAM_MAX)) * 100.0
                overall_average_percent = (test_avg_percent + exam_avg_percent) / 2.0
            else:
                overall_average_percent = 0.0

            summaries.append({
                "student": info["student"],
                "subjects": sorted(subjects_list, key=lambda s: s["subject"]),
                "test_total": round(info["test_total"], 2),
                "exam_total": round(info["exam_total"], 2),
                "grand_total": round(grand_total, 2),
                "num_subjects": num_subjects,
                "average": round(overall_average_percent, 2),
                "overall_grade": grade_for_score(overall_average_percent),
            })

        return render(request, self.template_name, {"results": summaries, "session": session, "term": term})
    
    
    from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import get_object_or_404
from django.utils.safestring import mark_safe

# Place after your other views/classes in apps/result/views.py
from django.db.models import Sum  # add near other imports at top of views.py

@login_required
def student_result_detail(request, student_id):
    """
    Show a single student's result slip with:
      - per-subject position (within the same class / session / term)
      - "out of N" for each subject
      - overall class position (dense rank) and "out of N" students in class
    Permission logic preserved from your original function.
    """
    # load student
    student = get_object_or_404(Student, pk=student_id)

    # permission checks (same logic as you already had)
    user = request.user
    if user.is_superuser or _user_is_head(user):
        allowed = True
    elif _user_is_teacher(user):
        staff = Staff.objects.filter(user=user).first()
        allowed = bool(staff and student.current_class in staff.classes.all())
    else:
        # parent?
        try:
            parent_profile = user.parent_profile
            allowed = student in parent_profile.students.all()
        except Exception:
            allowed = False

        # student user (if Student.user is linked)
        if not allowed and hasattr(student, "user") and student.user:
            if user == student.user:
                allowed = True

    if not allowed:
        messages.error(request, "You are not authorized to view this student's results.")
        return redirect("result:all-results")  # adjust name if different

    # current session/term
    session = getattr(request, "current_session", None)
    term = getattr(request, "current_term", None)

    # student's result rows for the session/term
    results_qs = (
        Result.objects.filter(student=student, session=session, term=term)
        .select_related("subject", "current_class")
        .order_by("subject__name")
    )

    # Build subject rows + totals (initially same as your version)
    subjects = []
    test_total = 0.0
    exam_total = 0.0
    for r in results_qs:
        t = float(r.test_score or 0)
        e = float(r.exam_score or 0)
        total = t + e
        test_total += t
        exam_total += e

        # subject percent and grade (same formula as elsewhere)
        subject_test_percent = (t / TEST_MAX) * 100.0 if TEST_MAX else 0.0
        subject_exam_percent = (e / EXAM_MAX) * 100.0 if EXAM_MAX else 0.0
        subject_avg_percent = (subject_test_percent + subject_exam_percent) / 2.0
        grade = grade_for_score(subject_avg_percent)

        subjects.append({
            "result_obj": r,
            "subject_name": getattr(r.subject, "name", str(r.subject)),
            "subject_obj": getattr(r, "subject", None),   # keep object for lookup
            "test_score": t,
            "exam_score": e,
            "total_score": total,
            "subject_avg_percent": round(subject_avg_percent, 2),
            "grade": grade,
            # subject_position/subject_out_of will be filled below
            "subject_position": None,
            "subject_out_of": 0,
        })

    num_subjects = len(subjects) or 0
    grand_total = test_total + exam_total
    if num_subjects > 0 and TEST_MAX and EXAM_MAX:
        test_avg_percent = (test_total / (num_subjects * TEST_MAX)) * 100.0
        exam_avg_percent = (exam_total / (num_subjects * EXAM_MAX)) * 100.0
        overall_average_percent = (test_avg_percent + exam_avg_percent) / 2.0
    else:
        overall_average_percent = 0.0

    # ---------------------------
    # Compute subject positions (within same class/session/term)
    # ---------------------------
    cls = getattr(student, "current_class", None)
    if cls:
        # For each subject this student has, build totals for everyone in the same class
        # We'll compute dense rank (1,2,2,3) per subject.
        for s in subjects:
            subj_obj = s.get("subject_obj")
            if not subj_obj:
                s["subject_position"] = None
                s["subject_out_of"] = 0
                continue

            # gather totals for this subject in the same class/session/term
            subj_scores_qs = Result.objects.filter(
                current_class=cls,
                subject=subj_obj,
                session=session,
                term=term
            ).values_list('test_score', 'exam_score')

            totals = []
            for tt, ee in subj_scores_qs:
                try:
                    tot = float(tt or 0) + float(ee or 0)
                except Exception:
                    tot = 0.0
                totals.append(tot)

            if not totals:
                s["subject_position"] = None
                s["subject_out_of"] = 0
            else:
                # dense ranking
                totals_sorted = sorted(totals, reverse=True)
                prev = None
                dense = 0
                rank_map = {}  # score -> rank
                for val in totals_sorted:
                    if prev is None or val != prev:
                        dense += 1
                        prev = val
                    if val not in rank_map:
                        rank_map[val] = dense
                my_score = s["total_score"]
                s["subject_position"] = rank_map.get(my_score)
                s["subject_out_of"] = len(totals)
    else:
        # no class: leave positions empty
        for s in subjects:
            s["subject_position"] = None
            s["subject_out_of"] = 0

    # ---------------------------
    # Compute overall class positions (dense rank) "out of N students"
    # Rank key: overall_average_percent (same formula as used above), tie-breaker: grand_total
    # ---------------------------
    overall_position = None
    overall_out_of = 0
    if cls:
        # gather all students in this class who have results this session/term
        class_results = Result.objects.filter(
            current_class=cls,
            session=session,
            term=term
        ).select_related('student')

        # aggregate per student: test_total, exam_total, num_subjects
        per_student = {}
        for rr in class_results:
            sid = rr.student.id
            if sid not in per_student:
                per_student[sid] = {
                    "student": rr.student,
                    "test_total": 0.0,
                    "exam_total": 0.0,
                    "num_subjects": 0,
                }
            per_student[sid]["test_total"] += float(rr.test_score or 0)
            per_student[sid]["exam_total"] += float(rr.exam_score or 0)
            per_student[sid]["num_subjects"] += 1

        # build list of (student_id, avg_percent, grand_total)
        agg_list = []
        for sid, info in per_student.items():
            ns = info["num_subjects"] or 0
            gt = (info["test_total"] + info["exam_total"]) or 0.0
            if ns > 0 and TEST_MAX and EXAM_MAX:
                test_avg_pct = (info["test_total"] / (ns * TEST_MAX)) * 100.0
                exam_avg_pct = (info["exam_total"] / (ns * EXAM_MAX)) * 100.0
                avg_pct = (test_avg_pct + exam_avg_pct) / 2.0
            else:
                avg_pct = 0.0
            agg_list.append((sid, round(avg_pct, 6), round(gt, 6)))

        if agg_list:
            # sort by avg_pct desc, grand_total desc
            agg_list_sorted = sorted(agg_list, key=lambda t: (t[1], t[2]), reverse=True)

            prev_score = None
            dense_rank = 0
            # map student_id -> rank
            student_rank_map = {}
            for sid, avg_pct, gt in agg_list_sorted:
                if prev_score is None or avg_pct != prev_score:
                    dense_rank += 1
                    prev_score = avg_pct
                student_rank_map[sid] = dense_rank

            overall_out_of = len(agg_list_sorted)
            overall_position = student_rank_map.get(student.id)
        else:
            overall_out_of = 0
            overall_position = None
    else:
        overall_out_of = 0
        overall_position = None

    context = {
        "student": student,
        "subjects": subjects,
        "test_total": round(test_total, 2),
        "exam_total": round(exam_total, 2),
        "grand_total": round(grand_total, 2),
        "num_subjects": num_subjects,
        "average": round(overall_average_percent, 2),
        "overall_grade": grade_for_score(overall_average_percent),
        "session": session,
        "term": term,
        "overall_position": overall_position,
        "overall_out_of": overall_out_of,
    }
    return render(request, "result/student_result_detail.html", context)
