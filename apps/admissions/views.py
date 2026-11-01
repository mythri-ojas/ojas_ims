from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def admission_list(request):
    return render(
        request,
        "admissions/admission_list.html",
        {"page_title": "Admissions"},
    )