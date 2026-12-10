from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from apps.accounts.models import User
from common.choices import EnquiryStatus


ENQUIRY_VIEW_ROLES = {
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.FINANCE,
    User.Role.COUNSELLOR,
    User.Role.COORDINATOR,
    User.Role.DIRECTOR,
    User.Role.RECEPTIONIST,
}

ENQUIRY_MANAGE_ROLES = {
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.COUNSELLOR,
    User.Role.COORDINATOR,
    User.Role.DIRECTOR,
    User.Role.RECEPTIONIST,
}

ENQUIRY_CONVERT_ROLES = {
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.DIRECTOR,
}

# Statuses only senior roles may set.
ENQUIRY_RESTRICTED_STATUSES = {
    EnquiryStatus.CONVERTED,
    EnquiryStatus.CLOSED,
}


def get_user_role(user):
    if not getattr(user, "is_authenticated", False):
        return None
    if user.is_superuser:
        return User.Role.ADMIN
    return getattr(user, "role", None)


def can_view_enquiries(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in ENQUIRY_VIEW_ROLES)


def can_manage_enquiries(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in ENQUIRY_MANAGE_ROLES)


def can_convert_enquiries(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in ENQUIRY_CONVERT_ROLES)


def enquiry_permission_flags(user) -> dict:
    return {
        "can_view_enquiries": can_view_enquiries(user),
        "can_manage_enquiries": can_manage_enquiries(user),
        "can_convert_enquiries": can_convert_enquiries(user),
    }


# Course Master reuses the enquiry view/manage role sets (C22). Finance can
# view the catalogue but cannot create, edit, or activate/deactivate courses.
COURSE_VIEW_ROLES = ENQUIRY_VIEW_ROLES
COURSE_MANAGE_ROLES = ENQUIRY_MANAGE_ROLES


def can_view_courses(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in COURSE_VIEW_ROLES)


def can_manage_courses(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in COURSE_MANAGE_ROLES)


# P015-B1: standard fee edits are Admin/Director only (Accountant/Finance excluded).
COURSE_FEE_MANAGE_ROLES = {
    User.Role.ADMIN,
    User.Role.DIRECTOR,
}


def can_manage_course_fees(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in COURSE_FEE_MANAGE_ROLES)


def course_permission_flags(user) -> dict:
    return {
        "can_view_courses": can_view_courses(user),
        "can_manage_courses": can_manage_courses(user),
        "can_manage_course_fees": can_manage_course_fees(user),
    }


# Faculty Master (C23): view matches enquiry/course view; manage is tighter —
# Admin, Manager, Coordinator, Director only (no Finance write; no front-desk write).
FACULTY_VIEW_ROLES = ENQUIRY_VIEW_ROLES

FACULTY_MANAGE_ROLES = {
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.COORDINATOR,
    User.Role.DIRECTOR,
}


def can_view_faculty(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_VIEW_ROLES)


def can_manage_faculty(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_MANAGE_ROLES)


def faculty_permission_flags(user) -> dict:
    return {
        "can_view_faculty": can_view_faculty(user),
        "can_manage_faculty": can_manage_faculty(user),
    }


# Batch Management (C24): view matches enquiry/course view; manage mirrors Faculty;
# cancel is Admin / Manager / Director only.
BATCH_VIEW_ROLES = ENQUIRY_VIEW_ROLES

BATCH_MANAGE_ROLES = {
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.COORDINATOR,
    User.Role.DIRECTOR,
}

BATCH_CANCEL_ROLES = {
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.DIRECTOR,
}


def can_view_batches(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in BATCH_VIEW_ROLES)


def can_manage_batches(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in BATCH_MANAGE_ROLES)


def can_cancel_batches(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in BATCH_CANCEL_ROLES)


def batch_permission_flags(user) -> dict:
    return {
        "can_view_batches": can_view_batches(user),
        "can_manage_batches": can_manage_batches(user),
        "can_cancel_batches": can_cancel_batches(user),
    }


# Admission Management (C25): view matches enquiry view; manage mirrors Faculty/Batch;
# convert reuses enquiry convert roles; cancel is Director only (B9).
ADMISSION_VIEW_ROLES = ENQUIRY_VIEW_ROLES

