from django.contrib import admin

from .models import Faculty


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "mobile",
        "faculty_type",
        "is_active",
        "updated_at",
    )
    list_filter = ("is_active", "faculty_type")
    search_fields = ("name", "mobile", "email")
    filter_horizontal = ("courses",)
    readonly_fields = ("created_at", "updated_at", "created_by", "updated_by")
    ordering = ("name", "id")
