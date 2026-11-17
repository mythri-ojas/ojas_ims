from django.contrib import admin

from .models import Enquiry, EnquiryFollowUp


class EnquiryFollowUpInline(admin.TabularInline):
    model = EnquiryFollowUp
    extra = 0
    readonly_fields = ("created_at",)
    fields = (
        "action",
        "remarks",
        "status_after",
        "next_follow_up_at",
        "next_follow_up_action",
        "created_by",
        "created_at",
    )


@admin.register(Enquiry)
class EnquiryAdmin(admin.ModelAdmin):
    list_display = (
        "enquiry_code",
        "candidate_name",
        "mobile",
        "course",
        "source",
        "status",
        "next_follow_up_at",
        "assigned_to",
        "created_at",
    )
    list_filter = ("status", "source", "course", "created_at")
    search_fields = (
        "enquiry_code",
        "candidate_name",
        "mobile",
        "remarks",
    )
    readonly_fields = ("enquiry_code", "created_at", "updated_at")
    autocomplete_fields = ("course", "created_by", "assigned_to")
    inlines = [EnquiryFollowUpInline]
    date_hierarchy = "created_at"


@admin.register(EnquiryFollowUp)
class EnquiryFollowUpAdmin(admin.ModelAdmin):
    list_display = (
        "enquiry",
        "action",
        "status_after",
        "next_follow_up_at",
        "created_by",
        "created_at",
    )
    list_filter = ("action", "status_after", "created_at")
    search_fields = (
        "enquiry__enquiry_code",
        "enquiry__candidate_name",
        "remarks",
    )
    autocomplete_fields = ("enquiry", "created_by")
    readonly_fields = ("created_at",)
