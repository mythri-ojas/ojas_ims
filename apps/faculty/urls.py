from django.urls import path

from .views import faculty_create, faculty_list, faculty_toggle_active, faculty_update

urlpatterns = [
    path("", faculty_list, name="faculty_list"),
    path("new/", faculty_create, name="faculty_create"),
    path("<int:pk>/edit/", faculty_update, name="faculty_update"),
    path("<int:pk>/toggle-active/", faculty_toggle_active, name="faculty_toggle_active"),
]
