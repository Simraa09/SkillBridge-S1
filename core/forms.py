from django import forms
from django.db.models import Q
from .models import Domain, Question, Test


class DomainForm(forms.ModelForm):
    class Meta:
        model = Domain
        fields = ['domain_name', 'description']
        widgets = {
            'domain_name': forms.TextInput(attrs={'placeholder': 'Enter domain name'}),
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Describe this skill domain'}),
        }


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = [
            'domain', 'question_text', 'option_a', 'option_b',
            'option_c', 'option_d', 'correct_option',
            'explanation', 'difficulty_level', 'marks'
        ]
        widgets = {
            'question_text': forms.Textarea(attrs={'rows': 3}),
            'explanation': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        domains = Domain.objects.filter(is_active=True)
        if self.instance and self.instance.pk:
            domains = Domain.objects.filter(
                Q(is_active=True) | Q(domain_id=self.instance.domain_id)
            )
        self.fields['domain'].queryset = domains.order_by('domain_name')



class TestForm(forms.ModelForm):
    class Meta:
        model = Test
        fields = [
            'test_name', 'domain', 'total_questions',
            'easy_count', 'medium_count', 'hard_count'
        ]
        widgets = {
            'test_name': forms.TextInput(attrs={'placeholder': 'Example: Java Fundamentals'}),
            'total_questions': forms.NumberInput(attrs={'min': 1}),
            'easy_count': forms.NumberInput(attrs={'min': 0}),
            'medium_count': forms.NumberInput(attrs={'min': 0}),
            'hard_count': forms.NumberInput(attrs={'min': 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        domains = Domain.objects.filter(is_active=True)
        if self.instance and self.instance.pk:
            domains = Domain.objects.filter(
                Q(is_active=True) | Q(domain_id=self.instance.domain_id)
            )
        self.fields['domain'].queryset = domains.order_by('domain_name')

    def clean(self):
        cleaned = super().clean()
        domain = cleaned.get('domain')
        total = cleaned.get('total_questions')
        easy = cleaned.get('easy_count') or 0
        medium = cleaned.get('medium_count') or 0
        hard = cleaned.get('hard_count') or 0

        if total is None or domain is None:
            return cleaned

        if total <= 0:
            self.add_error('total_questions', 'Total questions must be greater than zero.')

        if easy + medium + hard != total:
            self.add_error(
                'total_questions',
                'Easy, Medium and Hard counts must add up to the total questions.'
            )

        counts = {'Easy': easy, 'Medium': medium, 'Hard': hard}
        for difficulty, required in counts.items():
            if required:
                available = Question.objects.filter(
                    domain=domain,
                    difficulty_level=difficulty,
                    is_active=True
                ).count()
                if required > available:
                    self.add_error(
                        f'{difficulty.lower()}_count',
                        f'Only {available} active {difficulty} questions are available in this domain.'
                    )

        return cleaned
