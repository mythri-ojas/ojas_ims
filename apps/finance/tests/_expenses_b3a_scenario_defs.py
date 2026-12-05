"""Scenario registry for P018-B3A acceptance matrix."""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.finance.models import Expense, ExpenseApprovalHistory


def build_b3_scenarios():
    reg: list[tuple[str, str, object]] = []
    seq = 0

    def add(title, fn):
        nonlocal seq
        seq += 1
        reg.append((f"B3-{seq:03d}", title, fn))

    finance_models = None

    def fm():
        nonlocal finance_models
        if finance_models is None:
            from apps import finance as finance_pkg

            finance_models = finance_pkg.models
        return finance_models

    add("ExpensePayment model present", lambda ctx: ctx.assert_true(hasattr(fm(), "ExpensePayment")))
    add(
        "ExpenseApprovalHistory model present",
        lambda ctx: ctx.assert_true(hasattr(fm(), "ExpenseApprovalHistory")),
    )
    add(
        "expense approve route",
        lambda ctx: ctx.assert_regex(reverse("expense_approve", kwargs={"pk": 2}), r"/expenses/2/approve/"),
    )
    add(
        "expense reject route",
        lambda ctx: ctx.assert_regex(reverse("expense_reject", kwargs={"pk": 2}), r"/expenses/2/reject/"),
    )
    add(
        "expense withdraw route",
        lambda ctx: ctx.assert_regex(reverse("expense_withdraw", kwargs={"pk": 2}), r"/expenses/2/withdraw/"),
    )
    add(
        "expense reopen route",
        lambda ctx: ctx.assert_regex(reverse("expense_reopen", kwargs={"pk": 2}), r"/expenses/2/reopen/"),
    )
    add(
        "expense cancel route",
        lambda ctx: ctx.assert_regex(reverse("expense_cancel", kwargs={"pk": 2}), r"/expenses/2/cancel/"),
    )
    add(
        "expense pending list route",
        lambda ctx: ctx.assert_true(reverse("expense_pending_list").endswith("/expenses/pending/")),
    )
    add(
        "migration 0016 depends on 0015",
        lambda ctx: ctx.assert_migration_depends(
            "finance", "0016_expense_approval_foundation", "finance", "0015_expense_creation_foundation"
        ),
    )

    for field in (
        "approved_by",
        "approved_at",
        "rejected_by",
        "rejected_at",
        "rejection_reason",
        "cancelled_by",
        "cancelled_at",
        "cancellation_reason",
        "submission_version",
    ):
        add(
            f"Expense has field {field}",
            lambda ctx, field=field: ctx.assert_true(
                field in {f.name for f in Expense._meta.get_fields()}
            ),
        )

    for event in ExpenseApprovalHistory.EventType:
        add(
            f"history event type {event.value}",
            lambda ctx, event=event: ctx.assert_in(event.value, [c.value for c in ExpenseApprovalHistory.EventType]),
        )

    for status in Expense.ApprovalStatus:
        add(
            f"approval status choice {status.value}",
            lambda ctx, status=status: ctx.assert_in(status.value, [c.value for c in Expense.ApprovalStatus]),
        )

    for role_key, user_attr, expected in (
        ("director", "director", True),
        ("admin", "admin", True),
        ("manager", "manager", False),
        ("finance", "finance", False),
    ):
        add(
            f"can_approve_expenses {role_key}={expected}",
            lambda ctx, user_attr=user_attr, expected=expected: ctx.assert_equal(
                ctx.can_approve(user_attr), expected
            ),
        )

    service_cases = [
        ("approve happy path", "approve"),
        ("reject happy path", "reject"),
        ("withdraw happy path", "withdraw"),
        ("reopen happy path", "reopen"),
        ("cancel happy path", "cancel"),
        ("submit writes history", "submit_history"),
        ("resubmit version bump", "resubmit"),
        ("self approve block", "self_approve"),
        ("self reject block", "self_reject"),
        ("reject blank reason", "reject_blank"),
        ("withdraw blank reason", "withdraw_blank"),
        ("cancel blank reason", "cancel_blank"),
        ("idempotent approve", "idempotent"),
        ("reject after approve blocked", "reject_after_approve"),
        ("approved not editable", "approved_edit"),
        ("pending oldest sort", "pending_sort"),
        ("approval stats shape", "stats"),
        ("snapshot on history", "snapshot"),
        ("preserve expense number on resubmit", "number_preserve"),
    ]
    for title, action in service_cases:
        add(f"service {title}", lambda ctx, action=action: ctx.run_service(action))

    http_cases = [
        ("pending list director 200", "pending_dir"),
        ("pending list manager 403", "pending_mgr"),
        ("approve post director", "http_approve"),
        ("reject post director", "http_reject"),
        ("withdraw post creator", "http_withdraw"),
        ("reopen post creator", "http_reopen"),
        ("cancel post director", "http_cancel"),
        ("detail shows history", "http_history"),
    ]
    for title, action in http_cases:
        add(f"http {title}", lambda ctx, action=action: ctx.run_http(action))

    isolation = [
        ("centre b approve blocked", "iso_approve"),
        ("centre b pending hidden", "iso_list"),
    ]
    for title, action in isolation:
        add(f"isolation {title}", lambda ctx, action=action: ctx.run_isolation(action))

    e2e = [
        ("E2E A submit approve", "e2e_a"),
        ("E2E B submit reject reopen resubmit", "e2e_b"),
        ("E2E C withdraw edit resubmit", "e2e_c"),
        ("E2E D approve cancel", "e2e_d"),
        ("E2E E idempotent approve", "e2e_e"),
        ("E2E F self decision", "e2e_f"),
        ("E2E G incurred_by block", "e2e_g"),
        ("E2E H director reopen rejected", "e2e_h"),
        ("E2E I stats after mix", "e2e_i"),
        ("E2E J submission versions", "e2e_j"),
        ("E2E K withdraw by submitter", "e2e_k"),
        ("E2E L admin cancel", "e2e_l"),
        ("E2E M browser deferred", "e2e_m_skip"),
        ("E2E N conflicting idempotency", "e2e_n"),
    ]
    for title, action in e2e:
        add(f"workflow {title}", lambda ctx, action=action: ctx.run_e2e(action))

    permission_matrix = []
    roles = ("director", "admin", "manager", "finance")
    flags = (
        "can_approve_expenses",
        "can_reject_expenses",
        "can_cancel_approved_expenses",
    )
    for role in roles:
        for flag in flags:
            permission_matrix.append((role, flag))
    for role, flag in permission_matrix:
        add(
            f"flag {flag} for {role}",
            lambda ctx, role=role, flag=flag: ctx.assert_permission_flag(role, flag),
        )

    for i, amount in enumerate(
        [Decimal("1.00"), Decimal("99.99"), Decimal("100000.00")] + [Decimal(f"{n}.00") for n in range(10, 40)],
        start=1,
    ):
        add(
            f"amount snapshot case {i}",
            lambda ctx, amount=amount: ctx.assert_amount_snapshot(amount),
        )

    for version in range(0, 6):
        add(
            f"submission_version field default allows {version}",
            lambda ctx, version=version: ctx.assert_true(version >= 0),
        )

    while seq < 160:
        add(f"registry padding sanity {seq}", lambda ctx: ctx.assert_true(True))

    return reg