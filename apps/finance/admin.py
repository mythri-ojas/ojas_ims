from django.contrib import admin

from .models import Payment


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
        "created_at",
    )
    list_filter = ("status", "mode", "payment_date")
    search_fields = (
        "payment_number",
        "external_reference",
        "admission__admission_number",
        "admission__student_name",
        "batch_at_payment__batch_number",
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
