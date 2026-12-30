from django.contrib import admin
from .models import Domain, Question, Test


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

@admin.register(Test)
class TestAdmin(admin.ModelAdmin):
    list_display = (
        'test_id', 'test_name', 'domain', 'total_questions',
        'is_active', 'is_visible'
    )
    list_filter = ('domain', 'is_active', 'is_visible')
    search_fields = ('test_name',)
