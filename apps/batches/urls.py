from django.urls import path

from .views import (
    batch_cancel,
    batch_create,
    batch_eligible_faculty,
    batch_list,
    batch_mark_completed,
    batch_mark_ongoing,
    batch_update,
)

urlpatterns = [
    path("", batch_list, name="batch_list"),
    path("new/", batch_create, name="batch_create"),
    path("eligible-faculty/", batch_eligible_faculty, name="batch_eligible_faculty"),
    path("<int:pk>/edit/", batch_update, name="batch_update"),
    path("<int:pk>/mark-ongoing/", batch_mark_ongoing, name="batch_mark_ongoing"),
    path("<int:pk>/mark-completed/", batch_mark_completed, name="batch_mark_completed"),
    path("<int:pk>/cancel/", batch_cancel, name="batch_cancel"),
]
