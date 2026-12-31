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


    domains = Domain.objects.filter(
        domain_name__in=['Java', 'SQL']
    ).order_by('domain_name')

    return render(
        request,
        'core/skill_selection.html',
        {'domains': domains}
    )