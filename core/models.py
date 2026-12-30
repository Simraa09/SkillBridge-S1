
from django.db import models
from django.core.exceptions import ValidationError


class Domain(models.Model):

    domain_id = models.AutoField(primary_key=True)

    domain_name = models.CharField(
        max_length=100,
        unique=True
    )

    description = models.TextField(
        blank=True,
        null=True
    )

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.domain_name


class Question(models.Model):

    DIFFICULTY_CHOICES = [
        ('Easy', 'Easy'),
        ('Medium', 'Medium'),
        ('Hard', 'Hard'),
    ]

    OPTION_CHOICES = [
        ('A', 'A'),
        ('B', 'B'),
        ('C', 'C'),
        ('D', 'D'),
    ]

    question_id = models.AutoField(primary_key=True)

    domain = models.ForeignKey(
        Domain,
        on_delete=models.PROTECT,
        related_name='questions'
    )

    question_text = models.TextField()

    option_a = models.CharField(max_length=500)
    option_b = models.CharField(max_length=500)
    option_c = models.CharField(max_length=500)
    option_d = models.CharField(max_length=500)

    correct_option = models.CharField(
        max_length=1,
        choices=OPTION_CHOICES
    )

    explanation = models.TextField(
        blank=True,
        null=True
    )

    difficulty_level = models.CharField(
        max_length=10,
        choices=DIFFICULTY_CHOICES
    )

    marks = models.PositiveIntegerField(default=1)

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.domain.domain_name} - Question {self.question_id}"


class Test(models.Model):

    test_id = models.AutoField(primary_key=True)

    test_name = models.CharField(max_length=150)

    domain = models.ForeignKey(
        Domain,
        on_delete=models.PROTECT,
        related_name='tests'
    )

    total_questions = models.PositiveIntegerField()

    easy_count = models.PositiveIntegerField(default=0)

    medium_count = models.PositiveIntegerField(default=0)

    hard_count = models.PositiveIntegerField(default=0)

    is_active = models.BooleanField(default=False)

    is_visible = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):

        super().clean()

        total_questions = self.total_questions or 0
        easy_count = self.easy_count or 0
        medium_count = self.medium_count or 0
        hard_count = self.hard_count or 0

        difficulty_total = easy_count + medium_count + hard_count
        errors = {}

        if total_questions <= 0:
            errors['total_questions'] = (
                'Total questions must be greater than zero.'
            )

        if difficulty_total != total_questions:
            errors['total_questions'] = (
                'Easy, Medium and Hard question counts must '
                'add up to the total number of questions.'
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.test_name} - {self.domain.domain_name}"
