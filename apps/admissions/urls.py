from django.urls import path

from .views import (
    admission_cancel,
    admission_create,
    admission_detail,
    admission_list,
    admission_update,
)

urlpatterns = [
    path("", admission_list, name="admission_list"),
    path("new/", admission_create, name="admission_create"),
    path("<int:pk>/", admission_detail, name="admission_detail"),
    path("<int:pk>/edit/", admission_update, name="admission_update"),
    path("<int:pk>/cancel/", admission_cancel, name="admission_cancel"),
]
