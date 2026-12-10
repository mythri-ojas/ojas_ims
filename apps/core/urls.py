from django.urls import path

from . import views
from .health import health_live
from .centre_membership_views import (
    centre_membership_assign,
    centre_membership_reactivate,
    centre_membership_revoke,
    centre_membership_set_default,
    centre_select,
)
from .centre_views import (
    centre_create,
    centre_deactivate,
    centre_detail,
    centre_list,
    centre_reactivate,
    centre_update,
)

urlpatterns = [
    path("health/live/", health_live, name="health_live"),
    path("", views.dashboard, name="dashboard"),
    path("centres/", centre_list, name="centre_list"),
    path("centres/create/", centre_create, name="centre_create"),
    path("centres/select/", centre_select, name="centre_select"),
    path("centres/<int:pk>/", centre_detail, name="centre_detail"),
    path("centres/<int:pk>/edit/", centre_update, name="centre_update"),
    path("centres/<int:pk>/deactivate/", centre_deactivate, name="centre_deactivate"),
    path("centres/<int:pk>/reactivate/", centre_reactivate, name="centre_reactivate"),
    path(
        "centres/<int:pk>/memberships/assign/",
        centre_membership_assign,
        name="centre_membership_assign",
    ),
    path(
        "centres/memberships/<int:pk>/revoke/",
        centre_membership_revoke,
        name="centre_membership_revoke",
    ),
    path(
        "centres/memberships/<int:pk>/reactivate/",
        centre_membership_reactivate,
        name="centre_membership_reactivate",
    ),
    path(
        "centres/memberships/<int:pk>/set-default/",
        centre_membership_set_default,
        name="centre_membership_set_default",
    ),
]
