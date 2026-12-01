from django.contrib import admin

from .models import Course


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "course_code",
        "standard_fee",
        "is_active",
        "created_at",
        "updated_at",
    )
    list_filter = ("is_active",)
    search_fields = ("name", "course_code")
    ordering = ("name",)

    def get_readonly_fields(self, request, obj=None):
        from common.permissions import can_manage_course_fees

        if can_manage_course_fees(request.user):
            return ()
        return ("standard_fee",)
