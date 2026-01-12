from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from django.contrib.auth import views as auth_views

urlpatterns = [
    # Admin
    path("admin/", admin.site.urls),

    # 🔐 Authentication (login, logout, password reset, etc.)
    path("auth/", include("django.contrib.auth.urls")),

    # Explicit login/logout URLs for easier reference
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(next_page="login"), name="logout"),

    # 🌍 Core / home
    path("", include("apps.corecode.urls")),

    # 🎓 Students
    path("student/", include("apps.students.urls")),

    # 👨‍🏫 Staff
    path("staff/", include("apps.staffs.urls")),

    # 💰 Finance / Fees
    path("finance/", include("apps.finance.urls")),

    # 📊 Results
    path("result/", include("apps.result.urls")),
]

# Media files (profile pics, documents, etc.)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
