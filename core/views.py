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
        is_active=True,
        tests__is_active=True,
        tests__is_visible=True
    ).annotate(
        available_test_count=Count(
            'tests',
            filter=Q(tests__is_active=True, tests__is_visible=True)
        )
    ).distinct().order_by('domain_name')
    return render(request, 'core/skill_selection.html', {'domains': domains})

@student_required
def my_attempts(request):
    attempts = AssessmentAttempt.objects.filter(
        user=request.user
    ).select_related(
        'domain', 'test'
    ).order_by('-started_at')

    return render(
        request,
        'core/my_attempts.html',
        {'attempts': attempts}
    )

@student_required
def domain_tests(request, domain_id):
    domain = get_object_or_404(Domain, domain_id=domain_id, is_active=True)
    tests = domain.tests.filter(is_active=True, is_visible=True).order_by('test_name')
    return render(
        request,
        'core/domain_tests.html',
        {'domain': domain, 'tests': tests}
    )

# -------------------- DOMAIN MANAGEMENT --------------------

@admin_required
def domain_list(request):
    domains = Domain.objects.annotate(
        question_count=Count('questions', distinct=True),
        active_question_count=Count('questions', filter=Q(questions__is_active=True), distinct=True),
        easy_question_count=Count('questions', filter=Q(questions__is_active=True, questions__difficulty_level='Easy'), distinct=True),
        medium_question_count=Count('questions', filter=Q(questions__is_active=True, questions__difficulty_level='Medium'), distinct=True),
        hard_question_count=Count('questions', filter=Q(questions__is_active=True, questions__difficulty_level='Hard'), distinct=True),
        test_count=Count('tests', distinct=True)
    ).order_by('domain_name')

    return render(
        request,
        'core/domain_list.html',
        {'domains': domains}
    )

@admin_required
def domain_create(request):
    form = DomainForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Domain added successfully.')
        return redirect('domain_list')
    return render(request, 'core/domain_form.html', {'form': form, 'page_title': 'Add Domain'})

@admin_required
def domain_edit(request, domain_id):
    domain = get_object_or_404(Domain, domain_id=domain_id)
    form = DomainForm(request.POST or None, instance=domain)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Domain updated successfully.')
        return redirect('domain_list')
    return render(
        request, 'core/domain_form.html',
        {'form': form, 'page_title': 'Edit Domain', 'domain': domain}
    )

@admin_required
@require_POST
def domain_toggle_status(request, domain_id):
    domain = get_object_or_404(Domain, domain_id=domain_id)
    domain.is_active = not domain.is_active
    domain.save(update_fields=['is_active'])
    messages.success(
        request,
        f'{domain.domain_name} is now {"active" if domain.is_active else "inactive"}.'
    )
    return redirect('domain_list')

# -------------------- QUESTION MANAGEMENT --------------------

@admin_required
def question_list(request):
    questions = Question.objects.select_related('domain').all()
    search = request.GET.get('q', '').strip()
    domain_id = request.GET.get('domain', '')
    status = request.GET.get('status', '')

    if search:
        questions = questions.filter(
            Q(question_text__icontains=search) |
            Q(domain__domain_name__icontains=search)
        )
    if domain_id:
        questions = questions.filter(domain_id=domain_id)
    if status == 'active':
        questions = questions.filter(is_active=True)
    elif status == 'inactive':
        questions = questions.filter(is_active=False)

    questions = questions.order_by('domain__domain_name', 'question_id')
    return render(request, 'core/question_list.html', {
        'questions': questions,
        'domains': Domain.objects.all().order_by('domain_name'),
        'search': search,
        'selected_domain': domain_id,
        'selected_status': status,
    })

@admin_required
def question_create(request):
    form = QuestionForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Question added successfully.')
        return redirect('question_list')
    return render(request, 'core/question_form.html', {'form': form, 'page_title': 'Add Question'})

@admin_required
def question_edit(request, question_id):
    question = get_object_or_404(Question, question_id=question_id)
    form = QuestionForm(request.POST or None, instance=question)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Question updated successfully.')
        return redirect('question_list')
    return render(
        request, 'core/question_form.html',
        {'form': form, 'page_title': 'Edit Question', 'question': question}
    )

@admin_required
@require_POST
def question_toggle_status(request, question_id):
    question = get_object_or_404(Question, question_id=question_id)
    question.is_active = not question.is_active
    question.save(update_fields=['is_active'])
    messages.success(
        request,
        f'Question #{question.question_id} is now {"active" if question.is_active else "inactive"}.'
    )
    return redirect('question_list')

