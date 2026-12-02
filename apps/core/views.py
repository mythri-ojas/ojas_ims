from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.core.dashboard import build_dashboard_context


@login_required
def dashboard(request):
    context = build_dashboard_context(user=request.user)
    return render(request, "core/dashboard.html", context)
