
import re

from django import forms
from django.contrib.auth.models import User


class StudentRegistrationForm(forms.ModelForm):

    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={'placeholder': 'Enter password'}
        )
    )

    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(
            attrs={'placeholder': 'Confirm password'}
        )
    )

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'username')

        widgets = {
            'first_name': forms.TextInput(
                attrs={'placeholder': 'Enter first name'}
            ),
            'last_name': forms.TextInput(
                attrs={'placeholder': 'Enter last name'}
            ),
            'email': forms.EmailInput(
                attrs={'placeholder': 'Enter email address'}
            ),
            'username': forms.TextInput(
                attrs={'placeholder': 'Choose a username'}
            ),
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )

        return email

    def clean_password1(self):
        password = self.cleaned_data.get('password1', '')

        if len(password) < 8:
            raise forms.ValidationError(
                "Password must contain at least 8 characters."
            )

        if not re.search(r'[A-Z]', password):
            raise forms.ValidationError(
                "Password must contain at least one uppercase letter."
            )

        if not re.search(r'[a-z]', password):
            raise forms.ValidationError(
                "Password must contain at least one lowercase letter."
            )

        if not re.search(r'[0-9]', password):
            raise forms.ValidationError(
                "Password must contain at least one number."
            )

        if not re.search(r'[^A-Za-z0-9\s]', password):
            raise forms.ValidationError(
                "Password must contain at least one special character."
            )

        return password

    def clean(self):
        cleaned_data = super().clean()

        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')

        if password1 and password2 and password1 != password2:
            self.add_error('password2', "Passwords do not match.")

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)

        # Store the password using Django's secure password hashing.
        user.set_password(self.cleaned_data['password1'])

        # Registration always creates a normal student account.
        user.is_staff = False
        user.is_superuser = False
        user.is_active = True

        if commit:
            user.save()

        return user