@admin_required
@require_POST
def question_bulk_upload(request):
    uploaded_file = request.FILES.get('questions_file')

    if not uploaded_file:
        messages.error(request, 'Please choose a CSV file to upload.')
        return redirect('question_list')

    if not uploaded_file.name.lower().endswith('.csv'):
        messages.error(request, 'Only CSV files are supported.')
        return redirect('question_list')

    if uploaded_file.size > 5 * 1024 * 1024:
        messages.error(request, 'The CSV file must be 5 MB or smaller.')
        return redirect('question_list')

    try:
        decoded_file = uploaded_file.read().decode('utf-8-sig')
        reader = csv.DictReader(io.StringIO(decoded_file))
    except (UnicodeDecodeError, csv.Error):
        messages.error(request, 'The file could not be read. Please save it as a UTF-8 CSV file.')
        return redirect('question_list')

    required_columns = {
        'domain', 'question_text', 'option_a', 'option_b', 'option_c',
        'option_d', 'correct_option', 'explanation', 'difficulty_level', 'marks'
    }

    headers = {str(header).strip() for header in (reader.fieldnames or [])}
    missing_columns = required_columns - headers

    if missing_columns:
        messages.error(
            request,
            'CSV is missing required columns: ' + ', '.join(sorted(missing_columns))
        )
        return redirect('question_list')

    domain_lookup = {
        domain.domain_name.strip().lower(): domain
        for domain in Domain.objects.all()
    }

    valid_difficulties = {'Easy', 'Medium', 'Hard'}
    valid_options = {'A', 'B', 'C', 'D'}
    questions_to_create = []
    errors = []
    skipped_duplicates = 0
    seen_in_file = set()

    for row_number, row in enumerate(reader, start=2):
        row = {str(key).strip(): (value or '').strip() for key, value in row.items() if key}
        if not any(row.values()):
            continue

        domain_name = row.get('domain', '').strip()
        domain = domain_lookup.get(domain_name.lower())
        question_text = row.get('question_text', '').strip()
        difficulty = row.get('difficulty_level', '').strip().title()
        correct_option = row.get('correct_option', '').strip().upper()

        row_errors = []
        if not domain:
            row_errors.append(f"unknown domain '{domain_name}'")
        if not question_text:
            row_errors.append('question text is blank')
        for column in ['option_a', 'option_b', 'option_c', 'option_d']:
            if not row.get(column, '').strip():
                row_errors.append(f'{column} is blank')
        if correct_option not in valid_options:
            row_errors.append('correct_option must be A, B, C or D')
        if difficulty not in valid_difficulties:
            row_errors.append('difficulty_level must be Easy, Medium or Hard')

        try:
            marks = int(row.get('marks', '1') or '1')
            if marks < 0:
                raise ValueError
        except ValueError:
            marks = 1
            row_errors.append('marks must be a non-negative whole number')

        if row_errors:
            errors.append(f"Row {row_number}: " + '; '.join(row_errors))
            continue

        duplicate_key = (domain.pk, question_text.casefold())

        if duplicate_key in seen_in_file or Question.objects.filter(
            domain=domain, question_text__iexact=question_text
        ).exists():
            skipped_duplicates += 1
            continue
        seen_in_file.add(duplicate_key)

        questions_to_create.append(Question(
            domain=domain,
            question_text=question_text,
            option_a=row['option_a'],
            option_b=row['option_b'],
            option_c=row['option_c'],
            option_d=row['option_d'],
            correct_option=correct_option,
            explanation=row.get('explanation', ''),
            difficulty_level=difficulty,
            marks=marks,
            is_active=row.get('is_active', 'TRUE').strip().upper() not in {'FALSE', '0', 'NO', 'INACTIVE'},
        ))

    created_count = 0
    try:
        if questions_to_create:
            with transaction.atomic():
                Question.objects.bulk_create(questions_to_create)
            created_count = len(questions_to_create)
    except IntegrityError:
        messages.error(request, 'The upload could not be completed because of a database constraint. No questions were imported.')
        return redirect('question_list')

    if created_count:
        messages.success(request, f'Successfully imported {created_count} question(s).')
    if skipped_duplicates:
        messages.warning(request, f'Skipped {skipped_duplicates} duplicate question(s).')
    if errors:
        preview = ' | '.join(errors[:5])
        extra = f' (and {len(errors) - 5} more)' if len(errors) > 5 else ''
        messages.error(request, f'{len(errors)} row(s) need correction: {preview}{extra}')
    if not created_count and not errors and not skipped_duplicates:
        messages.warning(request, 'The CSV did not contain any question rows to import.')

    return redirect('question_list')

@admin_required
def question_bank_counts(request):
    domain_id = request.GET.get('domain_id')

    if not domain_id:
        return JsonResponse({'error': 'Select a domain first.'}, status=400)

    domain = get_object_or_404(Domain, domain_id=domain_id)
    active_questions = Question.objects.filter(domain=domain, is_active=True)
    return JsonResponse({
        'domain': domain.domain_name,
        'total': active_questions.count(),
        'easy': active_questions.filter(difficulty_level='Easy').count(),
        'medium': active_questions.filter(difficulty_level='Medium').count(),
        'hard': active_questions.filter(difficulty_level='Hard').count(),
    })

