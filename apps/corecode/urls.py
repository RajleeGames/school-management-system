from django.urls import path
from .views import (
    ClassCreateView,
    ClassDeleteView,
    ClassListView,
    ClassUpdateView,
    CurrentSessionAndTermView,
    IndexView,
    SessionCreateView,
    SessionDeleteView,
    SessionListView,
    SessionUpdateView,
    SiteConfigView,
    SubjectCreateView,
    SubjectDeleteView,
    SubjectListView,
    SubjectUpdateView,
    TermCreateView,
    TermDeleteView,
    TermListView,
    TermUpdateView,
    role_redirect,
    HeadDashboardView,
    TeacherDashboardView,
    
    StaffDashboardView,
    parent_dashboard, 
)

urlpatterns = [
    # Home & site settings
    path("", IndexView.as_view(), name="home"),
    path("site-config", SiteConfigView.as_view(), name="configs"),
    path("current-session/", CurrentSessionAndTermView.as_view(), name="current-session"),

    # Sessions
    path("session/list/", SessionListView.as_view(), name="sessions"),
    path("session/create/", SessionCreateView.as_view(), name="session-create"),
    path("session/<int:pk>/update/", SessionUpdateView.as_view(), name="session-update"),
    path("session/<int:pk>/delete/", SessionDeleteView.as_view(), name="session-delete"),
  
    # Terms
    path("term/list/", TermListView.as_view(), name="terms"),
    path("term/create/", TermCreateView.as_view(), name="term-create"),
    path("term/<int:pk>/update/", TermUpdateView.as_view(), name="term-update"),
    path("term/<int:pk>/delete/", TermDeleteView.as_view(), name="term-delete"),

    # Classes
    path("class/list/", ClassListView.as_view(), name="classes"),
    path("class/create/", ClassCreateView.as_view(), name="class-create"),
    path("class/<int:pk>/update/", ClassUpdateView.as_view(), name="class-update"),
    path("class/<int:pk>/delete/", ClassDeleteView.as_view(), name="class-delete"),

    # Subjects
    path("subject/list/", SubjectListView.as_view(), name="subjects"),
    path("subject/create/", SubjectCreateView.as_view(), name="subject-create"),
    path("subject/<int:pk>/update/", SubjectUpdateView.as_view(), name="subject-update"),
    path("subject/<int:pk>/delete/", SubjectDeleteView.as_view(), name="subject-delete"),

    # Role-based dashboards
    path("dashboard/", role_redirect, name="role-redirect"),
    path("dashboard/head/", HeadDashboardView.as_view(), name="head-dashboard"),
    path("dashboard/teacher/", TeacherDashboardView.as_view(), name="teacher-dashboard"),
    
    path("dashboard/staff/", StaffDashboardView.as_view(), name="staff-dashboard"),
    path("dashboard/parent/", parent_dashboard, name="parent-dashboard"),
]
