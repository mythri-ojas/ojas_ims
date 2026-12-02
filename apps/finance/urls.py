from django.urls import path

from .views import (
    collect_payment,
    fee_change_request_approve,
    fee_change_request_create,
    fee_change_request_detail,
    fee_change_request_list,
    fee_change_request_reject,
    reverse_payment_view,
)

urlpatterns = [
    path(
        "admissions/<int:admission_pk>/collect/",
        collect_payment,
        name="collect_payment",
    ),
    path(
        "payments/<int:pk>/reverse/",
        reverse_payment_view,
        name="reverse_payment",
    ),
    path(
        "fee-change-requests/",
        fee_change_request_list,
        name="fee_change_request_list",
    ),
    path(
        "admissions/<int:admission_pk>/fee-change/request/",
        fee_change_request_create,
        name="fee_change_request_create",
    ),
    path(
        "fee-change-requests/<int:pk>/",
        fee_change_request_detail,
        name="fee_change_request_detail",
    ),
    path(
        "fee-change-requests/<int:pk>/approve/",
        fee_change_request_approve,
        name="fee_change_request_approve",
    ),
    path(
        "fee-change-requests/<int:pk>/reject/",
        fee_change_request_reject,
        name="fee_change_request_reject",
    ),
]
