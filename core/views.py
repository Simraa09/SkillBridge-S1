import csv
import io

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from assessments.models import AssessmentAttempt
from .forms import DomainForm, QuestionForm, TestForm
from .models import Domain, Question, Test


def is_admin(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def is_student(user):
    return user.is_authenticated and not (user.is_staff or user.is_superuser)


admin_required = user_passes_test(is_admin, login_url='login')
student_required = user_passes_test(is_student, login_url='login')


# -------------------- DASHBOARDS --------------------

@admin_required
def admin_dashboard(request):
    User = get_user_model()
    context = {
        'domain_count': Domain.objects.count(),
        'active_domain_count': Domain.objects.filter(is_active=True).count(),
        'question_count': Question.objects.count(),
        'active_question_count': Question.objects.filter(is_active=True).count(),
        'test_count': Test.objects.count(),
        'published_test_count': Test.objects.filter(is_active=True, is_visible=True).count(),
        'student_count': User.objects.filter(is_staff=False, is_superuser=False).count(),
        'attempt_count': AssessmentAttempt.objects.count(),
        'completed_attempt_count': AssessmentAttempt.objects.filter(attempt_status='Completed').count(),
        'recent_attempts': AssessmentAttempt.objects.select_related(
            'user', 'domain', 'test'
        ).order_by('-started_at')[:5],
    }
    return render(request, 'core/admin_dashboard.html', context)


@student_required
def skill_selection(request):
    domains = Domain.objects.filter(
        domain_name__in=['Java', 'SQL']
    ).order_by('domain_name')

    return render(
        request,
        'core/skill_selection.html',
        {'domains': domains}
    )