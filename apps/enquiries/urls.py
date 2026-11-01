from django.urls import path
from .views import enquiry_list

urlpatterns = [
    path("", enquiry_list, name="enquiry_list"),
]