from django.urls import path

from .views import (
    StudentListView,
    StudentDetailView,
    StudentCreateView,
    StudentUpdateView,
    StudentDeleteView,
    StudentBulkUploadView,
    DownloadCSVView,
    ParentListView,
    ParentDetailView,
    student_filter_ajax,   # 👈 IMPORTANT (simple search + class filter)
)

urlpatterns = [
    # --------------------
    # Students
    # --------------------
    path("list/", StudentListView.as_view(), name="student-list"),
    path("create/", StudentCreateView.as_view(), name="student-create"),
    path("<int:pk>/", StudentDetailView.as_view(), name="student-detail"),
    path("<int:pk>/update/", StudentUpdateView.as_view(), name="student-update"),
    path("delete/<int:pk>/", StudentDeleteView.as_view(), name="student-delete"),

    # --------------------
    # Simple AJAX filter (search + class)
    # --------------------
    path("filter/", student_filter_ajax, name="student-filter-ajax"),

    # --------------------
    # Bulk upload
    # --------------------
    path("upload/", StudentBulkUploadView.as_view(), name="student-upload"),
    path("download-csv/", DownloadCSVView.as_view(), name="download-csv"),

    # --------------------
    # Parents
    # --------------------
    path("parents/", ParentListView.as_view(), name="parent-list"),
    path("parents/<int:pk>/", ParentDetailView.as_view(), name="parent-detail"),
]
