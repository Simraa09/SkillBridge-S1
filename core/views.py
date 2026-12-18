from django.shortcuts import render
from django.contrib.auth.decorators import login_required

from .models import Domain


@login_required
def skill_selection(request):

    domains = Domain.objects.filter(
        domain_name__in=['Java', 'SQL']
    ).order_by('domain_name')

    return render(
        request,
        'core/skill_selection.html',
        {'domains': domains}
    )