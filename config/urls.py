"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include

from apps.accounts.views import OjasLoginView
from apps.core import error_views

handler400 = "apps.core.error_views.bad_request"
handler403 = "apps.core.error_views.permission_denied"
handler404 = "apps.core.error_views.page_not_found"
handler500 = "apps.core.error_views.server_error"

urlpatterns = [
    path('admin/', admin.site.urls),
    # Custom login must be registered before django.contrib.auth.urls.
    path("accounts/login/", OjasLoginView.as_view(), name="login"),
    path(
        "accounts/",
        include("django.contrib.auth.urls"),
    ),
    path(
        "",
        include("apps.core.urls"),
    ),
    path(
        "enquiries/",
        include("apps.enquiries.urls"),
    ),
    path(
        "courses/",
        include("apps.courses.urls"),
    ),
    path(
        "faculty/",
        include("apps.faculty.urls"),
    ),
    path(
        "batches/",
        include("apps.batches.urls"),
    ),
    path(
        "admissions/",
        include("apps.admissions.urls"),
    ),
    path(
        "finance/",
        include("apps.finance.urls"),
    ),
]
