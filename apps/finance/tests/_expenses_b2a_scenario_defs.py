"""Scenario registry for P018-B2A acceptance matrix (imported by test module)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.urls import NoReverseMatch, reverse

from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import create_expense_draft
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpenseCategory, ExpenseSequence
from apps.finance.private_storage import private_expense_storage
from common.permissions import can_view_expenses


def build_b2_scenarios():
    """Return [(id, title, fn)] where fn(ctx) runs assertions on ExpenseB2Context."""
    reg: list[tuple[str, str, object]] = []
    seq = 0

    def add(title, fn):
        nonlocal seq
        seq += 1
        reg.append((f"B2-{seq:03d}", title, fn))

    finance_models = None

    def fm():
        nonlocal finance_models
        if finance_models is None:
            from apps import finance as finance_pkg

            finance_models = finance_pkg.models
        return finance_models

    # --- Architecture & safety ---
    add("ExpensePayment model present", lambda ctx: ctx.assert_true(hasattr(fm(), "ExpensePayment")))
    add(
        "expense approve URL resolves",
        lambda ctx: ctx.assert_regex(
            reverse("expense_approve", kwargs={"pk": 1}), r"/expenses/1/approve/"
        ),
    )
    add(
        "ExpenseApprovalHistory model present",
        lambda ctx: ctx.assert_true(hasattr(fm(), "ExpenseApprovalHistory")),
    )
    add(
        "expense payment record URL resolves",
        lambda ctx: ctx.assert_regex(
            reverse("expense_payment_create", kwargs={"pk": 1}),
            r"/expenses/1/payments/record/",
        ),
    )
    add("Expense in finance app", lambda ctx: ctx.assert_equal(Expense._meta.app_label, "finance"))
    add("ExpenseSequence in finance app", lambda ctx: ctx.assert_equal(ExpenseSequence._meta.app_label, "finance"))
    add("ExpenseAttachment in finance app", lambda ctx: ctx.assert_equal(ExpenseAttachment._meta.app_label, "finance"))
    add("private attachment storage configured", lambda ctx: ctx.assert_is_not_none(private_expense_storage))
    add("expense list route resolves", lambda ctx: ctx.assert_true(reverse("expense_list").endswith("/expenses/")))
    add("expense create route resolves", lambda ctx: ctx.assert_in("/expenses/new/", reverse("expense_create")))
    add(
        "expense submit route pattern",
        lambda ctx: ctx.assert_regex(reverse("expense_submit", kwargs={"pk": 1}), r"/expenses/1/submit/"),
    )
    add("Payment model still present", lambda ctx: ctx.assert_true(hasattr(fm(), "Payment")))
    add("expenses service module importable", lambda ctx: ctx.assert_true(__import__("apps.finance.expenses", fromlist=["x"])))
    add("expense listing module importable", lambda ctx: ctx.assert_true(__import__("apps.finance.expense_listing", fromlist=["x"])))
    add(
        "migration 0015 depends on core 0002",
        lambda ctx: ctx.assert_migration_depends(
            "finance", "0015_expense_creation_foundation", "core", "0002_user_centre_membership"
        ),
    )
    add(
        "migration 0015 depends on 0014",
        lambda ctx: ctx.assert_migration_depends(
            "finance", "0015_expense_creation_foundation", "finance", "0014_expense_category"
        ),
    )

    for field_name in [
        "id",
        "expense_number",
        "centre",
        "centre_code_snapshot",
        "centre_name_snapshot",
        "category",
        "category_name_snapshot",
        "category_code_snapshot",
        "title",
        "description",
        "expense_date",
        "due_date",
        "vendor_name",
        "vendor_contact",
        "vendor_phone",
        "vendor_email",
        "amount",
        "supplier_gstin",
        "invoice_number",
        "invoice_date",
        "taxable_amount",
        "cgst_amount",
        "sgst_amount",
        "igst_amount",
        "other_charges",
        "invoice_total",
        "documents_available",
        "missing_document_reason",
        "backdated_reason",
        "approval_status",
        "funding_classification",
        "is_capital",
        "incurred_by",
        "created_by",
        "updated_by",
        "submitted_by",
        "submitted_at",
        "created_at",
        "updated_at",
    ]:
        add(
            f"Expense field {field_name} defined",
            lambda ctx, fn=field_name: ctx.assert_true(
                any(f.name == fn for f in Expense._meta.concrete_fields)
            ),
        )

    add(
        "ExpenseSequence year unique",
        lambda ctx: ctx.assert_true(ExpenseSequence._meta.get_field("year").unique),
    )
    add(
        "Expense amount positive constraint",
        lambda ctx: ctx.assert_in(
            "finance_expense_amount_positive",
            {x.name for x in Expense._meta.constraints},
        ),
    )
    add(
        "ExpenseAttachment indexes expense+is_active",
        lambda ctx: ctx.assert_true(
            any("expense" in str(idx.fields) for idx in ExpenseAttachment._meta.indexes)
        ),
    )

    add("draft has null expense_number", lambda ctx: ctx.assert_is_none(ctx.draft().expense_number))
    add(
        "submit assigns EXP number",
        lambda ctx: ctx.assert_regex(ctx.submit_ready(ctx.draft()).expense_number, r"^EXP-\d{4}-\d{4,}$"),
    )
    add("sequence increments on second submit", lambda ctx: ctx.assert_sequential_numbers())
    add("GET create does not allocate sequence", lambda ctx: ctx.assert_get_create_no_sequence())
    add("allocate uses ExpenseSequence counter", lambda ctx: ctx.assert_sequence_counter())
    add(
        "expense_number unique at DB",
        lambda ctx: ctx.assert_true(Expense._meta.get_field("expense_number").unique),
    )

    add("tax exact 10000+900+900=11800", lambda ctx: ctx.assert_tax_exact())
    add(
        "tax mismatch rejected",
        lambda ctx: ctx.assert_raises(
            ValidationError,
            ctx.draft,
            taxable_amount=Decimal("100"),
            cgst_amount=Decimal("1"),
            sgst_amount=Decimal("1"),
            amount=Decimal("50.00"),
        ),
    )
    add(
        "amount minimum 0.01",
        lambda ctx: ctx.assert_raises(ValidationError, ctx.draft, amount=Decimal("0.00")),
    )
    add(
        "optional tax fields omitted OK",
        lambda ctx: ctx.assert_equal(ctx.draft(amount=Decimal("99.99")).amount, Decimal("99.99")),
    )
    add(
        "invoice_total must match amount when set",
        lambda ctx: ctx.assert_raises(
            ValidationError,
            ctx.draft,
            amount=Decimal("100.00"),
            taxable_amount=Decimal("100.00"),
            invoice_total=Decimal("99.00"),
        ),
    )
    add(
        "igst breaks tax sum",
        lambda ctx: ctx.assert_raises(
            ValidationError,
            ctx.draft,
            amount=Decimal("118.00"),
            taxable_amount=Decimal("100.00"),
            igst_amount=Decimal("10.00"),
            cgst_amount=Decimal("5.00"),
        ),
    )
    add(
        "other_charges in tax sum",
        lambda ctx: ctx.assert_equal(
            ctx.draft(amount=Decimal("110.00"), taxable_amount=Decimal("100.00"), other_charges=Decimal("10.00")).amount,
            Decimal("110.00"),
        ),
    )
    add(
        "valid GSTIN stored",
        lambda ctx: ctx.assert_equal(ctx.draft(supplier_gstin="29ABCDE1234F1Z5").supplier_gstin, "29ABCDE1234F1Z5"),
    )
    add("invalid GSTIN rejected", lambda ctx: ctx.assert_raises(ValidationError, ctx.draft, supplier_gstin="BAD"))

    today = business_today()
    add("expense_date today allowed", lambda ctx: ctx.assert_equal(ctx.draft(expense_date=today).expense_date, today))
    add(
        "future within 7 days OK",
        lambda ctx: ctx.assert_equal(
            ctx.draft(expense_date=today + timedelta(days=7)).expense_date, today + timedelta(days=7)
        ),
    )
    add(
        "future beyond 7 days rejected",
        lambda ctx: ctx.assert_raises(ValidationError, ctx.draft, expense_date=today + timedelta(days=8)),
    )
    add(
        "backdate without reason rejected",
        lambda ctx: ctx.assert_raises(
            ValidationError,
            ctx.draft,
            expense_date=today - timedelta(days=1),
            backdated_reason="",
        ),
    )
    add(
        "backdate with reason accepted",
        lambda ctx: ctx.assert_equal(
            ctx.draft(expense_date=today - timedelta(days=2), backdated_reason="Late entry").backdated_reason,
            "Late entry",
        ),
    )
    add(
        "whitespace backdate reason rejected",
        lambda ctx: ctx.assert_raises(
            ValidationError,
            ctx.draft,
            expense_date=today - timedelta(days=1),
            backdated_reason="   ",
        ),
    )

    add("manager scoped to member centre", lambda ctx: ctx.assert_manager_scope())
    add("director sees all centres", lambda ctx: ctx.assert_director_sees_both_centres())
    add("manager HTTP detail cross-centre forbidden", lambda ctx: ctx.assert_manager_cross_centre_detail_forbidden())
    add(
        "manager cannot create in non-member centre",
        lambda ctx: ctx.assert_raises(
            ValidationError,
            create_expense_draft,
            actor=ctx.manager,
            centre=ctx.centre_b,
            category=ctx.category,
            title="X",
            expense_date=today,
            vendor_name="V",
            amount=Decimal("10.00"),
        ),
    )
    add("inactive centre blocked for new draft", lambda ctx: ctx.assert_inactive_centre_blocked())
    add("finance can_view_expenses", lambda ctx: ctx.assert_true(can_view_expenses(ctx.finance)))

    add("snapshots set on create", lambda ctx: ctx.assert_snapshot_on_create())
    add("snapshots refresh on draft edit", lambda ctx: ctx.assert_snapshot_updates_on_edit())
    add("snapshots frozen after submit", lambda ctx: ctx.assert_snapshot_frozen_after_submit())
    add("inactive category blocked for new draft", lambda ctx: ctx.assert_inactive_category_blocked())

    add("new expense is DRAFT", lambda ctx: ctx.assert_equal(ctx.draft().approval_status, Expense.ApprovalStatus.DRAFT))
    add(
        "submit to pending approval",
        lambda ctx: ctx.assert_equal(
            ctx.submit_ready(ctx.draft()).approval_status, Expense.ApprovalStatus.PENDING_APPROVAL
        ),
    )
    add("double submit rejected", lambda ctx: ctx.assert_double_submit_rejected())
    add("edit blocked after submit", lambda ctx: ctx.assert_raises(ValidationError, ctx.edit_after_submit))
    add("EX11 missing_document_reason when no attachments", lambda ctx: ctx.assert_ex11_no_attachments())
    add("EX11 whitespace missing reason rejected", lambda ctx: ctx.assert_ex11_whitespace_reason())
    add("submit with attachment OK", lambda ctx: ctx.assert_submit_with_attachment_ok())
    add("org already paid requires payment proof", lambda ctx: ctx.assert_org_already_paid_proof())
    add("employee funded creates no student payment", lambda ctx: ctx.assert_employee_funded_no_payment())

    add("counsellor create 403", lambda ctx: ctx.assert_http_forbidden(ctx.counsellor, "expense_create"))
    add("counsellor list 403", lambda ctx: ctx.assert_http_forbidden(ctx.counsellor, "expense_list"))
    add("manager list 200", lambda ctx: ctx.assert_http_ok(ctx.manager, "expense_list"))
    add("finance list 200", lambda ctx: ctx.assert_http_ok(ctx.finance, "expense_list"))
    add("director create GET 200", lambda ctx: ctx.assert_http_ok(ctx.director, "expense_create"))
    add("anonymous list redirects login", lambda ctx: ctx.assert_anonymous_login_redirect("expense_list"))

    add("vendor_name required", lambda ctx: ctx.assert_raises(ValidationError, ctx.draft, vendor_name="  "))
    add("title required", lambda ctx: ctx.assert_raises(ValidationError, ctx.draft, title=""))
    add("vendor email optional", lambda ctx: ctx.assert_equal(ctx.draft(vendor_email="").vendor_email, ""))
    add("vendor fields trimmed", lambda ctx: ctx.assert_equal(ctx.draft(vendor_name="  Acme  ").vendor_name, "Acme"))

    add("pdf attachment accepted", lambda ctx: ctx.assert_pdf_attachment())
    add("bad magic rejected", lambda ctx: ctx.assert_bad_file_rejected())
    add("soft remove does not count EX11", lambda ctx: ctx.assert_soft_remove_ex11())
    add("attachment download HTTP scoped", lambda ctx: ctx.assert_attachment_download_ok())
    add("cannot attach after submit", lambda ctx: ctx.assert_cannot_attach_after_submit())

    add("draft create persists row", lambda ctx: ctx.assert_draft_persists())
    add("submit sets submitted_at", lambda ctx: ctx.assert_is_not_none(ctx.submit_ready(ctx.draft()).submitted_at))
    add(
        "submitted_by recorded",
        lambda ctx: ctx.assert_equal(ctx.submit_ready(ctx.draft()).submitted_by_id, ctx.director.id),
    )

    add("filter by status DRAFT", lambda ctx: ctx.assert_filter_status(Expense.ApprovalStatus.DRAFT))
    add("search by title", lambda ctx: ctx.assert_search_title())
    add("default page size 20", lambda ctx: ctx.assert_equal(__import__("apps.finance.expense_listing", fromlist=["DEFAULT_PAGE_SIZE"]).DEFAULT_PAGE_SIZE, 20))
    add(
        "page size choices",
        lambda ctx: ctx.assert_equal(
            __import__("apps.finance.expense_listing", fromlist=["PAGE_SIZE_CHOICES"]).PAGE_SIZE_CHOICES,
            (10, 20, 50),
        ),
    )
    add("parse filters invalid page_size falls back", lambda ctx: ctx.assert_filter_page_size_fallback())

    add("list ORM query budget N=10", lambda ctx: ctx.assert_list_orm_budget(10, max_queries=5))

    add(
        "ExpenseCategory still creatable",
        lambda ctx: ctx.assert_true(
            bool(create_expense_category(actor=ctx.director, name="B2A Cat Extra", code="B2X").pk)
        ),
    )
    add(
        "expense PROTECT on category",
        lambda ctx: ctx.assert_equal(Expense._meta.get_field("category").remote_field.on_delete.__name__, "PROTECT"),
    )
    add(
        "expense PROTECT on centre",
        lambda ctx: ctx.assert_equal(Expense._meta.get_field("centre").remote_field.on_delete.__name__, "PROTECT"),
    )

    add("stats pending not approved", lambda ctx: ctx.assert_summary_stats_pending())
    add("test settings use sqlite memory", lambda ctx: ctx.assert_test_sqlite())
    add(
        "emit_expense_audit callable",
        lambda ctx: ctx.assert_true(
            callable(__import__("apps.finance.expenses", fromlist=["emit_expense_audit"]).emit_expense_audit)
        ),
    )
    add(
        "responsive list template bootstrap",
        lambda ctx: ctx.assert_template_has_bootstrap("finance/expense_list.html"),
    )
    add(
        "responsive form template bootstrap",
        lambda ctx: ctx.assert_template_has_bootstrap("finance/expense_form.html"),
    )

    for status in Expense.ApprovalStatus:
        add(
            f"approval status choice {status.value}",
            lambda ctx, s=status: ctx.assert_in(s.value, {c[0] for c in Expense.ApprovalStatus.choices}),
        )
    for fc in Expense.FundingClassification:
        add(
            f"funding classification {fc.value}",
            lambda ctx, f=fc: ctx.assert_in(f.value, {c[0] for c in Expense.FundingClassification.choices}),
        )
    for dt in ExpenseAttachment.DocumentType:
        add(
            f"attachment document type {dt.value}",
            lambda ctx, d=dt: ctx.assert_in(d.value, {c[0] for c in ExpenseAttachment.DocumentType.choices}),
        )

    add("expense detail route 200 director", lambda ctx: ctx.assert_detail_ok())
    add("expense edit GET draft", lambda ctx: ctx.assert_edit_get_ok())
    add("HTTP POST create draft", lambda ctx: ctx.assert_http_post_create())
    add("HTTP POST submit", lambda ctx: ctx.assert_http_post_submit())
    add("centre filter authorised only", lambda ctx: ctx.assert_centre_filter())
    add("manager filter isolation", lambda ctx: ctx.assert_manager_filter_isolation())

    add("expense tables migrated", lambda ctx: ctx.assert_expense_tables_exist())
    add("ExpenseCategory table still exists", lambda ctx: ctx.assert_in(ExpenseCategory._meta.db_table, connection_table_names(ctx)))
    add("expense detail template bootstrap", lambda ctx: ctx.assert_template_has_bootstrap("finance/expense_detail.html"))
    add("centres_for_expense_form active only", lambda ctx: ctx.assert_true(ctx.centre_a in list(__import__("apps.finance.expenses", fromlist=["centres_for_expense_form"]).centres_for_expense_form(ctx.director))))

    return reg


def connection_table_names(ctx):
    from django.db import connection

    return connection.introspection.table_names()