ADMISSION_MANAGE_ROLES = {
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.COORDINATOR,
    User.Role.DIRECTOR,
}

ADMISSION_CANCEL_ROLES = {
    User.Role.DIRECTOR,
}


def can_view_admissions(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in ADMISSION_VIEW_ROLES)


def can_manage_admissions(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in ADMISSION_MANAGE_ROLES)


def can_cancel_admissions(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in ADMISSION_CANCEL_ROLES)


def admission_permission_flags(user) -> dict:
    return {
        "can_view_admissions": can_view_admissions(user),
        "can_manage_admissions": can_manage_admissions(user),
        "can_cancel_admissions": can_cancel_admissions(user),
        "can_convert_enquiries": can_convert_enquiries(user),
        "can_collect_payments": can_collect_payments(user),
        "can_view_payment_details": can_view_payment_details(user),
        "can_offer_initial_payment": can_offer_initial_payment(user),
        "can_request_fee_change": can_request_fee_change(user),
        "can_approve_fee_change": can_approve_fee_change(user),
        "can_view_fee_change_requests": can_view_fee_change_requests(user),
        "can_reverse_payments": can_reverse_payments(user),
        "can_view_receipts": can_view_receipts(user),
        "can_print_receipts": can_print_receipts(user),
        "can_view_fee_dues": can_view_fee_dues(user),
        "can_configure_fee_schedules": can_configure_fee_schedules(user),
        "can_resolve_fee_schedule_review": can_resolve_fee_schedule_review(user),
        "can_view_fee_followups": can_view_fee_followups(user),
        "can_create_fee_followup": can_create_fee_followup(user),
        "can_assign_fee_followup": can_assign_fee_followup(user),
    }


# P015-B1 finance: Accountant maps to existing FINANCE role (C26).
# Payment collection is Admin/Director/Finance only.
PAYMENT_COLLECT_ROLES = {
    User.Role.ADMIN,
    User.Role.DIRECTOR,
    User.Role.FINANCE,
}

# Financial summary/history visible to admission viewers (includes Finance).
PAYMENT_VIEW_ROLES = ADMISSION_VIEW_ROLES


def can_collect_payments(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in PAYMENT_COLLECT_ROLES)


def can_view_payment_details(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in PAYMENT_VIEW_ROLES)


def can_offer_initial_payment(user) -> bool:
    """Initial payment on create requires both admission manage and collect."""
    return can_manage_admissions(user) and can_collect_payments(user)


def can_view_dashboard_finance(user) -> bool:
    """Today's collections and payment status on the operations dashboard."""
    return can_view_payment_details(user)


def can_access_operations_dashboard(user) -> bool:
    """P021-B2: authentication alone is not enough to open Operations Dashboard.

    Requires at least one approved domain view permission. Does not expand who
    may see enquiry/admission/finance data — those sections remain separately gated.
    """
    return bool(
        can_view_enquiries(user)
        or can_view_admissions(user)
        or can_view_batches(user)
        or can_view_courses(user)
        or can_view_faculty(user)
        or can_view_dashboard_finance(user)
        or can_view_fee_dues(user)
        or can_view_expenses(user)
        or can_view_faculty_compensation_reports(user)
    )


# P015-B3 / B8: Counsellor requests; Admin/Director approve (no Manager/Finance).
FEE_CHANGE_REQUEST_ROLES = {
    User.Role.COUNSELLOR,
}

FEE_CHANGE_APPROVE_ROLES = {
    User.Role.ADMIN,
    User.Role.DIRECTOR,
}


def can_request_fee_change(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FEE_CHANGE_REQUEST_ROLES)


def can_approve_fee_change(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FEE_CHANGE_APPROVE_ROLES)


def can_view_fee_change_requests(user) -> bool:
    """Requesters see own history; approvers see the workspace."""
    return can_request_fee_change(user) or can_approve_fee_change(user)


# P015-B4: payment reversal is Director-only (Admin/Finance collect but cannot reverse).
PAYMENT_REVERSE_ROLES = {
    User.Role.DIRECTOR,
}


def can_reverse_payments(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in PAYMENT_REVERSE_ROLES)


