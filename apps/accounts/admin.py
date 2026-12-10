
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """P021-B2: privilege escalation controls for account administration."""

    list_display = (
        "username",
        "first_name",
        "last_name",
        "email",
        "role",
        "phone_number",
        "is_active",
        "is_staff",
    )

    list_filter = (
        "role",
        "is_active",
        "is_staff",
        "is_superuser",
    )

    search_fields = (
        "username",
        "first_name",
        "last_name",
        "email",
        "phone_number",
    )

    fieldsets = UserAdmin.fieldsets + (
        (
            "OjasIMS Details",
            {
                "fields": (
                    "role",
                    "phone_number",
                ),
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "OjasIMS Details",
            {
                "fields": (
                    "role",
                    "phone_number",
                ),
            },
        ),
    )

    def has_module_permission(self, request):
        # User administration remains staff-gated; privilege fields restricted below.
        return bool(request.user.is_active and request.user.is_staff)

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser:
            for field in (
                "is_superuser",
                "is_staff",
                "user_permissions",
                "groups",
                "role",
            ):
                if field not in readonly:
                    readonly.append(field)
        return readonly

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            if change and obj.pk:
                prior = User.objects.filter(pk=obj.pk).first()
                if prior is not None:
                    obj.is_superuser = prior.is_superuser
                    obj.is_staff = prior.is_staff
                    obj.role = prior.role
            # Non-superusers cannot create privileged accounts.
            if not change:
                obj.is_superuser = False
        super().save_model(request, obj, form, change)
