from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

from core.models import Domain


@login_required
@require_POST
def start_test(request):

    domain_id = request.POST.get('domain_id')

    domain = get_object_or_404(
        Domain,
        pk=domain_id,
        domain_name__in=['Java', 'SQL']
    )

    return render(
        request,
        'assessments/test_placeholder.html',
        {'domain': domain}
    )