# P016-B1 / C31: print & download (Director, Admin, Finance/Accountant). No UI in B1.
RECEIPT_PRINT_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.FINANCE,
}


def can_print_receipts(user) -> bool:
    """Print and PDF download for official MOT receipts (Director/Admin/Finance)."""
    role = get_user_role(user)
    return bool(role and role in RECEIPT_PRINT_ROLES)


def can_view_receipts(user) -> bool:
    """View receipt detail when the user can already see payment details."""
    return can_view_payment_details(user)


# P017-B1: Fee Dues outstanding workspace visibility.
# Matches payment-detail / admission-view roles (not collection authority).
# Future fee follow-up performers (D-P017-14) do not expand collect rights.
FEE_DUES_VIEW_ROLES = PAYMENT_VIEW_ROLES


def can_view_fee_dues(user) -> bool:
    """View the Fee Dues outstanding workspace and summary cards."""
    role = get_user_role(user)
    return bool(role and role in FEE_DUES_VIEW_ROLES)


# P017-B2.1 foundation / P017-B2.2 wiring: schedule configuration (FD-04 / C34).
# No schedule endpoints are exposed in B2.1.
FEE_SCHEDULE_CONFIGURE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.COUNSELLOR,
}


def can_configure_fee_schedules(user) -> bool:
    """Create/revise fee installment schedules (Director/Admin/Counsellor)."""
    role = get_user_role(user)
    return bool(role and role in FEE_SCHEDULE_CONFIGURE_ROLES)


FEE_SCHEDULE_REVIEW_RESOLVE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}


def can_resolve_fee_schedule_review(user) -> bool:
    """Resolve financial schedule reviews (Director/Admin only — RC06 / BD-P1)."""
    role = get_user_role(user)
    return bool(role and role in FEE_SCHEDULE_REVIEW_RESOLVE_ROLES)


# P017-B3.1 foundation only — no routes wired in B3.1.
# Accountant in FU specs maps to User.Role.FINANCE in this codebase.
FEE_FOLLOWUP_VIEW_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.COUNSELLOR,
    User.Role.FINANCE,
}

FEE_FOLLOWUP_CREATE_ROLES = FEE_FOLLOWUP_VIEW_ROLES

FEE_FOLLOWUP_ASSIGN_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
}

FEE_FOLLOWUP_CLOSURE_DECIDE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
}

FEE_FOLLOWUP_REOPEN_MANAGE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
}


def can_view_fee_followups(user) -> bool:
    """View fee follow-up tasks and history (FU03 viewing roles)."""
    role = get_user_role(user)
    return bool(role and role in FEE_FOLLOWUP_VIEW_ROLES)


def can_create_fee_followup(user) -> bool:
    """Create fee follow-up foundation records (FU01). Services deferred to B3.2."""
    role = get_user_role(user)
    return bool(role and role in FEE_FOLLOWUP_CREATE_ROLES)


def can_assign_fee_followup(user) -> bool:
    """Assign / reassign fee follow-up owners (management — FU03 / P017-A)."""
    role = get_user_role(user)
    return bool(role and role in FEE_FOLLOWUP_ASSIGN_ROLES)


def can_update_assigned_fee_followup(user, follow_up=None) -> bool:
    """Update an assigned follow-up: owner or management.

    Operational enforcement belongs to B3.2+ services. Foundation helper only.
    """
    role = get_user_role(user)
    if not role:
        return False
    if role in FEE_FOLLOWUP_ASSIGN_ROLES:
        return True
    if follow_up is None:
        return role in FEE_FOLLOWUP_VIEW_ROLES
    return bool(
        getattr(user, "pk", None)
        and getattr(follow_up, "assigned_to_id", None) == user.pk
        and role in FEE_FOLLOWUP_VIEW_ROLES
    )


def can_record_fee_followup_interaction(user, follow_up=None) -> bool:
    """Record interactions on an assigned follow-up (same scope as update)."""
    return can_update_assigned_fee_followup(user, follow_up=follow_up)


def can_request_fee_followup_closure(user, follow_up=None) -> bool:
    """Submit a manual closure request (assigned staff or management)."""
    return can_update_assigned_fee_followup(user, follow_up=follow_up)


