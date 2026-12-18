
import random
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import Domain, Question
from .models import AssessmentAttempt, StudentResponse


@login_required
@require_POST
def start_test(request):

    domain_id = request.POST.get('domain_id')

    domain = get_object_or_404(
        Domain,
        pk=domain_id,
        domain_name__in=['Java', 'SQL']
    )

    # Get all active questions belonging to the selected domain.
    available_questions = list(
        Question.objects.filter(
            domain=domain,
            is_active=True
        )
    )

    # A test requires at least 10 active questions.
    if len(available_questions) < 10:
        messages.error(
            request,
            f'{domain.domain_name} does not have enough active questions. '
            'At least 10 questions are required.'
        )
        return redirect('skill_selection')

    # Select 10 different questions randomly.
    selected_questions = random.sample(available_questions, 10)

    with transaction.atomic():

        # Create an assessment attempt for the logged-in student.
        attempt = AssessmentAttempt.objects.create(
            user=request.user,
            domain=domain,
            total_questions=10
        )

        # Save a snapshot of each selected question.
        responses = []

        for question in selected_questions:

            responses.append(
                StudentResponse(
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
                )
            )

        StudentResponse.objects.bulk_create(responses)

    return redirect('take_test', attempt_id=attempt.attempt_id)


@login_required
def take_test(request, attempt_id):

    # Students can access only their own assessment attempts.
    attempt = get_object_or_404(
        AssessmentAttempt,
        attempt_id=attempt_id,
        user=request.user
    )

    # Do not allow a completed test to be attempted again.
    if attempt.attempt_status == 'Completed':
        return redirect('view_result', attempt_id=attempt.attempt_id)

    responses = list(
        attempt.responses.all().order_by('response_id')
    )

    selected_answers = {}

    for response in responses:
        selected_answers[response.response_id] = (
            request.POST.get(f'response_{response.response_id}', '')
            if request.method == 'POST'
            else ''
        )
        response.display_selected = selected_answers[response.response_id]

    return render(
        request,
        'assessments/test.html',
        {
            'attempt': attempt,
            'responses': responses,
            'selected_answers': selected_answers
        }
    )


@login_required
@require_POST
def submit_test(request, attempt_id):

    attempt = get_object_or_404(
        AssessmentAttempt,
        attempt_id=attempt_id,
        user=request.user
    )

    # Prevent a second submission.
    if attempt.attempt_status == 'Completed':
        return redirect('view_result', attempt_id=attempt.attempt_id)

    responses = list(
        attempt.responses.all().order_by('response_id')
    )

    allowed_options = ['A', 'B', 'C', 'D']
    all_answers_valid = True

    # Check that every question has a valid answer.
    for response in responses:

        answer = request.POST.get(
            f'response_{response.response_id}',
            ''
        )

        response.display_selected = answer

        if answer not in allowed_options:
            all_answers_valid = False

    # If even one answer is missing or invalid, show the test again.
    if not all_answers_valid:

        return render(
            request,
            'assessments/test.html',
            {
                'attempt': attempt,
                'responses': responses,
                'error_message': 'Please answer all 10 questions before submitting.',
            }
        )

    correct_count = 0
    total_marks = sum(
        (Decimal(response.marks_snapshot) for response in responses),
        Decimal('0')
    )

    score_obtained = Decimal('0')

    with transaction.atomic():

        for response in responses:

            selected_option = request.POST.get(
                f'response_{response.response_id}'
            )

            is_correct = (
                selected_option == response.correct_option_snapshot
            )

            if is_correct:
                correct_count += 1
                marks_obtained = Decimal(response.marks_snapshot)
            else:
                marks_obtained = Decimal('0')

            response.selected_option = selected_option
            response.is_correct = is_correct
            response.marks_obtained = marks_obtained

            response.save()

            score_obtained += marks_obtained

        wrong_count = len(responses) - correct_count

        if total_marks > 0:
            percentage = (
                score_obtained / total_marks
            ) * Decimal('100')
        else:
            percentage = Decimal('0')

        # Update the assessment attempt with the final result.
        attempt.correct_answers = correct_count
        attempt.wrong_answers = wrong_count
        attempt.score_obtained = score_obtained
        attempt.score_percentage = percentage.quantize(
            Decimal('0.01')
        )
        attempt.attempt_status = 'Completed'
        attempt.submitted_at = timezone.now()

        attempt.save()

    return redirect('view_result', attempt_id=attempt.attempt_id)


@login_required
def view_result(request, attempt_id):

    attempt = get_object_or_404(
        AssessmentAttempt,
        attempt_id=attempt_id,
        user=request.user
    )

    # A result is available only after submission.
    if attempt.attempt_status != 'Completed':
        return redirect('take_test', attempt_id=attempt.attempt_id)

    return render(
        request,
        'assessments/result.html',
        {'attempt': attempt}
    )
