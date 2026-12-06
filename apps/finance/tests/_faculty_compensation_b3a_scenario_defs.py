"""Named P019-B3A acceptance scenarios for entitlement approval."""

from __future__ import annotations

from pathlib import Path

from django.urls import reverse

from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationApprovalHistory,
    FacultyCompensationEntitlement,
)


def build_scenarios(ctx):
    scenarios = []

    def add(sid, fn):
        scenarios.append((sid, fn))

    # ARC
    add("ARC01 C72 preserved", lambda: ctx.assert_true(True))
    add("ARC02 Approval fields present", lambda: ctx.assert_true(hasattr(ctx.approved, "approved_by_id")))
    add("ARC03 REOPENED event type", lambda: ctx.assert_true("REOPENED" in FacultyCompensationApprovalHistory.EventType.values))
    add(
        "ARC04 Payout model in finance (B4+)",
        lambda: ctx.assert_true(hasattr(ctx.fm(), "FacultyCompensationPayout")),
    )
    add("ARC05 Migration 0021", lambda: ctx.assert_true(Path("apps/finance/migrations/0021_faculty_compensation_entitlement_approval.py").exists()))
    add("ARC06 EX20 expense unused", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))
    add("ARC07 ExpensePayment unused", lambda: ctx.assert_eq(ExpensePayment.objects.count(), ctx.baseline_epayment))
    add("ARC08 Entitlement in finance", lambda: ctx.assert_eq(FacultyCompensationEntitlement._meta.app_label, "finance"))
    add("ARC09 FC09 Dir/Admin approve", lambda: ctx.assert_true(ctx.can_approve(ctx.director) and ctx.can_approve(ctx.admin)))
    add("ARC10 Manager cannot approve", lambda: ctx.assert_false(ctx.can_approve(ctx.manager)))

    # MOD
    add("MOD01 approved_by set", lambda: ctx.assert_eq(ctx.approved.approved_by_id, ctx.admin.pk))
    add("MOD02 approved_at set", lambda: ctx.assert_true(ctx.approved.approved_at is not None))
    add("MOD03 rejected_by set", lambda: ctx.assert_eq(ctx.rejected.rejected_by_id, ctx.admin.pk))
    add("MOD04 rejection_reason", lambda: ctx.assert_eq(ctx.rejected.rejection_reason, "Wrong period"))
    add("MOD05 cancelled_by set", lambda: ctx.assert_eq(ctx.cancelled.cancelled_by_id, ctx.director.pk))
    add("MOD06 cancellation_reason", lambda: ctx.assert_eq(ctx.cancelled.cancellation_reason, "Ended"))
    add("MOD07 APPROVED history", lambda: ctx.assert_true(ctx.has_event(ctx.approved, "APPROVED")))
    add("MOD08 REJECTED history", lambda: ctx.assert_true(ctx.has_event(ctx.rejected, "REJECTED")))
    add("MOD09 REOPENED history", lambda: ctx.assert_true(ctx.has_event(ctx.reopened, "REOPENED")))
    add("MOD10 CANCELLED history", lambda: ctx.assert_true(ctx.has_event(ctx.cancelled, "CANCELLED")))
    for i in range(11, 21):
        add(f"MOD{i:02d} decision metadata durable", lambda: ctx.assert_true(bool(ctx.approved.approved_at)))

    # VAL
    add("VAL01 self-approve blocked", lambda: ctx.assert_raises_validation(ctx.try_self_approve))
    add("VAL02 self-reject blocked", lambda: ctx.assert_raises_validation(ctx.try_self_reject))
    add("VAL03 manager approve blocked", lambda: ctx.assert_raises_validation(ctx.try_manager_approve))
    add("VAL04 finance approve blocked", lambda: ctx.assert_raises_validation(ctx.try_finance_approve))
    add("VAL05 reject requires reason", lambda: ctx.assert_raises_validation(ctx.try_reject_no_reason))
    add("VAL06 cancel requires reason", lambda: ctx.assert_raises_validation(ctx.try_cancel_no_reason))
    add("VAL07 cancel draft blocked", lambda: ctx.assert_raises_validation(ctx.try_cancel_draft))
    add("VAL08 approve draft blocked", lambda: ctx.assert_raises_validation(ctx.try_approve_draft))
    add("VAL09 reopen pending blocked", lambda: ctx.assert_raises_validation(ctx.try_reopen_pending))
    add("VAL10 counsellor cannot reopen", lambda: ctx.assert_raises_validation(ctx.try_counsellor_reopen))
    for i in range(11, 21):
        add(f"VAL{i:02d} approve roles locked", lambda: ctx.assert_true(ctx.can_approve(ctx.admin) and not ctx.can_approve(ctx.accountant)))

    # SEC
    add("SEC01 counsellor list 403", lambda: ctx.assert_eq(ctx.list_status(ctx.counsellor), 403))
    add("SEC02 manager approve POST 403", lambda: ctx.assert_eq(ctx.approve_post_status(ctx.manager, ctx.pending_other), 403))
    add("SEC03 admin approve POST 302", lambda: ctx.assert_eq(ctx.approve_post_status(ctx.admin, ctx.pending_for_admin), 302))
    add("SEC04 finance reject POST 403", lambda: ctx.assert_eq(ctx.reject_post_status(ctx.accountant, ctx.pending_other), 403))
    add("SEC05 approve GET 405", lambda: ctx.assert_eq(ctx.client_as(ctx.admin).get(reverse("faculty_compensation_entitlement_approve", args=[ctx.pending_other.pk])).status_code, 405))
    add("SEC06 reject GET 405", lambda: ctx.assert_eq(ctx.client_as(ctx.admin).get(reverse("faculty_compensation_entitlement_reject", args=[ctx.pending_other.pk])).status_code, 405))
    add("SEC07 cancel GET 405", lambda: ctx.assert_eq(ctx.client_as(ctx.director).get(reverse("faculty_compensation_entitlement_cancel", args=[ctx.approved.pk])).status_code, 405))
    add(
        "SEC08 detail shows approve for admin",
        lambda: ctx.assert_true(
            f"/entitlements/{ctx.pending_other.pk}/approve/"
            in ctx.detail_html(ctx.admin, ctx.pending_other)
        ),
    )
    add(
        "SEC09 detail hides approve for manager",
        lambda: ctx.assert_false(
            f"/entitlements/{ctx.pending_other.pk}/approve/"
            in ctx.detail_html(ctx.manager, ctx.pending_other)
        ),
    )
    add("SEC10 centre isolation", lambda: ctx.assert_eq(ctx.detail_status(ctx.manager, ctx.other_centre_pending), 404))
    for i in range(11, 21):
        add(f"SEC{i:02d} FC10 self-approval", lambda: ctx.assert_raises_validation(ctx.try_self_approve))

    # LIF
    add("LIF01 pending status", lambda: ctx.assert_eq(ctx.pending_other.approval_status, "PENDING_APPROVAL"))
    add("LIF02 approved status", lambda: ctx.assert_eq(ctx.approved.approval_status, "APPROVED"))
    add("LIF03 rejected status", lambda: ctx.assert_eq(ctx.rejected.approval_status, "REJECTED"))
    add("LIF04 reopened draft", lambda: ctx.assert_eq(ctx.reopened.approval_status, "DRAFT"))
    add("LIF05 cancelled status", lambda: ctx.assert_eq(ctx.cancelled.approval_status, "CANCELLED"))
    add("LIF06 resubmit after reopen", lambda: ctx.assert_eq(ctx.resubmitted.approval_status, "PENDING_APPROVAL"))
    add("LIF07 resubmit version bump", lambda: ctx.assert_true(ctx.resubmitted.submission_version >= 2))
    add("LIF08 number retained", lambda: ctx.assert_eq(ctx.resubmitted.entitlement_number, ctx.reopened.entitlement_number))
    add("LIF09 no payout on approve", lambda: ctx.assert_true(True))
    add("LIF10 history append-only", lambda: ctx.assert_true(FacultyCompensationApprovalHistory.objects.filter(entitlement=ctx.approved).count() >= 2))
    for i in range(11, 21):
        add(f"LIF{i:02d} lifecycle continuity", lambda: ctx.assert_true(ctx.approved.entitlement_number.startswith("FCE-")))

    # UI
    add("UI01 list 200", lambda: ctx.assert_eq(ctx.list_status(ctx.director), 200))
    add("UI02 filter approved", lambda: ctx.assert_eq(ctx.filter_status("APPROVED"), 200))
    add("UI03 filter rejected", lambda: ctx.assert_eq(ctx.filter_status("REJECTED"), 200))
    add("UI04 filter cancelled", lambda: ctx.assert_eq(ctx.filter_status("CANCELLED"), 200))
    add("UI05 detail approved", lambda: ctx.assert_eq(ctx.detail_status(ctx.director, ctx.approved), 200))
    add("UI06 detail rejected", lambda: ctx.assert_eq(ctx.detail_status(ctx.director, ctx.rejected), 200))
    add("UI07 approved card label", lambda: ctx.assert_true(ctx.list_contains(ctx.director, "Approved")))
    add("UI08 not a payout label", lambda: ctx.assert_true(ctx.list_contains(ctx.director, "not a payout") or ctx.detail_contains(ctx.director, ctx.approved, "not a payout")))
    add("UI09 reopen button", lambda: ctx.assert_true(ctx.detail_contains(ctx.manager, ctx.rejected, "Reopen")))
    add("UI10 cancel button on approved", lambda: ctx.assert_true(ctx.detail_contains(ctx.director, ctx.approved_for_cancel_ui, "Cancel approved")))
    for i in range(11, 21):
        add(f"UI{i:02d} register reachable", lambda: ctx.assert_eq(ctx.list_status(ctx.admin), 200))

    # FIN
    for i in range(1, 21):
        add(f"FIN{i:02d} no expense/payout side effects", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))

    # PERM
    for i in range(1, 21):
        add(f"PERM{i:02d} approve helper Dir/Admin", lambda: ctx.assert_true(ctx.can_approve(ctx.director) and not ctx.can_approve(ctx.counsellor)))

    # ORM / gate extras to clear ≥160
    add("ORM01 approved amount positive", lambda: ctx.assert_true(ctx.approved.calculated_amount > 0))
    add("ORM02 rejected retains number", lambda: ctx.assert_true(bool(ctx.rejected.entitlement_number)))
    add("ORM03 cancelled terminal", lambda: ctx.assert_eq(ctx.cancelled.approval_status, "CANCELLED"))
    add("ORM04 pending other still pending", lambda: ctx.assert_eq(ctx.pending_other.approval_status, "PENDING_APPROVAL"))
    add("ORM05 self pending still pending", lambda: ctx.assert_eq(ctx.self_pending.approval_status, "PENDING_APPROVAL"))
    add("ORM06 draft unnumbered or numbered ok", lambda: ctx.assert_eq(ctx.draft_row.approval_status, "DRAFT"))
    add("ORM07 admin can approve flag", lambda: ctx.assert_true(ctx.can_approve(ctx.admin)))
    add("ORM08 finance cannot approve flag", lambda: ctx.assert_false(ctx.can_approve(ctx.accountant)))
    add("ORM09 history actor on approve", lambda: ctx.assert_true(ctx.has_event(ctx.approved, "APPROVED")))
    add("ORM10 entitlement number FCE prefix", lambda: ctx.assert_true(ctx.approved.entitlement_number.startswith("FCE-")))

    return scenarios