@admin_required
@require_POST
def question_delete(request, question_id):
    question = get_object_or_404(Question, question_id=question_id)

    if question.student_responses.exists():
        question.is_active = False
        question.save(update_fields=['is_active'])
        messages.warning(
            request,
            'This question is part of assessment history, so it was deactivated instead of deleted.'
        )
    else:
        question.delete()
        messages.success(request, 'Question deleted successfully.')

    return redirect('question_list')

# -------------------- TEST MANAGEMENT --------------------

@admin_required
def test_list(request):
    tests = Test.objects.select_related('domain').annotate(
        active_question_count=Count(
            'domain__questions',
            filter=Q(domain__questions__is_active=True)
        )
    ).order_by('domain__domain_name', 'test_name')
    return render(request, 'core/test_list.html', {'tests': tests})

@admin_required
def test_create(request):
    form = TestForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        test = form.save(commit=False)
        test.is_active = False
        test.is_visible = False
        test.save()
        messages.success(request, 'Test created. Activate and make it visible when ready.')
        return redirect('test_list')
    return render(request, 'core/test_form.html', {'form': form, 'page_title': 'Create Test'})

@admin_required
def test_edit(request, test_id):
    test = get_object_or_404(Test, test_id=test_id)
    form = TestForm(request.POST or None, instance=test)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Test configuration updated.')
        return redirect('test_list')
    return render(
        request, 'core/test_form.html',
        {'form': form, 'page_title': 'Edit Test', 'test': test}
    )

def test_has_enough_questions(test):
    if not test.domain.is_active:
        return False, 'The domain is inactive. Activate the domain before activating this test.'

    required = {
        'Easy': test.easy_count,
        'Medium': test.medium_count,
        'Hard': test.hard_count,
    }

    for difficulty, amount in required.items():
        available = Question.objects.filter(
            domain=test.domain,
            difficulty_level=difficulty,
            is_active=True
        ).count()

        if amount > available:
            return False, f'This test requires {amount} active {difficulty} questions, but only {available} are available.'
        
    if test.total_questions <= 0 or sum(required.values()) != test.total_questions:
        return False, 'The test question distribution is invalid.'
    
    return True, ''

@admin_required
@require_POST
def test_toggle_active(request, test_id):
    test = get_object_or_404(Test, test_id=test_id)
    if test.is_active:
        test.is_active = False
        test.save(update_fields=['is_active'])
        messages.success(request, 'Test deactivated.')
    else:
        valid, error = test_has_enough_questions(test)
        if not valid:
            messages.error(request, error)
        else:
            test.is_active = True
            test.save(update_fields=['is_active'])
            messages.success(request, 'Test activated successfully.')
    return redirect('test_list')

@admin_required
@require_POST
def test_toggle_visibility(request, test_id):
    test = get_object_or_404(Test, test_id=test_id)
    if not test.is_visible:
        if not test.is_active:
            messages.error(request, 'Activate the test before making it visible to students.')
        else:
            valid, error = test_has_enough_questions(test)
            if not valid:
                messages.error(request, error)
            else:
                test.is_visible = True
                test.save(update_fields=['is_visible'])
                messages.success(request, 'Test is now visible to students.')
    else:
        test.is_visible = False
        test.save(update_fields=['is_visible'])
        messages.success(request, 'Test is now hidden from students.')
    return redirect('test_list')

# -------------------- STUDENT AND ATTEMPT MANAGEMENT --------------------

@admin_required
def student_list(request):
    User = get_user_model()
    students = User.objects.filter(
        is_staff=False, is_superuser=False
    ).order_by('first_name', 'last_name', 'username')

    search = request.GET.get('q', '').strip()

    if search:
        students = students.filter(
            Q(username__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search)
        )
    return render(request, 'core/student_list.html', {'students': students, 'search': search})

@admin_required
def attempt_list(request):
    attempts = AssessmentAttempt.objects.select_related(
        'user', 'domain', 'test'
    ).order_by('-started_at')

    status = request.GET.get('status', '')

    if status in ['Completed', 'In Progress']:
        attempts = attempts.filter(attempt_status=status)
    return render(request, 'core/attempt_list.html', {'attempts': attempts, 'selected_status': status})

@admin_required
def attempt_detail(request, attempt_id):
    attempt = get_object_or_404(
        AssessmentAttempt.objects.select_related('user', 'domain', 'test'),
        attempt_id=attempt_id
    )
    responses = attempt.responses.all().order_by('response_id')
    return render(
        request, 'core/attempt_detail.html',
        {'attempt': attempt, 'responses': responses}
    )