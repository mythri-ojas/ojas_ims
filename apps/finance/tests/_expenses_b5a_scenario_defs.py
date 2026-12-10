"""Scenario registry for P018-B5A recurring expense acceptance matrix."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.urls import reverse

from apps.finance.models import (
    RecurringExpense,
    RecurringExpenseChangeHistory,
    RecurringExpenseOccurrence,
    RecurringExpenseSequence,
)


def build_b5_scenarios():
    reg: list[tuple[str, str, object]] = []
    seq = 0

    def add(title, fn):
        nonlocal seq
        seq += 1
        reg.append((f"B5-{seq:03d}", title, fn))

    finance_models = None

    def fm():
        nonlocal finance_models
        if finance_models is None:
            from apps import finance as finance_pkg

            finance_models = finance_pkg.models
        return finance_models

    # --- ARC: architecture / modules ---
    add(
        "ARC01 RecurringExpense model present",
        lambda ctx: ctx.assert_true(hasattr(fm(), "RecurringExpense")),
    )
    add(
        "ARC02 RecurringExpenseOccurrence model present",
        lambda ctx: ctx.assert_true(hasattr(fm(), "RecurringExpenseOccurrence")),
    )
    add(
        "ARC03 RecurringExpenseSequence model present",
        lambda ctx: ctx.assert_true(hasattr(fm(), "RecurringExpenseSequence")),
    )
    add(
        "ARC04 RecurringExpenseChangeHistory model present",
        lambda ctx: ctx.assert_true(hasattr(fm(), "RecurringExpenseChangeHistory")),
    )
    add(
        "ARC05 recurring_expenses service module",
        lambda ctx: ctx.assert_true(ctx.import_recurring_services()),
    )
    add(
        "ARC06 recurring_schedule module",
        lambda ctx: ctx.assert_true(ctx.import_recurring_schedule()),
    )
    add(
        "ARC07 allocate_recurring_number callable",
        lambda ctx: ctx.assert_true(ctx.has_allocate_recurring_number()),
    )
    add(
        "ARC08 get_scoped_recurring_expenses callable",
        lambda ctx: ctx.assert_true(ctx.has_scoped_recurring_queryset()),
    )
    add(
        "ARC09 recurring_summary_stats callable",
        lambda ctx: ctx.assert_true(ctx.has_recurring_summary_stats()),
    )
    add(
        "ARC10 VirtualOccurrence dataclass import",
        lambda ctx: ctx.assert_true(ctx.has_virtual_occurrence()),
    )
    add(
        "ARC11 migration 0018 depends on 0017",
        lambda ctx: ctx.assert_migration_depends(
            "finance",
            "0018_recurring_expense_foundation",
            "finance",
            "0017_expense_payment_foundation",
        ),
    )
    add(
        "ARC12 recurring_listing module import",
        lambda ctx: ctx.assert_true(ctx.import_recurring_listing()),
    )

    # --- MOD: model fields ---
    for field in (
        "recurring_number",
        "centre",
        "centre_code_snapshot",
        "centre_name_snapshot",
        "category",
        "category_name_snapshot",
        "category_code_snapshot",
        "title",
        "description",
        "vendor_name",
        "vendor_contact",
        "amount_type",
        "expected_amount",
        "frequency",
        "custom_interval_days",
        "schedule_anchor_date",
        "start_date",
        "end_date",
        "next_due_date",
        "status",
        "created_by",
        "updated_by",
        "created_at",
        "updated_at",
    ):
        add(
            f"MOD RecurringExpense field {field}",
            lambda ctx, field=field: ctx.assert_model_field(RecurringExpense, field),
        )

    for field in ("year", "next_value", "created_at", "updated_at"):
        add(
            f"MOD RecurringExpenseSequence field {field}",
            lambda ctx, field=field: ctx.assert_model_field(RecurringExpenseSequence, field),
        )

    for field in (
        "recurring",
        "period_key",
        "series_index",
        "due_date",
        "original_due_date",
        "expected_amount_snapshot",
        "status",
        "expense",
        "actual_amount",
        "amount_deviation_reason",
        "generated_by",
        "generated_at",
        "skipped_by",
        "skipped_at",
        "skip_reason",
        "created_at",
        "updated_at",
    ):
        add(
            f"MOD RecurringExpenseOccurrence field {field}",
            lambda ctx, field=field: ctx.assert_model_field(RecurringExpenseOccurrence, field),
        )

    for field in (
        "recurring",
        "event_type",
        "actor",
        "acted_at",
        "reason",
        "from_status",
        "to_status",
        "pause_start_date",
        "pause_end_date",
        "config_before",
        "config_after",
        "idempotency_key",
    ):
        add(
            f"MOD RecurringExpenseChangeHistory field {field}",
            lambda ctx, field=field: ctx.assert_model_field(RecurringExpenseChangeHistory, field),
        )

    for choice in RecurringExpense.AmountType:
        add(
            f"MOD amount_type choice {choice.value}",
            lambda ctx, choice=choice: ctx.assert_in(
                choice.value, [c.value for c in RecurringExpense.AmountType]
            ),
        )

    for choice in RecurringExpense.Frequency:
        add(
            f"MOD frequency choice {choice.value}",
            lambda ctx, choice=choice: ctx.assert_in(
                choice.value, [c.value for c in RecurringExpense.Frequency]
            ),
        )

    for choice in RecurringExpense.Status:
        add(
            f"MOD template status choice {choice.value}",
            lambda ctx, choice=choice: ctx.assert_in(
                choice.value, [c.value for c in RecurringExpense.Status]
            ),
        )

    for choice in RecurringExpenseOccurrence.Status:
        add(
            f"MOD occurrence status choice {choice.value}",
            lambda ctx, choice=choice: ctx.assert_in(
                choice.value, [c.value for c in RecurringExpenseOccurrence.Status]
            ),
        )

    for choice in RecurringExpenseChangeHistory.EventType:
        add(
            f"MOD history event {choice.value}",
            lambda ctx, choice=choice: ctx.assert_in(
                choice.value, [c.value for c in RecurringExpenseChangeHistory.EventType]
            ),
        )

    # --- UI routes ---
    add(
        "UI recurring list route",
        lambda ctx: ctx.assert_true(reverse("recurring_expense_list").endswith("/expenses/recurring/")),
    )
    add(
        "UI recurring create route",
        lambda ctx: ctx.assert_regex(reverse("recurring_expense_create"), r"/expenses/recurring/new/"),
    )
    add(
        "UI recurring detail route",
        lambda ctx: ctx.assert_regex(
            reverse("recurring_expense_detail", kwargs={"pk": 3}),
            r"/expenses/recurring/3/",
        ),
    )
    add(
        "UI recurring edit route",
        lambda ctx: ctx.assert_regex(
            reverse("recurring_expense_edit", kwargs={"pk": 3}),
            r"/expenses/recurring/3/edit/",
        ),
    )
    add(
        "UI recurring pause route",
        lambda ctx: ctx.assert_regex(
            reverse("recurring_expense_pause", kwargs={"pk": 3}),
            r"/expenses/recurring/3/pause/",
        ),
    )
    add(
        "UI recurring resume route",
        lambda ctx: ctx.assert_regex(
            reverse("recurring_expense_resume", kwargs={"pk": 3}),
            r"/expenses/recurring/3/resume/",
        ),
    )
    add(
        "UI recurring skip route",
        lambda ctx: ctx.assert_regex(
            reverse("recurring_occurrence_skip", kwargs={"pk": 3}),
            r"/expenses/recurring/3/skip/",
        ),
    )
    add(
        "UI recurring generate route",
        lambda ctx: ctx.assert_regex(
            reverse("recurring_occurrence_generate", kwargs={"pk": 3}),
            r"/expenses/recurring/3/generate/",
        ),
    )

    # --- PER: permission matrix ---
    per_matrix = (
        ("director", "view", True),
        ("director", "create", True),
        ("director", "generate", True),
        ("director", "manage", True),
        ("director", "skip", True),
        ("admin", "view", True),
        ("admin", "create", True),
        ("admin", "generate", True),
        ("admin", "manage", True),
        ("admin", "skip", True),
        ("manager", "view", True),
        ("manager", "create", True),
        ("manager", "generate", True),
        ("manager", "manage", False),
        ("manager", "skip", False),
        ("finance", "view", True),
        ("finance", "create", True),
        ("finance", "generate", True),
        ("finance", "manage", False),
        ("finance", "skip", False),
        ("counsellor", "view", False),
        ("counsellor", "create", False),
        ("counsellor", "generate", False),
        ("counsellor", "manage", False),
        ("counsellor", "skip", False),
    )
    for role, perm, expected in per_matrix:
        add(
            f"PER {perm} {role}={expected}",
            lambda ctx, role=role, perm=perm, expected=expected: ctx.assert_recurring_perm(
                role, perm, expected
            ),
        )

    recurring_flags = (
        "can_view_recurring_expenses",
        "can_create_recurring_expenses",
        "can_generate_recurring_expense",
        "can_manage_recurring_expense_config",
        "can_skip_recurring_occurrence",
    )
    for role in ("director", "admin", "manager", "finance", "counsellor"):
        for flag in recurring_flags:
            add(
                f"PER flag {flag} on {role}",
                lambda ctx, role=role, flag=flag: ctx.assert_recurring_permission_flag(role, flag),
            )

    # --- SCH: schedule ---
    add(
        "SCH leap-year Jan31 Feb29 Mar31",
        lambda ctx: ctx.run_sch("leap_year_month_end"),
    )
    add("SCH quarterly period dates", lambda ctx: ctx.run_sch("quarterly"))
    add("SCH annual period dates", lambda ctx: ctx.run_sch("annual"))
    add("SCH half-yearly period dates", lambda ctx: ctx.run_sch("half_yearly"))
    add("SCH custom interval periods", lambda ctx: ctx.run_sch("custom"))
    add("SCH monthly iter first three", lambda ctx: ctx.run_sch("monthly_three"))
    add("SCH preview_schedule length", lambda ctx: ctx.run_sch("preview_six"))
    add("SCH period_key monthly format", lambda ctx: ctx.run_sch("period_key_monthly"))
    add("SCH period_key quarterly format", lambda ctx: ctx.run_sch("period_key_quarterly"))
    add("SCH months_for_frequency monthly", lambda ctx: ctx.run_sch("months_monthly"))
    add("SCH months_for_frequency quarterly", lambda ctx: ctx.run_sch("months_quarterly"))
    add("SCH months_for_frequency half_yearly", lambda ctx: ctx.run_sch("months_half"))
    add("SCH months_for_frequency annually", lambda ctx: ctx.run_sch("months_annual"))
    add("SCH first_due on or after start", lambda ctx: ctx.run_sch("first_due"))
    add("SCH quantize_money two decimals", lambda ctx: ctx.run_sch("quantize"))

    for anchor_day in range(28, 32):
        add(
            f"SCH Feb anchor day {anchor_day}",
            lambda ctx, anchor_day=anchor_day: ctx.assert_feb_anchor_day(anchor_day),
        )

    for month in range(1, 13):
        add(
            f"SCH anchor day 15 month {month}",
            lambda ctx, month=month: ctx.assert_anchor_mid_month(month),
        )

    # --- GEN: generation services ---
    gen_cases = [
        ("REC number increments sequence", "numbering"),
        ("generate draft no payment", "generate_draft"),
        ("duplicate generation idempotent", "duplicate"),
        ("variable needs actual_amount", "variable_amount"),
        ("fixed deviation needs reason", "fixed_deviation"),
        ("skip blocks regeneration", "skip_block"),
        ("paused blocks eligible generate", "paused_block"),
        ("list eligible virtual occurrences", "list_eligible"),
        ("missed occurrences visible", "missed_visible"),
        ("generate sets occurrence generated", "occ_generated"),
        ("generate links expense draft", "expense_draft"),
        ("idempotent skip materialize", "skip_idem"),
        ("retire template", "retire"),
        ("custom frequency template", "custom_template"),
        ("half-yearly template schedule", "half_template"),
        ("quarterly template schedule", "quarter_template"),
        ("annual template schedule", "annual_template"),
        ("allocate number format REC", "alloc_format"),
    ]
    for title, action in gen_cases:
        add(f"GEN {title}", lambda ctx, action=action: ctx.run_service(action))

    # --- LIF: lifecycle ---
    lif_cases = [
        ("pause active template", "pause"),
        ("resume paused template", "resume"),
        ("revise expected amount", "revise"),
        ("revision history config snapshots", "revise_history"),
        ("created history on template", "created_history"),
        ("pause history event", "pause_history"),
        ("skip writes skip_reason", "skip_reason"),
        ("retire clears next_due", "retire_due"),
    ]
    for title, action in lif_cases:
        add(f"LIF {title}", lambda ctx, action=action: ctx.run_lif(action))

    # --- FIN: financial separation ---
    fin_cases = [
        ("generate zero payments", "no_payment"),
        ("draft has no expense_number", "no_exp_number"),
        ("funding ORG_OBLIGATION", "org_obligation"),
        ("revision preserves generated amount", "revision_snapshot"),
        ("reject keeps occurrence link", "reject_link"),
        ("submit assigns expense number", "submit_number"),
        ("approve does not mutate template amount", "approve_template"),
        ("occurrence expected snapshot at generate", "occ_snapshot"),
        ("template not a liability row", "template_not_expense"),
        ("payment separate from template", "pay_separate"),
        ("outstanding after partial", "outstanding_partial"),
        ("reverse reopens outstanding", "reverse_outstanding"),
    ]
    for title, action in fin_cases:
        add(f"FIN {title}", lambda ctx, action=action: ctx.run_fin(action))

    # --- REG: register / listing ---
    reg_cases = [
        ("summary stats keys", "stats_keys"),
        ("director list scoped both centres", "scope_director"),
        ("manager list centre a only", "scope_manager"),
        ("stats after templates", "stats_counts"),
        ("due classification helper", "due_class"),
        ("template due classification none when retired", "due_retired"),
    ]
    for title, action in reg_cases:
        add(f"REG {title}", lambda ctx, action=action: ctx.run_reg(action))

    # --- SEC: security / isolation ---
    sec_cases = [
        ("manager centre b detail 404", "detail_iso"),
        ("counsellor list 403", "counsellor_list"),
        ("GET generate does not persist", "get_no_persist"),
        ("manager pause 403", "mgr_pause"),
        ("finance skip blocked service", "fin_skip"),
        ("can_access recurring centre", "access_check"),
    ]
    for title, action in sec_cases:
        add(f"SEC {title}", lambda ctx, action=action: ctx.run_sec(action))

    # --- HTTP ---
    http_cases = [
        ("director list 200", "list_dir"),
        ("director create form 200", "create_form"),
        ("manager detail own centre 200", "detail_mgr"),
        ("director post create redirect", "post_create"),
        ("generate GET form 200", "generate_get"),
        ("counsellor create 403", "counsellor_create"),
        ("anonymous list redirect login", "anon_list"),
        ("admin pause form 200", "admin_pause"),
    ]
    for title, action in http_cases:
        add(f"HTTP {title}", lambda ctx, action=action: ctx.run_http(action))

    # --- E2E workflows ---
    e2e_cases = [
        ("E2E rent generate submit approve partial final reverse", "rent_pay_reverse"),
        ("E2E generate submit approve full pay", "rent_full_pay"),
        ("E2E skip pause resume generate", "lif_gen"),
        ("E2E variable amount generate pay", "variable_e2e"),
        ("E2E deviation reason generate", "deviation_e2e"),
        ("E2E reject occurrence still generated", "reject_occ"),
        ("E2E retire blocks new generate", "retire_block"),
        ("E2E revision then new period amount", "revise_new_period"),
        ("E2E idempotent double generate", "idem_gen"),
        ("E2E stats after generation", "stats_e2e"),
    ]
    for title, action in e2e_cases:
        add(f"workflow {title}", lambda ctx, action=action: ctx.run_e2e(action))

    for i, amount in enumerate(
        [Decimal("34300.00"), Decimal("1000.00"), Decimal("99999.99")]
        + [Decimal(f"{5000 + n}.00") for n in range(15, 55)],
        start=1,
    ):
        add(
            f"FIN fixed template amount {i}",
            lambda ctx, amount=amount: ctx.assert_fixed_template_amount(amount),
        )

    return reg


B5_SCENARIOS = build_b5_scenarios()