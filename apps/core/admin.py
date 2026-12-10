from django.contrib import admin

from .models import Centre, UserCentreMembership


@admin.register(Centre)
class CentreAdmin(admin.ModelAdmin):
    """Read-only diagnostic admin — mutations go through staff UI services."""

    list_display = (
        "code",
        "name",
        "city",
        "is_active",
        "updated_at",
        "created_by",
        "updated_by",
    )
    list_filter = ("is_active",)
    search_fields = ("code", "name", "city")
    readonly_fields = (
        "code",
        "name",
        "address",
        "city",
        "state",
        "postal_code",
        "phone",
        "email",
        "is_active",
        "created_by",
        "updated_by",
        "created_at",
        "updated_at",
    )
    ordering = ("name", "id")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


@admin.register(UserCentreMembership)
class UserCentreMembershipAdmin(admin.ModelAdmin):
    """Read-only diagnostic admin — mutations go through staff UI services."""

    list_display = (
        "user",
        "centre",
        "is_active",
        "is_default",
        "assigned_by",
        "assigned_at",
    )
    list_filter = ("is_active", "is_default")
    search_fields = ("user__username", "centre__code", "centre__name")
    readonly_fields = (
        "user",
        "centre",
        "is_active",
        "is_default",
        "assigned_by",
        "assigned_at",
        "updated_by",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_staff

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}
