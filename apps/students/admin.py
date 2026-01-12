from django.contrib import admin
from django.contrib.auth import get_user_model

from .models import Student, StudentBulkUpload, Parent

User = get_user_model()


# -------------------------
# Student Admin
# -------------------------
@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        'registration_number',
        'surname',
        'firstname',
        'current_class',
        'gender',
        'current_status',
        'parent_count',
    )
    search_fields = (
        'surname',
        'firstname',
        'registration_number',
    )
    list_filter = (
        'current_class',
        'gender',
        'current_status',
    )
    ordering = ('surname', 'firstname')

    def parent_count(self, obj):
        return obj.parents.count()

    parent_count.short_description = "Parents"


# -------------------------
# Parent Admin
# -------------------------
@admin.register(Parent)
class ParentAdmin(admin.ModelAdmin):
    list_display = (
        'parent_name',
        'username',
        'phone',
        'student_count',
    )
    search_fields = (
        'user__username',
        'user__first_name',
        'user__last_name',
        'phone',
    )
    filter_horizontal = ('students',)
    ordering = ('user__username',)

    def parent_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    parent_name.short_description = "Parent Name"

    def username(self, obj):
        return obj.user.username

    username.short_description = "Username"

    def student_count(self, obj):
        return obj.students.count()

    student_count.short_description = "Children"


# -------------------------
# Student Bulk Upload Admin
# -------------------------
@admin.register(StudentBulkUpload)
class StudentBulkUploadAdmin(admin.ModelAdmin):
    list_display = ('csv_file', 'date_uploaded')
    readonly_fields = ('date_uploaded',)
