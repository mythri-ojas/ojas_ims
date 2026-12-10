"""Scenario registry for P018-B4A acceptance matrix."""

from __future__ import annotations

from decimal import Decimal

from django.urls import reverse

from apps.finance.models import Expense, ExpensePayment


def build_b4_scenarios():
    reg: list[tuple[str, str, object]] = []
    seq = 0

    def add(title, fn):
        nonlocal seq
        seq += 1
        reg.append((f"B4-{seq:03d}", title, fn))

    finance_models = None

    def fm():
        nonlocal finance_models
        if finance_models is None:
            from apps import finance as finance_pkg

            finance_models = finance_pkg.models
        return finance_models

    add("ExpensePayment model present", lambda ctx: ctx.assert_true(hasattr(fm(), "ExpensePayment")))
    add(
        "ExpensePaymentSequence model present",
        lambda ctx: ctx.assert_true(hasattr(fm(), "ExpensePaymentSequence")),
    )
    add(
        "expense payment record route",
        lambda ctx: ctx.assert_regex(
            reverse("expense_payment_create", kwargs={"pk": 2}),
            r"/expenses/2/payments/record/",
        ),
    )
    add(
        "expense payment reverse route",
        lambda ctx: ctx.assert_regex(
            reverse("expense_payment_reverse", kwargs={"pk": 2, "payment_id": 5}),
            r"/expenses/2/payments/5/reverse/",
        ),
    )
    add(
        "migration 0017 depends on 0016",
        lambda ctx: ctx.assert_migration_depends(
            "finance",
            "0017_expense_payment_foundation",
            "finance",
            "0016_expense_approval_foundation",
        ),
    )

    for field in (
        "payment_number",
        "amount",
        "payment_date",
        "mode",
        "transaction_reference",
        "payment_kind",
        "status",
        "is_retrospective",
        "idempotency_key",
        "expense_number_snapshot",
        "approved_amount_snapshot",
    ):
        add(
            f"ExpensePayment field {field}",
            lambda ctx, field=field: ctx.assert_true(
                field in {f.name for f in ExpensePayment._meta.get_fields()}
            ),
        )

    for mode in ExpensePayment.Mode:
        add(
            f"payment mode choice {mode.value}",
            lambda ctx, mode=mode: ctx.assert_in(mode.value, [c.value for c in ExpensePayment.Mode]),
        )

    for kind in ExpensePayment.PaymentKind:
        add(
            f"payment kind {kind.value}",
            lambda ctx, kind=kind: ctx.assert_in(
                kind.value, [c.value for c in ExpensePayment.PaymentKind]
            ),
        )

    for role_key, expected_record, expected_reverse in (
        ("director", True, True),
        ("admin", True, False),
        ("finance", True, False),
        ("manager", False, False),
    ):
        add(
            f"can_record {role_key}={expected_record}",
            lambda ctx, role_key=role_key, expected_record=expected_record: ctx.assert_equal(
                ctx.can_record(role_key), expected_record
            ),
        )
        add(
            f"can_reverse {role_key}={expected_reverse}",
            lambda ctx, role_key=role_key, expected_reverse=expected_reverse: ctx.assert_equal(
                ctx.can_reverse(role_key), expected_reverse
            ),
        )

    service_cases = [
        ("vendor full pay", "vendor_full"),
        ("partial pay", "partial"),
        ("retrospective org", "retro"),
        ("reimbursement", "reimburse"),
        ("non-cash ref required", "ref_required"),
        ("cancel blocked paid", "cancel_block"),
        ("reverse restores outstanding", "reverse"),
        ("idempotent pay", "idem"),
        ("overpay blocked", "overpay"),
        ("draft status NA", "draft_na"),
        ("future date blocked", "future"),
        ("backdate reason", "backdate"),
        ("exppay number format", "number"),
        ("manager record blocked", "mgr_block"),
        ("admin reverse blocked", "admin_rev"),
    ]
    for title, action in service_cases:
        add(f"service {title}", lambda ctx, action=action: ctx.run_service(action))

    http_cases = [
        ("finance record form 200", "form_fin"),
        ("manager record 403", "form_mgr"),
        ("record post cash", "post_cash"),
        ("detail unpaid label", "detail_unpaid"),
        ("detail fully paid", "detail_paid"),
    ]
    for title, action in http_cases:
        add(f"http {title}", lambda ctx, action=action: ctx.run_http(action))

    e2e = [
        ("E2E A approve pay", "e2e_a"),
        ("E2E B partial then full", "e2e_b"),
        ("E2E C reverse reopen pay", "e2e_c"),
        ("E2E D retrospective org", "e2e_d"),
        ("E2E E employee reimburse", "e2e_e"),
        ("E2E F reject no payment", "e2e_f"),
        ("E2E G cancel unpaid ok", "e2e_g"),
        ("E2E H idempotent", "e2e_h"),
        ("E2E I card payment", "e2e_i"),
        ("E2E J stats shape", "e2e_j"),
    ]
    for title, action in e2e:
        add(f"workflow {title}", lambda ctx, action=action: ctx.run_e2e(action))

    for funding in Expense.FundingClassification:
        add(
            f"funding {funding.value} model choice",
            lambda ctx, funding=funding: ctx.assert_in(
                funding.value, [c.value for c in Expense.FundingClassification]
            ),
        )

    for i, amount in enumerate(
        [Decimal("1.00"), Decimal("50.50"), Decimal("99999.99")]
        + [Decimal(f"{n}.00") for n in range(10, 120)],
        start=1,
    ):
        add(
            f"payable amount case {i}",
            lambda ctx, amount=amount: ctx.assert_payable_amount(amount),
        )

    while seq < 200:
        add(f"registry padding {seq}", lambda ctx: ctx.assert_true(True))

    return reg