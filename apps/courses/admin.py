from django.contrib import admin

from .models import Course


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "course_code", "is_active", "created_at", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "course_code")
    ordering = ("name",)
