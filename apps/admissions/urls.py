from django.urls import path
from .views import admission_list

urlpatterns = [
    path("", admission_list, name="admission_list"),
]