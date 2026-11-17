from django.urls import path

from .views import (
    enquiry_create,
    enquiry_detail,
    enquiry_followup_create,
    enquiry_list,
    enquiry_update,
)

urlpatterns = [
    path("", enquiry_list, name="enquiry_list"),
    path("new/", enquiry_create, name="enquiry_create"),
    path("<int:pk>/", enquiry_detail, name="enquiry_detail"),
    path("<int:pk>/edit/", enquiry_update, name="enquiry_update"),
    path("<int:pk>/follow-ups/new/", enquiry_followup_create, name="enquiry_followup_create"),
]
