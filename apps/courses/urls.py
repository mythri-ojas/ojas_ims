from django.urls import path

from .views import course_create, course_list, course_toggle_active, course_update

urlpatterns = [
    path("", course_list, name="course_list"),
    path("new/", course_create, name="course_create"),
    path("<int:pk>/edit/", course_update, name="course_update"),
    path("<int:pk>/toggle-active/", course_toggle_active, name="course_toggle_active"),
]
