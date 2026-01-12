# apps/result/urls.py

from django.urls import path
from . import views
from .views import (
    ResultListView,
    create_result,
    edit_results,
    ParentResultsView,
    student_result_detail,
)

app_name = "result"

urlpatterns = [
    # 📝 Two-step create results
    path("create/", create_result, name="create-result"),

    # ✏️ Edit results (formset)
    path("edit-results/", edit_results, name="edit-results"),

    # 📊 Canonical list view
    path("list/", ResultListView.as_view(), name="result-list"),

    # 🔁 Backward-compatible alias
    path("view/all/", ResultListView.as_view(), name="view-results"),

    # 👨‍👩‍👧 Parent-facing results
    path("parent/", ParentResultsView.as_view(), name="parent-results"),

    # 🎓 Single student result (detail / slip)
    path(
        "student/<int:student_id>/",
        student_result_detail,
        name="student-result-detail",
    ),
]
