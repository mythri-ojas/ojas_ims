from django.urls import path

from .views import collect_payment

urlpatterns = [
    path(
        "admissions/<int:admission_pk>/collect/",
        collect_payment,
        name="collect_payment",
    ),
]