def can_decide_fee_followup_closure(user) -> bool:
    """Approve or reject closure requests (Director/Admin/Manager — FU08)."""
    role = get_user_role(user)
    return bool(role and role in FEE_FOLLOWUP_CLOSURE_DECIDE_ROLES)


def can_view_fee_followup_history(user) -> bool:
    """View historical closed follow-ups and related evidence."""
    return can_view_fee_followups(user)


def can_manage_fee_followup_reopen_review(user) -> bool:
    """Manage reopened-outstanding follow-up reviews (management — FU09)."""
    role = get_user_role(user)
    return bool(role and role in FEE_FOLLOWUP_REOPEN_MANAGE_ROLES)


# P018-B1 Expense Category Master (C49 / D-P018-02):
# Director + Admin manage; Manager + Accountant(FINANCE) view only.
EXPENSE_CATEGORY_VIEW_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.FINANCE,
}

EXPENSE_CATEGORY_MANAGE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}


def can_view_expense_categories(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in EXPENSE_CATEGORY_VIEW_ROLES)


def can_manage_expense_categories(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in EXPENSE_CATEGORY_MANAGE_ROLES)


def expense_category_permission_flags(user) -> dict:
    return {
        "can_view_expense_categories": can_view_expense_categories(user),
        "can_manage_expense_categories": can_manage_expense_categories(user),
    }


# P019-B1 Faculty compensation agreements (C68 / security matrix).
# View: Director/Admin/Manager/Accountant(FINANCE). Manage: Director/Admin/Manager.
# Accountant cannot mutate agreements. Coordinator / Counsellor denied.
FACULTY_COMPENSATION_AGREEMENT_VIEW_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.FINANCE,
}

FACULTY_COMPENSATION_AGREEMENT_MANAGE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
}


def can_view_faculty_compensation_agreements(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_AGREEMENT_VIEW_ROLES)


def can_manage_faculty_compensation_agreements(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_AGREEMENT_MANAGE_ROLES)


def faculty_compensation_agreement_permission_flags(user) -> dict:
    return {
        "can_view_faculty_compensation_agreements": can_view_faculty_compensation_agreements(
            user
        ),
        "can_manage_faculty_compensation_agreements": can_manage_faculty_compensation_agreements(
            user
        ),
    }


# P019-B2/B3 Faculty compensation entitlements (FC08–FC10).
# Draft/submit: Director/Admin/Manager/Accountant(FINANCE).
# Approve/reject/cancel: Director/Admin only; no self-approval (created_by/submitted_by).
FACULTY_COMPENSATION_ENTITLEMENT_VIEW_ROLES = FACULTY_COMPENSATION_AGREEMENT_VIEW_ROLES

FACULTY_COMPENSATION_ENTITLEMENT_DRAFT_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.FINANCE,
}

FACULTY_COMPENSATION_ENTITLEMENT_APPROVE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}


def can_view_faculty_compensation_entitlements(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_ENTITLEMENT_VIEW_ROLES)


def can_draft_faculty_compensation_entitlements(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_ENTITLEMENT_DRAFT_ROLES)


def can_approve_faculty_compensation_entitlements(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_ENTITLEMENT_APPROVE_ROLES)


def can_reject_faculty_compensation_entitlements(user) -> bool:
    return can_approve_faculty_compensation_entitlements(user)


def can_cancel_faculty_compensation_entitlements(user) -> bool:
    return can_approve_faculty_compensation_entitlements(user)


def can_reopen_faculty_compensation_entitlement(user, entitlement) -> bool:
    from apps.finance.models import FacultyCompensationEntitlement

    if entitlement is None:
        return False
    if entitlement.approval_status != FacultyCompensationEntitlement.ApprovalStatus.REJECTED:
        return False
    if not can_draft_faculty_compensation_entitlements(user):
        return False
    actor_id = getattr(user, "pk", None)
    if actor_id is None:
        return False
    if can_approve_faculty_compensation_entitlements(user):
        return True
    return actor_id in (entitlement.created_by_id, entitlement.submitted_by_id)


