from django.contrib import admin
from .models import AssessmentAttempt, StudentResponse


@admin.register(AssessmentAttempt)
class AssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = (
        'attempt_id',
        'user',
        'domain',
        'test',
        'score_percentage',
        'attempt_status',
        'started_at'
    )

    list_filter = ('domain', 'test', 'attempt_status')
    search_fields = ('user__username',)


@admin.register(StudentResponse)
class StudentResponseAdmin(admin.ModelAdmin):
    list_display = (
        'response_id',
        'attempt',
        'question',
        'selected_option',
        'is_correct'
    )

    list_filter = ('is_correct',)