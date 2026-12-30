from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.urls import reverse

from .forms import StudentRegistrationForm


class UserLoginView(LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = True

    def get_success_url(self):
        if self.request.user.is_staff or self.request.user.is_superuser:
            return reverse('admin_dashboard')
        return reverse('skill_selection')


class UserLogoutView(LogoutView):
    pass


def register(request):
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect('admin_dashboard')
        return redirect('skill_selection')

    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(
                request,
                user,
                backend='django.contrib.auth.backends.ModelBackend'
            )
            messages.success(request, 'Welcome to SkillBridge! Your account has been created.')
            return redirect('skill_selection')
    else:
        form = StudentRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})
