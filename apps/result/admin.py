from django.contrib import admin
from .models import Result

@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ('student', 'current_class', 'subject', 'session', 'term', 'test_score', 'exam_score', 'total_score')
    search_fields = ('student__surname', 'student__firstname', 'subject__name')
    list_filter = ('current_class', 'session', 'term', 'subject')
    ordering = ('student', 'subject')

    def total_score(self, obj):
        return obj.test_score + obj.exam_score
    total_score.short_description = 'Total Score'
