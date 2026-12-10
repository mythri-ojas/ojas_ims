from django.contrib import admin

from .models import Batch


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = (
        "batch_number",
        "course",
        "faculty",
        "start_date",
        "status",
        "updated_at",
    )
    list_filter = ("status", "course", "start_date")
    search_fields = ("batch_number", "course__name", "faculty__name")
    readonly_fields = ("batch_number", "created_at", "updated_at", "created_by", "updated_by")
    ordering = ("-start_date", "-id")
    autocomplete_fields = ("course", "faculty")