def can_decide_faculty_compensation_entitlement(user, entitlement) -> bool:
    """Approve/reject pending rows when Centre-authorized and not self-decision."""
    from apps.core.centre_memberships import can_access_centre
    from apps.finance.models import FacultyCompensationEntitlement

    if entitlement is None or not can_approve_faculty_compensation_entitlements(user):
        return False
    if entitlement.approval_status != FacultyCompensationEntitlement.ApprovalStatus.PENDING_APPROVAL:
        return False
    if not can_access_centre(user, entitlement.centre, allow_inactive_historical=True):
        return False
    actor_id = getattr(user, "pk", None)
    if actor_id is None:
        return False
    if actor_id in (entitlement.created_by_id, entitlement.submitted_by_id):
        return False
    return True


def faculty_compensation_entitlement_permission_flags(user) -> dict:
    return {
        "can_view_faculty_compensation_entitlements": can_view_faculty_compensation_entitlements(
            user
        ),
        "can_draft_faculty_compensation_entitlements": can_draft_faculty_compensation_entitlements(
            user
        ),
        "can_approve_faculty_compensation_entitlements": can_approve_faculty_compensation_entitlements(
            user
        ),
        "can_reject_faculty_compensation_entitlements": can_reject_faculty_compensation_entitlements(
            user
        ),
        "can_cancel_faculty_compensation_entitlements": can_cancel_faculty_compensation_entitlements(
            user
        ),
        "can_view_faculty_compensation_payouts": can_view_faculty_compensation_payouts(user),
        "can_record_faculty_compensation_payouts": can_record_faculty_compensation_payouts(
            user
        ),
        "can_reverse_faculty_compensation_payouts": can_reverse_faculty_compensation_payouts(
            user
        ),
    }


# P019-B4 Faculty compensation payouts (FC11–FC13).
FACULTY_COMPENSATION_PAYOUT_VIEW_ROLES = FACULTY_COMPENSATION_ENTITLEMENT_VIEW_ROLES

FACULTY_COMPENSATION_PAYOUT_RECORD_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.FINANCE,
}

FACULTY_COMPENSATION_PAYOUT_REVERSE_ROLES = {
    User.Role.DIRECTOR,
}

FACULTY_COMPENSATION_PAYOUT_BACKDATE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}


def can_view_faculty_compensation_payouts(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_PAYOUT_VIEW_ROLES)


def can_record_faculty_compensation_payouts(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_PAYOUT_RECORD_ROLES)


def can_reverse_faculty_compensation_payouts(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_PAYOUT_REVERSE_ROLES)


def can_backdate_faculty_compensation_payouts(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_PAYOUT_BACKDATE_ROLES)


def faculty_compensation_payout_permission_flags(user) -> dict:
    return {
        "can_view_faculty_compensation_payouts": can_view_faculty_compensation_payouts(user),
        "can_record_faculty_compensation_payouts": can_record_faculty_compensation_payouts(
            user
        ),
        "can_reverse_faculty_compensation_payouts": can_reverse_faculty_compensation_payouts(
            user
        ),
        "can_backdate_faculty_compensation_payouts": can_backdate_faculty_compensation_payouts(
            user
        ),
    }


# P019-B5 faculty compensation reports (FR01 / C77). Same visibility as entitlement view.
FACULTY_COMPENSATION_REPORT_VIEW_ROLES = FACULTY_COMPENSATION_ENTITLEMENT_VIEW_ROLES


def can_view_faculty_compensation_reports(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in FACULTY_COMPENSATION_REPORT_VIEW_ROLES)


def faculty_compensation_report_permission_flags(user) -> dict:
    flags = faculty_compensation_entitlement_permission_flags(user)
    flags.update(faculty_compensation_payout_permission_flags(user))
    flags["can_view_faculty_compensation_reports"] = can_view_faculty_compensation_reports(
        user
    )
    flags["can_view_payment_details"] = can_view_payment_details(user)
    return flags


# P018-B2 Expense creation (D-P018-30 / D-P018-09).
EXPENSE_VIEW_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.MANAGER,
    User.Role.FINANCE,
}

EXPENSE_CREATE_ROLES = EXPENSE_VIEW_ROLES

EXPENSE_DRAFT_ADMIN_EDIT_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}


def can_view_expenses(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in EXPENSE_VIEW_ROLES)


def can_create_expenses(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in EXPENSE_CREATE_ROLES)


def can_submit_expenses(user) -> bool:
    return can_create_expenses(user)


