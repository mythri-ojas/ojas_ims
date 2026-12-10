import re

from django import template

register = template.Library()

NAV_SECTIONS = {
    "dashboard": {"dashboard"},
    "enquiry": {
        "enquiry_list",
        "enquiry_create",
        "enquiry_detail",
        "enquiry_update",
        "enquiry_followup_create",
        "enquiry_followup_list",
    },
    "courses": {
        "course_list",
        "course_create",
        "course_update",
        "course_toggle_active",
    },
    "faculty": {
        "faculty_list",
        "faculty_create",
        "faculty_update",
        "faculty_toggle_active",
    },
    "batches": {
        "batch_list",
        "batch_create",
        "batch_update",
        "batch_eligible_faculty",
        "batch_mark_ongoing",
        "batch_mark_completed",
        "batch_cancel",
    },
    "admissions": {
        "admission_list",
        "admission_create",
        "admission_detail",
        "admission_update",
        "admission_cancel",
    },
    "fee_dues": {
        "fee_dues_list",
    },
    "finance_reports": {
        "unified_finance_reports",
    },
    "expenses": {
        "expense_list",
        "expense_pending_list",
        "expense_create",
        "expense_detail",
        "expense_edit",
        "expense_submit",
        "expense_approve",
        "expense_reject",
        "expense_withdraw",
        "expense_reopen",
        "expense_cancel",
        "expense_attachment_upload",
        "expense_attachment_download",
        "expense_attachment_remove",
        "expense_category_list",
        "expense_category_create",
        "expense_category_update",
        "expense_category_deactivate",
        "expense_category_reactivate",
    },
    "faculty_compensation": {
        "faculty_compensation_agreement_list",
        "faculty_compensation_agreement_create",
        "faculty_compensation_agreement_detail",
        "faculty_compensation_agreement_revise",
        "faculty_compensation_agreement_activate",
        "faculty_compensation_agreement_deactivate",
        "faculty_compensation_entitlement_list",
        "faculty_compensation_entitlement_create",
        "faculty_compensation_entitlement_detail",
        "faculty_compensation_entitlement_revise",
        "faculty_compensation_entitlement_submit",
        "faculty_compensation_entitlement_withdraw",
        "faculty_compensation_entitlement_approve",
        "faculty_compensation_entitlement_reject",
        "faculty_compensation_entitlement_reopen",
        "faculty_compensation_entitlement_cancel",
        "faculty_compensation_payout_list",
        "faculty_compensation_payout_create",
        "faculty_compensation_payout_detail",
        "faculty_compensation_payout_reverse",
        "faculty_compensation_outstanding_list",
        "faculty_compensation_reports",
    },
    "centres": {
        "centre_list",
        "centre_create",
        "centre_detail",
        "centre_update",
        "centre_deactivate",
        "centre_reactivate",
        "centre_select",
        "centre_membership_assign",
        "centre_membership_revoke",
        "centre_membership_reactivate",
        "centre_membership_set_default",
    },
}

NAV_NAMESPACES = {
    "dashboard": {"core", "dashboard"},
    "enquiry": {"enquiry", "enquiries"},
    "courses": {"course", "courses"},
    "faculty": {"faculty"},
    "batches": {"batch", "batches"},
    "admissions": {"admission", "admissions"},
}


@register.simple_tag(takes_context=True)
def nav_current(context, section):
    """Return ``page`` when the request belongs to a known shell section."""
    request = context.get("request") if context else None
    match = getattr(request, "resolver_match", None) if request is not None else None
    if match is None:
        return ""
    url_name = getattr(match, "url_name", "") or ""
    namespace = getattr(match, "namespace", "") or ""
    if url_name in NAV_SECTIONS.get(section, ()):
        return "page"
    if namespace and namespace in NAV_NAMESPACES.get(section, ()):
        return "page"
    return ""


@register.simple_tag
def user_can_view_fee_dues(user):
    from common.permissions import can_view_fee_dues

    return can_view_fee_dues(user)


@register.simple_tag
def user_can_view_unified_finance_reports(user):
    from apps.finance.unified_financial_reports import can_view_unified_finance_reports

    return can_view_unified_finance_reports(user)


@register.simple_tag
def user_can_view_expense_categories(user):
    from common.permissions import can_view_expense_categories

    return can_view_expense_categories(user)


@register.simple_tag
def user_can_view_expenses(user):
    from common.permissions import can_view_expenses

    return can_view_expenses(user)


@register.simple_tag
def user_can_view_faculty_compensation(user):
    from common.permissions import can_view_faculty_compensation_agreements

    return can_view_faculty_compensation_agreements(user)


@register.simple_tag
def user_can_view_centres(user):
    from common.permissions import can_view_centres

    return can_view_centres(user)


@register.filter
def user_label(user):
    if not getattr(user, "is_authenticated", False):
        return "Account"
    full_name = ""
    get_full_name = getattr(user, "get_full_name", None)
    if callable(get_full_name):
        full_name = (get_full_name() or "").strip()
    if full_name:
        return full_name
    username = (getattr(user, "username", "") or "").strip()
    return username or "Account"


@register.filter
def user_initials(user):
    label = user_label(user)
    if label == "Account":
        return "OJ"
    parts = re.findall(r"[A-Za-z0-9]+", label)
    if not parts:
        return "OJ"
    if len(parts) == 1:
        token = parts[0]
        return token[:2].upper()
    return (parts[0][0] + parts[1][0]).upper()


@register.filter
def user_role_label(user):
    if not getattr(user, "is_authenticated", False):
        return ""
    getter = getattr(user, "get_role_display", None)
    if not callable(getter):
        return ""
    return (getter() or "").strip()
