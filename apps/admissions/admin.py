from django.contrib import admin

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
        "created_at",
        "updated_at",
        "created_by",
        "updated_by",
    )
    ordering = ("-admission_date", "-id")
    autocomplete_fields = ("course", "batch", "enquiry")
