from django.shortcuts import render
from django.contrib.auth.decorators import login_required


@login_required
def skill_selection(request):
    return render(request, 'core/skill_selection.html')