
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import render, redirect

from .forms import StudentRegistrationForm


class UserLoginView(LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True


class UserLogoutView(LogoutView):
    pass


def register(request):

    if request.user.is_authenticated:
        return redirect('skill_selection')

    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST)

        if form.is_valid():

            user = form.save()

            # Automatically log in the newly registered student.
            login(
                request,
                user,
                backend='django.contrib.auth.backends.ModelBackend'
            )

            messages.success(
                request,
                'Welcome to SkillBridge! Your account has been created.'
            )

            return redirect('skill_selection')

    else:
        form = StudentRegistrationForm()

    return render(
        request,
        'accounts/register.html',
        {'form': form}
    )