def can_access_expense(user, expense) -> bool:
    if expense is None or not can_view_expenses(user):
        return False
    from apps.core.centre_memberships import can_access_centre

    return can_access_centre(
        user, expense.centre, allow_inactive_historical=True
    )


def can_edit_expense_draft(user, expense) -> bool:
    from apps.finance.models import Expense

    if expense is None:
        return False
    if expense.approval_status != Expense.ApprovalStatus.DRAFT:
        return False
    if not can_access_expense(user, expense):
        return False
    role = get_user_role(user)
    if role and role in EXPENSE_DRAFT_ADMIN_EDIT_ROLES:
        return True
    return expense.created_by_id == getattr(user, "pk", None)


# P018-B3 Expense approval (D-P018-10..14 / C57).
EXPENSE_APPROVE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}


def can_approve_expenses(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in EXPENSE_APPROVE_ROLES)


def can_reject_expenses(user) -> bool:
    return can_approve_expenses(user)


def can_withdraw_expense(user, expense) -> bool:
    from apps.finance.models import Expense

    if expense is None:
        return False
    if expense.approval_status != Expense.ApprovalStatus.PENDING_APPROVAL:
        return False
    if not can_access_expense(user, expense):
        return False
    actor_id = getattr(user, "pk", None)
    if actor_id is None:
        return False
    return actor_id in (expense.created_by_id, expense.submitted_by_id)


def can_reopen_rejected_expense(user, expense) -> bool:
    from apps.finance.models import Expense

    if expense is None:
        return False
    if expense.approval_status != Expense.ApprovalStatus.REJECTED:
        return False
    if not can_access_expense(user, expense):
        return False
    role = get_user_role(user)
    if role and role in EXPENSE_APPROVE_ROLES:
        return True
    actor_id = getattr(user, "pk", None)
    return actor_id in (expense.created_by_id, expense.submitted_by_id)


def can_cancel_approved_expense(user) -> bool:
    return can_approve_expenses(user)


def can_decide_expense(user, expense) -> bool:
    if expense is None or not can_approve_expenses(user):
        return False
    if not can_access_expense(user, expense):
        return False
    from apps.finance.models import Expense

    if expense.approval_status != Expense.ApprovalStatus.PENDING_APPROVAL:
        return False
    actor_id = getattr(user, "pk", None)
    if actor_id is None:
        return False
    if actor_id in (
        expense.created_by_id,
        expense.submitted_by_id,
        expense.incurred_by_id,
    ):
        return False
    return True


def can_cancel_expense(user, expense) -> bool:
    from apps.finance.models import Expense

    if expense is None or not can_cancel_approved_expense(user):
        return False
    if expense.approval_status != Expense.ApprovalStatus.APPROVED:
        return False
    return can_access_expense(user, expense)


# P018-B4 Expense payments (D-P018-07..23 / C59).
EXPENSE_PAYMENT_RECORD_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
    User.Role.FINANCE,
}

EXPENSE_PAYMENT_REVERSE_ROLES = {
    User.Role.DIRECTOR,
}


def can_view_expense_payments(user) -> bool:
    return can_view_expenses(user)


def can_record_expense_payments(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in EXPENSE_PAYMENT_RECORD_ROLES)


def can_reverse_expense_payments(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in EXPENSE_PAYMENT_REVERSE_ROLES)


def can_record_expense_payment(user, expense) -> bool:
    if expense is None or not can_record_expense_payments(user):
        return False
    return can_access_expense(user, expense)


def can_reverse_expense_payment(user, payment) -> bool:
    from apps.finance.models import ExpensePayment

    if payment is None or not can_reverse_expense_payments(user):
        return False
    expense = payment.expense
    if not can_access_expense(user, expense):
        return False
    return payment.status == ExpensePayment.Status.POSTED


# P018-B5 Recurring expenses (RE04/RE05/RE14/RE15 / C61):
# View/create/generate: Director, Admin, Manager, Accountant(FINANCE).
# Config revise / pause / resume / skip: Director, Admin only.
RECURRING_EXPENSE_VIEW_ROLES = EXPENSE_VIEW_ROLES
RECURRING_EXPENSE_CREATE_ROLES = EXPENSE_CREATE_ROLES
RECURRING_EXPENSE_GENERATE_ROLES = EXPENSE_CREATE_ROLES
RECURRING_EXPENSE_CONFIG_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}
RECURRING_EXPENSE_SKIP_ROLES = RECURRING_EXPENSE_CONFIG_ROLES


