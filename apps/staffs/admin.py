from django.contrib import admin
from .models import Staff

@admin.register(Staff)
class StaffAdmin(admin.ModelAdmin):
    list_display = ('surname', 'firstname', 'current_status', 'gender', 'date_of_admission', 'mobile_number')
    search_fields = ('surname', 'firstname', 'mobile_number')
    list_filter = ('current_status', 'gender')
    ordering = ('surname', 'firstname')
