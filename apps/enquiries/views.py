from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def enquiry_list(request):
    return render(
        request,
        "enquiries/enquiry_list.html",
        {"page_title": "Enquiries"},
    )