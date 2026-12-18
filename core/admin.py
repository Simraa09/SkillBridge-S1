from django.contrib import admin
from .models import Domain, Question


@admin.register(Domain)
class DomainAdmin(admin.ModelAdmin):
    list_display = ('domain_id', 'domain_name')
    search_fields = ('domain_name',)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = (
        'question_id',
        'domain',
        'difficulty_level',
        'marks',
        'is_active'
    )

    list_filter = ('domain', 'difficulty_level', 'is_active')
    search_fields = ('question_text',)