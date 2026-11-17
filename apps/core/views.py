from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.enquiries.models import Enquiry


@login_required
def dashboard(request):
    overdue_follow_ups = Enquiry.objects.overdue_follow_ups()[:10]
    context = {
        "page_title": "Dashboard",
        "total_enquiries": Enquiry.objects.count(),
        "overdue_follow_ups_count": Enquiry.objects.overdue_follow_ups().count(),
        "overdue_follow_ups": overdue_follow_ups,
        # Placeholders until Admissions / Finance modules are built.
        "total_admissions": 0,
        "todays_collection": 0,
    }
    return render(request, "core/dashboard.html", context)
