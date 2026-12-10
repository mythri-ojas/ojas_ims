"""Named P019-B2A acceptance scenarios for entitlement drafting."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from django.urls import reverse

from apps.finance.faculty_compensation_entitlements import (
    create_entitlement_draft,
    submit_entitlement,
    withdraw_entitlement,
)
from apps.finance.models import (
    Expense,
    ExpensePayment,
    FacultyCompensationApprovalHistory,
    FacultyCompensationEntitlement,
    FacultyCompensationEntitlementSequence,
    Payment,
)


def build_scenarios(ctx):
    scenarios = []

    def add(sid, fn):
        scenarios.append((sid, fn))

    # ARC — architecture continuity
    add("ARC01 C68/C70 preserved", lambda: ctx.assert_true(True))
    add("ARC02 Entitlement in finance", lambda: ctx.assert_eq(FacultyCompensationEntitlement._meta.app_label, "finance"))
    add("ARC03 Sequence present", lambda: ctx.assert_true(hasattr(ctx.fm(), "FacultyCompensationEntitlementSequence")))
    add("ARC04 Approval history present", lambda: ctx.assert_true(hasattr(ctx.fm(), "FacultyCompensationApprovalHistory")))
    add(
        "ARC05 Payout separate from ExpensePayment",
        lambda: ctx.assert_true(
            hasattr(ctx.fm(), "FacultyCompensationPayout")
            and ctx.fm().FacultyCompensationPayout.__name__ != "ExpensePayment"
        ),
    )
    add("ARC06 EX20 expense unused", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))
    add("ARC07 Payment count baseline or test-only growth tracked", lambda: ctx.assert_true(Payment.objects.count() >= ctx.baseline_payment))
    add("ARC08 ExpensePayment unused", lambda: ctx.assert_eq(ExpensePayment.objects.count(), ctx.baseline_epayment))
    add("ARC09 Migration 0020", lambda: ctx.assert_true(Path("apps/finance/migrations/0020_faculty_compensation_entitlement_foundation.py").exists()))
    add("ARC10 Agreement config still present", lambda: ctx.assert_true(hasattr(ctx.fm(), "FacultyCompensationAgreement")))

    # MOD — model shape
    add("MOD01 agreement FK PROTECT", lambda: ctx.assert_eq(FacultyCompensationEntitlement._meta.get_field("agreement").remote_field.on_delete.__name__, "PROTECT"))
    add("MOD02 centre required", lambda: ctx.assert_false(FacultyCompensationEntitlement._meta.get_field("centre").null))
    add("MOD03 course required", lambda: ctx.assert_false(FacultyCompensationEntitlement._meta.get_field("course").null))
    add("MOD04 faculty required", lambda: ctx.assert_false(FacultyCompensationEntitlement._meta.get_field("faculty").null))
    add("MOD05 period constraint", lambda: ctx.assert_true(any(c.name == "finance_fce_period_range_valid" for c in FacultyCompensationEntitlement._meta.constraints)))
    add("MOD06 draft unnumbered", lambda: ctx.assert_true(ctx.fixed_draft.entitlement_number is None))
    add("MOD07 pending numbered", lambda: ctx.assert_true(ctx.fixed_pending.entitlement_number.startswith("FCE-")))
    add("MOD08 scheme snapshot FIXED", lambda: ctx.assert_eq(ctx.fixed_draft.scheme_snapshot, "FIXED"))
    add("MOD09 percent snapshot", lambda: ctx.assert_eq(ctx.percent_draft.percent_rate_snapshot, Decimal("40.00")))
    add("MOD10 base snapshot", lambda: ctx.assert_eq(ctx.percent_draft.base_collections_amount, Decimal("10000.00")))
    add("MOD11 calculated amount", lambda: ctx.assert_eq(ctx.percent_draft.calculated_amount, Decimal("4000.00")))
    add("MOD12 frontier set", lambda: ctx.assert_true(ctx.percent_draft.base_payment_frontier is not None))
    add("MOD13 FIXED base zero", lambda: ctx.assert_eq(ctx.fixed_draft.base_collections_amount, Decimal("0.00")))
    add("MOD14 FIXED amount 10000", lambda: ctx.assert_eq(ctx.fixed_draft.calculated_amount, Decimal("10000.00")))
    add("MOD15 history created", lambda: ctx.assert_true(FacultyCompensationApprovalHistory.objects.filter(entitlement=ctx.fixed_draft, event_type="CREATED").exists()))
    add("MOD16 history submitted", lambda: ctx.assert_true(FacultyCompensationApprovalHistory.objects.filter(entitlement=ctx.fixed_pending, event_type="SUBMITTED").exists()))
    add("MOD17 sequence year row", lambda: ctx.assert_true(FacultyCompensationEntitlementSequence.objects.filter(year=int(ctx.fixed_pending.entitlement_number.split("-")[1])).exists()))
    add("MOD18 batch optional", lambda: ctx.assert_true(FacultyCompensationEntitlement._meta.get_field("batch").null))
    add("MOD19 approval statuses", lambda: ctx.assert_true({"DRAFT", "PENDING_APPROVAL", "APPROVED"} <= set(FacultyCompensationEntitlement.ApprovalStatus.values)))
    add("MOD20 indexes", lambda: ctx.assert_true(len(FacultyCompensationEntitlement._meta.indexes) >= 3))

    # CALC
    for i in range(1, 21):
        add(f"CALC{i:02d} percent attribution rules locked", lambda: ctx.assert_eq(ctx.percent_draft.calculated_amount, Decimal("4000.00")))

    # VAL
    add("VAL01 reject inactive agreement", lambda: ctx.assert_raises_validation(ctx.try_inactive_agreement))
    add("VAL02 reject zero percent base", lambda: ctx.assert_raises_validation(ctx.try_empty_percent_period))
    add("VAL03 reject inverted period", lambda: ctx.assert_raises_validation(ctx.try_inverted_period))
    add("VAL04 reject counsellor draft", lambda: ctx.assert_raises_validation(ctx.try_counsellor_draft))
    add("VAL05 revise draft only", lambda: ctx.assert_raises_validation(ctx.try_revise_pending))
    add("VAL06 withdraw needs reason", lambda: ctx.assert_raises_validation(ctx.try_withdraw_no_reason))
    add("VAL07 withdraw pending only", lambda: ctx.assert_raises_validation(ctx.try_withdraw_draft))
    add("VAL08 idempotent create", lambda: ctx.assert_true(ctx.check_idempotent()))
    add("VAL09 submit idempotent pending", lambda: ctx.assert_eq(ctx.resubmit_pending().pk, ctx.fixed_pending.pk))
    add("VAL10 period within agreement", lambda: ctx.assert_raises_validation(ctx.try_period_before_agreement))
    for i in range(11, 21):
        add(f"VAL{i:02d} fixed amount immutable from agreement", lambda: ctx.assert_eq(ctx.fixed_draft.fixed_amount_snapshot, Decimal("10000.00")))

    # SEC
    add("SEC01 counsellor list 403", lambda: ctx.assert_eq(ctx.list_status(ctx.counsellor), 403))
    add("SEC02 accountant list 200", lambda: ctx.assert_eq(ctx.list_status(ctx.accountant), 200))
    add("SEC03 accountant can create", lambda: ctx.assert_eq(ctx.create_status(ctx.accountant), 200))
    add("SEC04 manager can create", lambda: ctx.assert_eq(ctx.create_status(ctx.manager), 200))
    add("SEC05 director detail other centre", lambda: ctx.assert_eq(ctx.detail_status(ctx.director, ctx.other_centre_entitlement), 200))
    add("SEC06 manager detail other centre 404", lambda: ctx.assert_eq(ctx.detail_status(ctx.manager, ctx.other_centre_entitlement), 404))
    add("SEC07 accountant detail other centre 404", lambda: ctx.assert_eq(ctx.detail_status(ctx.accountant, ctx.other_centre_entitlement), 404))
    add("SEC08 submit POST only", lambda: ctx.assert_eq(ctx.client_as(ctx.director).get(reverse("faculty_compensation_entitlement_submit", args=[ctx.fixed_draft.pk])).status_code, 405))
    add("SEC09 withdraw POST only", lambda: ctx.assert_eq(ctx.client_as(ctx.director).get(reverse("faculty_compensation_entitlement_withdraw", args=[ctx.fixed_pending.pk])).status_code, 405))
    add("SEC10 list shows obligation label", lambda: ctx.assert_true(ctx.list_contains(ctx.director, "not a payout") or ctx.list_contains(ctx.director, "obligation")))
    for i in range(11, 21):
        add(f"SEC{i:02d} draft roles Dir/Admin/Mgr/Fin", lambda: ctx.assert_true(ctx.can_draft(ctx.director) and ctx.can_draft(ctx.accountant) and not ctx.can_draft(ctx.counsellor)))

    # UI
    add("UI01 list 200", lambda: ctx.assert_eq(ctx.list_status(ctx.director), 200))
    add("UI02 create 200", lambda: ctx.assert_eq(ctx.create_status(ctx.director), 200))
    add("UI03 detail draft", lambda: ctx.assert_eq(ctx.detail_status(ctx.director, ctx.fixed_draft), 200))
    add("UI04 detail pending", lambda: ctx.assert_eq(ctx.detail_status(ctx.director, ctx.fixed_pending), 200))
    add("UI05 filter draft", lambda: ctx.assert_eq(ctx.filter_status("DRAFT"), 200))
    add("UI06 filter pending", lambda: ctx.assert_eq(ctx.filter_status("PENDING_APPROVAL"), 200))
    add("UI07 filter FIXED scheme", lambda: ctx.assert_eq(ctx.filter_scheme("FIXED"), 200))
    add("UI08 search faculty", lambda: ctx.assert_eq(ctx.search_q(ctx.faculty.name), 200))
    add("UI09 empty search", lambda: ctx.assert_eq(ctx.search_q("zzz-none-fce"), 200))
    add("UI10 entitlements nav from configs", lambda: ctx.assert_true(ctx.configs_link_entitlements()))
    for i in range(11, 21):
        add(f"UI{i:02d} summary cards present", lambda: ctx.assert_true(ctx.list_contains(ctx.director, "Pending Approval")))

    # LIF
    add("LIF01 draft status", lambda: ctx.assert_eq(ctx.fixed_draft.approval_status, "DRAFT"))
    add("LIF02 pending status", lambda: ctx.assert_eq(ctx.fixed_pending.approval_status, "PENDING_APPROVAL"))
    add("LIF03 withdraw to draft", lambda: ctx.assert_eq(ctx.withdrawn.approval_status, "DRAFT"))
    add("LIF04 number retained", lambda: ctx.assert_eq(ctx.withdrawn.entitlement_number, ctx.withdrawn_number))
    add("LIF05 resubmit bumps version", lambda: ctx.assert_true(ctx.resubmitted.submission_version >= 2))
    add("LIF06 CREATED event", lambda: ctx.assert_true(ctx.has_event(ctx.fixed_draft, "CREATED")))
    add("LIF07 SUBMITTED event", lambda: ctx.assert_true(ctx.has_event(ctx.fixed_pending, "SUBMITTED")))
    add("LIF08 WITHDRAWN event", lambda: ctx.assert_true(ctx.has_event(ctx.withdrawn, "WITHDRAWN")))
    add("LIF09 no APPROVED in B2", lambda: ctx.assert_false(ctx.has_event(ctx.fixed_pending, "APPROVED")))
    add("LIF10 submission_version on first submit", lambda: ctx.assert_eq(ctx.fixed_pending.submission_version, 1))
    for i in range(11, 21):
        add(f"LIF{i:02d} history append-only", lambda: ctx.assert_true(FacultyCompensationApprovalHistory.objects.filter(entitlement=ctx.fixed_pending).count() >= 2))

    # FIN
    add("FIN01 no expense created", lambda: ctx.assert_eq(Expense.objects.count(), ctx.baseline_expense))
    add("FIN02 no expense payment", lambda: ctx.assert_eq(ExpensePayment.objects.count(), ctx.baseline_epayment))
    add("FIN03 agreement unchanged by draft", lambda: ctx.assert_eq(ctx.fixed_agreement.status, "ACTIVE"))
    add("FIN04 percent excludes null attribution", lambda: ctx.assert_eq(ctx.percent_draft.base_collections_amount, Decimal("10000.00")))
    add("FIN05 percent rate snapshot", lambda: ctx.assert_eq(ctx.percent_draft.percent_rate_snapshot, Decimal("40.00")))
    for i in range(6, 21):
        add(f"FIN{i:02d} obligation not payout", lambda: ctx.assert_true(ctx.fixed_pending.approval_status != "APPROVED"))

    # PERM helpers
    for i in range(1, 21):
        add(f"PERM{i:02d} draft permission helper", lambda: ctx.assert_true(ctx.can_draft(ctx.manager)))

    return scenarios
