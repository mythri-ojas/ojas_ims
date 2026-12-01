from django.contrib import admin

from apps.finance.services import admission_has_financial_history

from .models import Admission


@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    list_display = (
        "admission_number",
        "student_name",
        "mobile",
        "course",
        "batch",
        "admission_date",
        "status",
        "agreed_fee",
    )
    list_filter = ("status", "course", "admission_date")
    search_fields = (
        "admission_number",
        "student_name",
        "mobile",
        "batch__batch_number",
    )
    readonly_fields = (
        "admission_number",
        "standard_fee_at_admission",
        "created_at",
        "updated_at",
        "created_by",
        "updated_by",
    )
    ordering = ("-admission_date", "-id")
    autocomplete_fields = ("course", "batch", "enquiry")

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj and admission_has_financial_history(obj):
            readonly.append("agreed_fee")
            readonly.append("status")
        return readonly

    def has_delete_permission(self, request, obj=None):
        return False
