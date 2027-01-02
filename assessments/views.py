import random
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import Domain, Question, Test
from .models import AssessmentAttempt, StudentResponse


def is_student(user):
    return user.is_authenticated and not (user.is_staff or user.is_superuser)


student_required = user_passes_test(is_student, login_url='login')


@student_required
@require_POST
def start_test(request):
    test_id = request.POST.get('test_id')
    test = get_object_or_404(
        Test.objects.select_related('domain'),
        test_id=test_id,
        is_active=True,
        is_visible=True,
        domain__is_active=True
    )

    question_groups = []
    requirements = [
        ('Easy', test.easy_count),
        ('Medium', test.medium_count),
        ('Hard', test.hard_count),
    ]

    for difficulty, required_count in requirements:
        available = list(Question.objects.filter(
            domain=test.domain,
            difficulty_level=difficulty,
            is_active=True
        ))
        if len(available) < required_count:
            messages.error(
                request,
                f'The {test.test_name} test is temporarily unavailable because there are not enough active {difficulty} questions.'
            )
            return redirect('domain_tests', domain_id=test.domain_id)
        if required_count:
            question_groups.extend(random.sample(available, required_count))

    random.shuffle(question_groups)

    if len(question_groups) != test.total_questions:
        messages.error(request, 'The test configuration is incomplete. Please contact the administrator.')
        return redirect('domain_tests', domain_id=test.domain_id)

    with transaction.atomic():
        attempt = AssessmentAttempt.objects.create(
            user=request.user,
            domain=test.domain,
            test=test,
            total_questions=test.total_questions
        )
        responses = []
        for question in question_groups:
            responses.append(StudentResponse(
                attempt=attempt,
                question=question,
                question_text_snapshot=question.question_text,
                option_a_snapshot=question.option_a,
                option_b_snapshot=question.option_b,
                option_c_snapshot=question.option_c,
                option_d_snapshot=question.option_d,
                correct_option_snapshot=question.correct_option,
                explanation_snapshot=question.explanation,
                difficulty_level_snapshot=question.difficulty_level,
                marks_snapshot=question.marks
            ))
        StudentResponse.objects.bulk_create(responses)

    return redirect('take_test', attempt_id=attempt.attempt_id)


@student_required
def take_test(request, attempt_id):
    attempt = get_object_or_404(
        AssessmentAttempt,
        attempt_id=attempt_id,
        user=request.user
    )
    if attempt.attempt_status == 'Completed':
        return redirect('view_result', attempt_id=attempt.attempt_id)

    responses = list(attempt.responses.all().order_by('response_id'))
    for response in responses:
        response.display_selected = ''

    return render(
        request,
        'assessments/test.html',
        {'attempt': attempt, 'responses': responses}
    )


@student_required
@require_POST
def submit_test(request, attempt_id):
    with transaction.atomic():
        attempt = get_object_or_404(
            AssessmentAttempt.objects.select_for_update(),
            attempt_id=attempt_id,
            user=request.user
        )
        if attempt.attempt_status == 'Completed':
            return redirect('view_result', attempt_id=attempt.attempt_id)

        responses = list(attempt.responses.all().order_by('response_id'))
        allowed_options = {'A', 'B', 'C', 'D'}
        missing = False

        for response in responses:
            answer = request.POST.get(f'response_{response.response_id}', '')
            response.display_selected = answer
            if answer not in allowed_options:
                missing = True

        if missing:
            return render(request, 'assessments/test.html', {
                'attempt': attempt,
                'responses': responses,
                'error_message': 'Please answer every question before submitting.'
            })

        correct_count = 0
        total_marks = sum(
            (Decimal(response.marks_snapshot) for response in responses),
            Decimal('0')
        )
        score_obtained = Decimal('0')

        for response in responses:
            selected_option = request.POST[f'response_{response.response_id}']
            is_correct = selected_option == response.correct_option_snapshot
            marks_obtained = Decimal(response.marks_snapshot) if is_correct else Decimal('0')

            if is_correct:
                correct_count += 1

            response.selected_option = selected_option
            response.is_correct = is_correct
            response.marks_obtained = marks_obtained
            response.save(update_fields=[
                'selected_option', 'is_correct', 'marks_obtained'
            ])
            score_obtained += marks_obtained

        percentage = (
            (score_obtained / total_marks) * Decimal('100')
            if total_marks > 0 else Decimal('0')
        )

        attempt.correct_answers = correct_count
        attempt.wrong_answers = len(responses) - correct_count
        attempt.score_obtained = score_obtained
        attempt.score_percentage = percentage.quantize(Decimal('0.01'))
        attempt.attempt_status = 'Completed'
        attempt.submitted_at = timezone.now()
        attempt.save(update_fields=[
            'correct_answers', 'wrong_answers', 'score_obtained',
            'score_percentage', 'attempt_status', 'submitted_at'
        ])

    return redirect('view_result', attempt_id=attempt.attempt_id)


@student_required
def view_result(request, attempt_id):
    attempt = get_object_or_404(
        AssessmentAttempt,
        attempt_id=attempt_id,
        user=request.user,
        attempt_status='Completed'
    )
    responses = attempt.responses.all().order_by('response_id')
    return render(
        request,
        'assessments/result.html',
        {'attempt': attempt, 'responses': responses}
    )
