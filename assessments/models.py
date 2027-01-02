
from django.db import models
from django.conf import settings
from core.models import Domain, Question, Test


class AssessmentAttempt(models.Model):

    STATUS_CHOICES = [
        ('In Progress', 'In Progress'),
        ('Completed', 'Completed'),
    ]

    attempt_id = models.AutoField(primary_key=True)

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='assessment_attempts'
    )

    domain = models.ForeignKey(
        Domain,
        on_delete=models.PROTECT,
        related_name='assessment_attempts'
    )

    # Nullable to preserve assessment attempts created before
    # the introduction of the Test model.
    test = models.ForeignKey(
        Test,
        on_delete=models.PROTECT,
        related_name='assessment_attempts',
        null=True,
        blank=True
    )

    total_questions = models.PositiveIntegerField(default=10)

    correct_answers = models.PositiveIntegerField(default=0)

    wrong_answers = models.PositiveIntegerField(default=0)

    score_obtained = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        default=0
    )

    score_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )

    started_at = models.DateTimeField(auto_now_add=True)

    submitted_at = models.DateTimeField(
        null=True,
        blank=True
    )

    attempt_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='In Progress'
    )

    def __str__(self):
        return f"Attempt {self.attempt_id} - {self.user.username}"


class StudentResponse(models.Model):

    OPTION_CHOICES = [
        ('A', 'A'),
        ('B', 'B'),
        ('C', 'C'),
        ('D', 'D'),
    ]

    response_id = models.AutoField(primary_key=True)

    attempt = models.ForeignKey(
        AssessmentAttempt,
        on_delete=models.CASCADE,
        related_name='responses'
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.PROTECT,
        related_name='student_responses'
    )

    # Snapshot of the question at the time of the assessment
    question_text_snapshot = models.TextField()

    option_a_snapshot = models.CharField(max_length=500)

    option_b_snapshot = models.CharField(max_length=500)

    option_c_snapshot = models.CharField(max_length=500)

    option_d_snapshot = models.CharField(max_length=500)

    correct_option_snapshot = models.CharField(
        max_length=1,
        choices=OPTION_CHOICES
    )

    explanation_snapshot = models.TextField(
        blank=True,
        null=True
    )

    difficulty_level_snapshot = models.CharField(max_length=10)

    marks_snapshot = models.PositiveIntegerField(default=1)

    # Student's submitted answer
    selected_option = models.CharField(
        max_length=1,
        choices=OPTION_CHOICES,
        null=True,
        blank=True
    )

    is_correct = models.BooleanField(
        null=True,
        blank=True
    )

    marks_obtained = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['attempt', 'question'],
                name='unique_question_per_attempt'
            )
        ]

    def __str__(self):
        return f"Response {self.response_id} - Attempt {self.attempt.attempt_id}"