def can_view_recurring_expenses(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in RECURRING_EXPENSE_VIEW_ROLES)


def can_create_recurring_expenses(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in RECURRING_EXPENSE_CREATE_ROLES)


def can_generate_recurring_expense(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in RECURRING_EXPENSE_GENERATE_ROLES)


def can_manage_recurring_expense_config(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in RECURRING_EXPENSE_CONFIG_ROLES)


def can_skip_recurring_occurrence(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in RECURRING_EXPENSE_SKIP_ROLES)


def can_pause_recurring_expense(user) -> bool:
    return can_manage_recurring_expense_config(user)


def can_resume_recurring_expense(user) -> bool:
    return can_manage_recurring_expense_config(user)


def expense_permission_flags(user) -> dict:
    return {
        "can_view_expenses": can_view_expenses(user),
        "can_create_expenses": can_create_expenses(user),
        "can_submit_expenses": can_submit_expenses(user),
        "can_manage_expense_categories": can_manage_expense_categories(user),
        "can_approve_expenses": can_approve_expenses(user),
        "can_reject_expenses": can_reject_expenses(user),
        "can_cancel_approved_expenses": can_cancel_approved_expense(user),
        "can_view_expense_payments": can_view_expense_payments(user),
        "can_record_expense_payments": can_record_expense_payments(user),
        "can_reverse_expense_payments": can_reverse_expense_payments(user),
        "can_view_recurring_expenses": can_view_recurring_expenses(user),
        "can_create_recurring_expenses": can_create_recurring_expenses(user),
        "can_generate_recurring_expense": can_generate_recurring_expense(user),
        "can_manage_recurring_expense_config": can_manage_recurring_expense_config(user),
        "can_skip_recurring_occurrence": can_skip_recurring_occurrence(user),
    }


# P018-CF Centre Foundation (D-CF-07/10/11 auto-accepted):
# Director + Admin manage/view Centre Master with org-wide authority.
CENTRE_VIEW_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}

CENTRE_MANAGE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}

CENTRE_ORG_WIDE_ROLES = {
    User.Role.DIRECTOR,
    User.Role.ADMIN,
}


def can_view_centres(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in CENTRE_VIEW_ROLES)


def can_manage_centres(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in CENTRE_MANAGE_ROLES)


def can_manage_centre_memberships(user) -> bool:
    """Assign/revoke memberships — same manage roles (D-CF-16)."""
    return can_manage_centres(user)


def user_has_org_wide_centre_access(user) -> bool:
    role = get_user_role(user)
    return bool(role and role in CENTRE_ORG_WIDE_ROLES)


def centre_permission_flags(user) -> dict:
    return {
        "can_view_centres": can_view_centres(user),
        "can_manage_centres": can_manage_centres(user),
        "can_manage_centre_memberships": can_manage_centre_memberships(user),
        "user_has_org_wide_centre_access": user_has_org_wide_centre_access(user),
        "can_use_centre_selector": can_use_centre_selector(user),
    }


def can_use_centre_selector(user) -> bool:
    """Show centre switcher when the user has any authorized centre scope."""
    if user_has_org_wide_centre_access(user):
        return True
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    from apps.core.models import UserCentreMembership

    return UserCentreMembership.objects.filter(
        user=user, is_active=True, centre__is_active=True
    ).exists()


def role_required(check_func, *, message="You do not have permission for this action."):
    """Decorator: require login + a role check function returning True/False."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not check_func(user):
                messages.error(request, message)
                try:
                    from common.security_logging import AUTHZ_LOGGER, log_security_event

                    log_security_event(
                        AUTHZ_LOGGER,
                        event="authorization_denied",
                        outcome="denied",
                        request=request,
                        actor_id=getattr(user, "pk", None),
                        reason="role_check_failed",
                        status=403,
                    )
                except Exception:  # noqa: BLE001
                    pass
                raise PermissionDenied(message)
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
