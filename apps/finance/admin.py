from django.contrib import admin

from .models import FeeChangeRequest, Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "payment_number",
        "admission",
        "batch_at_payment",
        "amount",
        "payment_date",
        "mode",
        "status",
        "collected_by",
        "reversed_by",
        "reversed_at",
        "created_at",
    )
    list_filter = ("status", "mode", "payment_date")
    search_fields = (
        "payment_number",
        "external_reference",
        "admission__admission_number",
        "admission__student_name",
        "batch_at_payment__batch_number",
        "reversal_reason",
    )
    readonly_fields = (
        "payment_number",
        "admission",
        "batch_at_payment",
        "amount",
        "payment_date",
        "mode",
        "external_reference",
        "status",
        "remarks",
        "collected_by",
        "idempotency_key",
        "reversed_by",
        "reversed_at",
        "reversal_reason",
        "created_at",
        "updated_at",
    )
    ordering = ("-payment_date", "-id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff  # view-only via readonly fields

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(FeeChangeRequest)
class FeeChangeRequestAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "admission",
        "original_agreed_fee",
        "proposed_agreed_fee",
        "status",
        "requested_by",
        "requested_at",
        "reviewed_by",
        "reviewed_at",
    )
    list_filter = ("status", "requested_at")
    search_fields = (
        "admission__admission_number",
        "admission__student_name",
        "reason",
        "review_remarks",
    )
    readonly_fields = (
        "admission",
        "original_agreed_fee",
        "proposed_agreed_fee",
        "reason",
        "status",
        "requested_by",
        "requested_at",
        "reviewed_by",
        "reviewed_at",
        "review_remarks",
    )
    ordering = ("-requested_at", "-id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}
