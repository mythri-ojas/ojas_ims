from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.core.dashboard import build_dashboard_context
from common.permissions import can_access_operations_dashboard, role_required


@login_required
@role_required(
    can_access_operations_dashboard,
    message="You do not have permission to view the operations dashboard.",
)
def dashboard(request):
    context = build_dashboard_context(
        user=request.user,
        uf_period=request.GET.get("uf_period"),
        uf_start=request.GET.get("uf_start"),
        uf_end=request.GET.get("uf_end"),
        uf_centre=request.GET.get("uf_centre"),
    )
    return render(request, "core/dashboard.html", context)
