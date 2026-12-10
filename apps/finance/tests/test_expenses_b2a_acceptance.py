"""P018-B2A expense creation acceptance matrix and E2E workflows A–L."""

from __future__ import annotations

import tempfile
from datetime import timedelta
from decimal import Decimal
from importlib import import_module

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre, deactivate_centre, update_centre
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_categories import (
    create_expense_category,
    deactivate_expense_category,
    update_expense_category,
)
from apps.finance.expense_listing import filtered_expenses, parse_expense_filters
from apps.finance.expenses import (
    add_expense_attachment,
    allocate_expense_number,
    create_expense_draft,
    expense_summary_stats,
    get_scoped_expenses,
    soft_remove_attachment,
    submit_expense,
    update_expense_draft,
)
from apps.finance.fee_followups import business_today
from apps.finance.models import (
    Expense,
    ExpenseApprovalHistory,
    ExpenseAttachment,
    ExpenseCategory,
    ExpenseSequence,
    Payment,
)
from apps.finance.tests._expenses_b2a_scenario_defs import build_b2_scenarios

B2_SCENARIOS = build_b2_scenarios()


def _pdf(name="bill.pdf", content=b"%PDF-1.4 test"):
    return SimpleUploadedFile(name, content, content_type="application/pdf")


class ExpenseB2Context:
    """Shared harness for matrix scenarios and E2E flows."""

    def __init__(self, test_case: TestCase):
        self.t = test_case
        self.client = Client()

    def reset_client_session(self):
        self.client = Client()

    def clear_expense_rows(self):
        ExpenseApprovalHistory.objects.all().delete()
        ExpenseAttachment.objects.all().delete()
        Expense.objects.all().delete()
        ExpenseSequence.objects.all().delete()

    def setup_fixtures(self):
        self.media_dir = tempfile.mkdtemp()
        self._settings = override_settings(MEDIA_ROOT=self.media_dir)
        self._settings.enable()
        self.t.addCleanup(self._settings.disable)

        self.director = make_user(username="b2a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b2a_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="b2a_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b2a_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="b2a_cou", role=User.Role.COUNSELLOR)

        self.centre_a = create_centre(actor=self.director, code="ATP", name="Centre A")
        self.centre_b = create_centre(actor=self.director, code="HYD", name="Centre B")
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_a)

        self.category = create_expense_category(actor=self.director, name="Office", code="OFF")
        self._draft_counter = 0

    def _base_kwargs(self, **extra):
        today = business_today()
        self._draft_counter += 1
        data = {
            "title": f"Expense item {self._draft_counter}",
            "description": "Test description",
            "expense_date": today,
            "vendor_name": "Vendor Co",
            "amount": Decimal("1180.00"),
            "documents_available": True,
            "funding_classification": Expense.FundingClassification.ORG_OBLIGATION,
            "is_capital": False,
        }
        data.update(extra)
        return data

    def draft(self, *, actor=None, centre=None, category=None, **kwargs):
        return create_expense_draft(
            actor=actor or self.director,
            centre=centre or self.centre_a,
            category=category or self.category,
            **self._base_kwargs(**kwargs),
        )

    def attach(self, expense, **kwargs):
        return add_expense_attachment(
            actor=self.director,
            expense=expense,
            upload=kwargs.pop("upload", _pdf()),
            document_type=kwargs.pop(
                "document_type", ExpenseAttachment.DocumentType.INVOICE
            ),
            **kwargs,
        )

    def submit_ready(self, expense, *, actor=None):
        if expense.approval_status == Expense.ApprovalStatus.DRAFT:
            active = expense.attachments.filter(is_active=True).count()
            if active == 0 and not (expense.missing_document_reason or "").strip():
                expense.missing_document_reason = "Documents pending"
                expense.save(update_fields=["missing_document_reason"])
            if active == 0 and expense.documents_available:
                self.attach(expense)
        return submit_expense(actor=actor or self.director, expense=expense)

    def assert_equal(self, a, b):
        self.t.assertEqual(a, b)

    def assert_not_equal(self, a, b):
        self.t.assertNotEqual(a, b)

    def assert_true(self, v):
        self.t.assertTrue(v)

    def assert_false(self, v):
        self.t.assertFalse(v)

    def assert_is_none(self, v):
        self.t.assertIsNone(v)

    def assert_is_not_none(self, v):
        self.t.assertIsNotNone(v)

    def assert_in(self, a, b):
        self.t.assertIn(a, b)

    def assert_regex(self, text, pattern):
        self.t.assertRegex(text, pattern)

    def assert_raises(self, exc, callable_obj, *args, **kwargs):
        with self.t.assertRaises(exc):
            if args or kwargs:
                callable_obj(*args, **kwargs)
            else:
                callable_obj()

    def assert_migration_depends(self, app, migration_name, dep_app, dep_name):
        migration = import_module(f"apps.{app}.migrations.{migration_name}")
        deps = migration.Migration.dependencies
        self.t.assertIn((dep_app, dep_name), deps)

    def assert_sequential_numbers(self):
        e1 = self.submit_ready(self.draft())
        e2 = self.submit_ready(self.draft())
        n1 = int(e1.expense_number.rsplit("-", 1)[-1])
        n2 = int(e2.expense_number.rsplit("-", 1)[-1])
        self.assert_equal(n2, n1 + 1)

    def assert_get_create_no_sequence(self):
        before = ExpenseSequence.objects.count()
        self.client.force_login(self.director)
        self.client.get(reverse("expense_create"))
        after = ExpenseSequence.objects.count()
        self.assert_equal(before, after)

    def assert_sequence_counter(self):
        year = business_today().year
        ExpenseSequence.objects.filter(year=year).delete()
        ExpenseSequence.objects.create(year=year, next_value=7)
        number = allocate_expense_number()
        self.assert_true(number.endswith("-0007"))
        self.assert_equal(ExpenseSequence.objects.get(year=year).next_value, 8)

    def assert_tax_exact(self):
        exp = self.draft(
            amount=Decimal("11800.00"),
            taxable_amount=Decimal("10000.00"),
            cgst_amount=Decimal("900.00"),
            sgst_amount=Decimal("900.00"),
            invoice_total=Decimal("11800.00"),
        )
        self.assert_equal(exp.taxable_amount, Decimal("10000.00"))
        self.assert_equal(exp.cgst_amount, Decimal("900.00"))
        self.assert_equal(exp.sgst_amount, Decimal("900.00"))
        self.assert_equal(exp.amount, Decimal("11800.00"))

    def assert_manager_scope(self):
        self.draft(centre=self.centre_a, title="Scope A")
        self.draft(centre=self.centre_b, title="Scope B")
        titles = set(get_scoped_expenses(self.manager).values_list("title", flat=True))
        self.assert_in("Scope A", titles)
        self.t.assertNotIn("Scope B", titles)

    def assert_director_sees_both_centres(self):
        self.draft(centre=self.centre_a, title="Dir A")
        self.draft(centre=self.centre_b, title="Dir B")
        titles = set(get_scoped_expenses(self.director).values_list("title", flat=True))
        self.assert_in("Dir A", titles)
        self.assert_in("Dir B", titles)

    def assert_manager_cross_centre_detail_forbidden(self):
        remote = self.draft(centre=self.centre_b, title="Remote only")
        self.client.force_login(self.manager)
        response = self.client.get(reverse("expense_detail", kwargs={"pk": remote.pk}))
        self.assert_equal(response.status_code, 404)

    def assert_inactive_centre_blocked(self):
        centre = create_centre(actor=self.director, code="INA", name="To deactivate")
        centre = deactivate_centre(centre, actor=self.director)
        with self.t.assertRaises(ValidationError):
            self.draft(centre=centre)

    def assert_snapshot_on_create(self):
        exp = self.draft()
        self.assert_equal(exp.centre_code_snapshot, "ATP")
        self.assert_equal(exp.category_code_snapshot, "OFF")

    def assert_snapshot_updates_on_edit(self):
        exp = self.draft()
        other = create_expense_category(actor=self.director, name="Util", code="UTL")
        update_expense_draft(
            actor=self.director,
            expense=exp,
            category=other,
            **self._base_kwargs(),
        )
        exp.refresh_from_db()
        self.assert_equal(exp.category_code_snapshot, "UTL")

    def assert_snapshot_frozen_after_submit(self):
        exp = self.draft()
        code_before = exp.centre_code_snapshot
        submitted = self.submit_ready(exp)
        update_centre(actor=self.director, centre=self.centre_a, name="Renamed Centre", code="ATP2")
        submitted.refresh_from_db()
        self.assert_equal(submitted.centre_code_snapshot, code_before)

    def assert_inactive_category_blocked(self):
        cat = create_expense_category(actor=self.director, name="Old", code="OLD")
        cat = deactivate_expense_category(category=cat, actor=self.director)
        with self.t.assertRaises(ValidationError):
            self.draft(category=cat)

    def assert_double_submit_rejected(self):
        exp = self.submit_ready(self.draft())
        with self.t.assertRaises(ValidationError):
            submit_expense(actor=self.director, expense=exp)

    def edit_after_submit(self):
        exp = self.submit_ready(self.draft())
        update_expense_draft(
            actor=self.director,
            expense=exp,
            **self._base_kwargs(title="Should fail"),
        )

    def assert_ex11_no_attachments(self):
        exp = self.draft(documents_available=False, missing_document_reason="")
        with self.t.assertRaises(ValidationError) as ctx:
            submit_expense(actor=self.director, expense=exp)
        self.assert_in("missing_document_reason", ctx.exception.message_dict)

    def assert_ex11_whitespace_reason(self):
        exp = self.draft(
            documents_available=False,
            missing_document_reason="   ",
        )
        with self.t.assertRaises(ValidationError) as ctx:
            submit_expense(actor=self.director, expense=exp)
        self.assert_in("missing_document_reason", ctx.exception.message_dict)

    def assert_submit_with_attachment_ok(self):
        exp = self.draft(documents_available=True, missing_document_reason="")
        self.attach(exp)
        submitted = submit_expense(actor=self.director, expense=exp)
        self.assert_equal(submitted.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)

    def assert_org_already_paid_proof(self):
        exp = self.draft(
            funding_classification=Expense.FundingClassification.ORG_ALREADY_PAID,
        )
        self.attach(exp, document_type=ExpenseAttachment.DocumentType.INVOICE)
        with self.t.assertRaises(ValidationError) as ctx:
            submit_expense(actor=self.director, expense=exp)
        self.assert_in("funding_classification", ctx.exception.message_dict)

    def assert_employee_funded_no_payment(self):
        before = Payment.objects.count()
        exp = self.draft(
            funding_classification=Expense.FundingClassification.EMPLOYEE_FUNDED,
            documents_available=False,
            missing_document_reason="Receipt with employee",
        )
        self.submit_ready(exp)
        self.assert_equal(Payment.objects.count(), before)
        self.assert_equal(exp.funding_classification, Expense.FundingClassification.EMPLOYEE_FUNDED)

    def assert_http_forbidden(self, user, route_name):
        self.client.force_login(user)
        response = self.client.get(reverse(route_name))
        self.assert_equal(response.status_code, 403)

    def assert_http_ok(self, user, route_name):
        self.client.force_login(user)
        response = self.client.get(reverse(route_name))
        self.assert_equal(response.status_code, 200)

    def assert_anonymous_login_redirect(self, route_name):
        response = self.client.get(reverse(route_name))
        self.assert_equal(response.status_code, 302)
        self.assert_in("/login", response.url)

    def assert_pdf_attachment(self):
        exp = self.draft()
        att = self.attach(exp)
        self.assert_true(att.is_active)

    def assert_bad_file_rejected(self):
        exp = self.draft()
        bad = SimpleUploadedFile("evil.pdf", b"NOTPDF", content_type="application/pdf")
        with self.t.assertRaises(ValidationError):
            add_expense_attachment(
                actor=self.director,
                expense=exp,
                upload=bad,
                document_type=ExpenseAttachment.DocumentType.OTHER,
            )

    def assert_soft_remove_ex11(self):
        exp = self.draft(documents_available=True, missing_document_reason="")
        att = self.attach(exp)
        soft_remove_attachment(actor=self.director, attachment=att)
        with self.t.assertRaises(ValidationError) as ctx:
            submit_expense(actor=self.director, expense=exp)
        self.assert_in("missing_document_reason", ctx.exception.message_dict)

    def assert_attachment_download_ok(self):
        exp = self.draft()
        att = self.attach(exp)
        self.client.force_login(self.director)
        response = self.client.get(
            reverse(
                "expense_attachment_download",
                kwargs={"pk": exp.pk, "attachment_id": att.pk},
            )
        )
        self.assert_equal(response.status_code, 200)

    def assert_cannot_attach_after_submit(self):
        exp = self.submit_ready(self.draft())
        with self.t.assertRaises(ValidationError):
            self.attach(exp)

    def assert_draft_persists(self):
        before = Expense.objects.count()
        self.draft(title="Persist check unique")
        self.assert_equal(Expense.objects.count(), before + 1)

    def assert_filter_status(self, status):
        self.draft(title="FilterDraft")

        class _Req:
            user = None
            GET = {"status": status}

        req = _Req()
        req.user = self.director
        _, filters = parse_expense_filters(req)
        qs = filtered_expenses(self.director, filters)
        self.assert_true(qs.filter(approval_status=status).exists())

    def assert_search_title(self):
        self.draft(title="UniqueSearchTokenXYZ")
        qs = filtered_expenses(self.director, {"q": "UniqueSearchTokenXYZ", "status": "", "centre": None, "page_size": 20})
        self.assert_equal(qs.count(), 1)

    def assert_filter_page_size_fallback(self):
        class _Req:
            user = None
            GET = {"page_size": "999"}

        req = _Req()
        req.user = self.director
        _, filters = parse_expense_filters(req)
        self.assert_equal(filters["page_size"], 20)

    def assert_list_orm_budget(self, n, *, max_queries):
        today = business_today()
        for i in range(n):
            d = create_expense_draft(
                actor=self.director,
                centre=self.centre_a,
                category=self.category,
                title=f"ORM budget {i}",
                expense_date=today,
                vendor_name="V",
                amount=Decimal("10.00"),
                documents_available=False,
                missing_document_reason="n/a",
            )
            self.attach(d)
            submit_expense(actor=self.director, expense=d)

        class _Req:
            user = None
            GET = {"status": "PENDING_APPROVAL"}

        req = _Req()
        req.user = self.director
        _, filters = parse_expense_filters(req)
        with CaptureQueriesContext(connection) as ctx:
            list(filtered_expenses(self.director, filters))
        self.t.assertLessEqual(len(ctx), max_queries)

    def assert_summary_stats_pending(self):
        today = business_today()
        d1 = create_expense_draft(
            actor=self.director,
            centre=self.centre_a,
            category=self.category,
            title="Stats draft",
            expense_date=today,
            vendor_name="V",
            amount=Decimal("100.00"),
            documents_available=False,
            missing_document_reason="Later",
        )
        d2 = create_expense_draft(
            actor=self.director,
            centre=self.centre_a,
            category=self.category,
            title="Stats pending",
            expense_date=today,
            vendor_name="V",
            amount=Decimal("200.00"),
            documents_available=True,
        )
        self.attach(d2)
        submit_expense(actor=self.director, expense=d2)
        stats = expense_summary_stats(self.director)
        self.assert_equal(stats["draft_count"], 1)
        self.assert_equal(stats["pending_count"], 1)
        self.assert_equal(stats["pending_amount"], Decimal("200.00"))
        self.assert_equal(d1.approval_status, Expense.ApprovalStatus.DRAFT)

    def assert_test_sqlite(self):
        from django.conf import settings

        engine = settings.DATABASES["default"]["ENGINE"]
        self.assert_in("sqlite", engine)

    def assert_template_has_bootstrap(self, template_name):
        from django.template.loader import get_template

        source = get_template(template_name).template.source
        self.assert_true("form-control" in source or "container" in source or "row" in source)

    def assert_detail_ok(self):
        exp = self.draft()
        self.client.force_login(self.director)
        response = self.client.get(reverse("expense_detail", kwargs={"pk": exp.pk}))
        self.assert_equal(response.status_code, 200)

    def assert_edit_get_ok(self):
        exp = self.draft()
        self.client.force_login(self.director)
        response = self.client.get(reverse("expense_edit", kwargs={"pk": exp.pk}))
        self.assert_equal(response.status_code, 200)

    def _post_form_data(self, **overrides):
        today = business_today()
        data = {
            "centre": str(self.centre_a.pk),
            "category": str(self.category.pk),
            "title": "HTTP created",
            "description": "",
            "expense_date": today.isoformat(),
            "vendor_name": "HTTP Vendor",
            "amount": "500.00",
            "documents_available": "on",
            "funding_classification": Expense.FundingClassification.ORG_OBLIGATION,
            "is_capital": "",
        }
        data.update(overrides)
        return data

    def assert_http_post_create(self):
        self.client.force_login(self.director)
        response = self.client.post(reverse("expense_create"), data=self._post_form_data())
        self.assert_equal(response.status_code, 302)
        self.assert_true(Expense.objects.filter(title="HTTP created").exists())

    def assert_http_post_submit(self):
        exp = self.draft()
        self.attach(exp)
        self.client.force_login(self.director)
        response = self.client.post(reverse("expense_submit", kwargs={"pk": exp.pk}))
        self.assert_equal(response.status_code, 302)
        exp.refresh_from_db()
        self.assert_equal(exp.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)

    def assert_centre_filter(self):
        self.draft(centre=self.centre_a, title="Centre filter A")
        qs = filtered_expenses(
            self.director,
            {"centre": self.centre_a, "q": "", "status": "", "page_size": 20},
        )
        self.assert_true(qs.filter(centre=self.centre_a).exists())

    def assert_manager_filter_isolation(self):
        self.draft(centre=self.centre_b, title="Manager iso B")
        qs = filtered_expenses(
            self.manager,
            {"centre": self.centre_b, "q": "", "status": "", "page_size": 20},
        )
        self.assert_equal(qs.count(), 0)

    def assert_expense_tables_exist(self):
        tables = connection.introspection.table_names()
        self.assert_in(Expense._meta.db_table, tables)
        self.assert_in(ExpenseSequence._meta.db_table, tables)
        self.assert_in(ExpenseAttachment._meta.db_table, tables)


class ExpenseB2AcceptanceMatrixTests(TestCase):
    """Named B2-001+ scenario matrix for P018-B2A."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._scenario_count = len(B2_SCENARIOS)

    def setUp(self):
        self.ctx = ExpenseB2Context(self)
        self.ctx.setup_fixtures()

    def test_b2_acceptance_matrix(self):
        for sid, title, fn in B2_SCENARIOS:
            with self.subTest(scenario_id=sid, title=title):
                self.ctx.reset_client_session()
                self.ctx.clear_expense_rows()
                fn(self.ctx)

    def test_scenario_registry_at_least_150(self):
        self.assertGreaterEqual(len(B2_SCENARIOS), 150)


class ExpenseB2E2EWorkflowTests(TestCase):
    """Explicit E2E workflows A–L (K responsive deferred to browser script)."""

    def setUp(self):
        self.ctx = ExpenseB2Context(self)
        self.ctx.setup_fixtures()

    def test_e2e_a_draft_attach_submit_pending(self):
        exp = self.ctx.draft(title="E2E A")
        self.assertIsNone(exp.expense_number)
        self.ctx.attach(exp)
        submitted = self.ctx.submit_ready(exp)
        self.assertRegex(submitted.expense_number, r"^EXP-")
        self.assertEqual(submitted.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)

    def test_e2e_b_missing_document_reason_submit(self):
        exp = self.ctx.draft(
            documents_available=False,
            missing_document_reason="Invoice delayed from vendor",
        )
        submitted = submit_expense(actor=self.ctx.director, expense=exp)
        self.assertEqual(submitted.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)

    def test_e2e_c_tax_gst_breakdown(self):
        self.ctx.assert_tax_exact()

    def test_e2e_d_backdated_with_reason(self):
        today = business_today()
        exp = self.ctx.draft(
            expense_date=today - timedelta(days=1),
            backdated_reason="Entered after travel",
        )
        self.assertEqual(exp.expense_date, today - timedelta(days=1))

    def test_e2e_e_manager_centre_isolation(self):
        self.ctx.assert_manager_scope()

    def test_e2e_f_cross_centre_detail_forbidden(self):
        self.ctx.assert_manager_cross_centre_detail_forbidden()

    def test_e2e_g_finance_list_and_create_access(self):
        self.ctx.assert_http_ok(self.ctx.finance, "expense_list")
        self.ctx.assert_http_ok(self.ctx.finance, "expense_create")

    def test_e2e_h_category_rename_freeze_after_submit(self):
        exp = self.ctx.draft()
        other = create_expense_category(actor=self.ctx.director, name="SnapCat", code="SNP")
        update_expense_draft(
            actor=self.ctx.director,
            expense=exp,
            category=other,
            **self.ctx._base_kwargs(),
        )
        self.ctx.submit_ready(exp)
        exp.refresh_from_db()
        frozen = exp.category_code_snapshot
        update_expense_category(
            actor=self.ctx.director,
            category=other,
            name="SnapCat Renamed",
            code="SNP2",
        )
        exp.refresh_from_db()
        self.assertEqual(exp.category_code_snapshot, frozen)

    def test_e2e_i_soft_removed_attachment_ex11(self):
        self.ctx.assert_soft_remove_ex11()

    def test_e2e_j_inactive_master_data_blocked(self):
        inactive_cat = create_expense_category(actor=self.ctx.director, name="InactiveCat", code="INC")
        inactive_cat = deactivate_expense_category(category=inactive_cat, actor=self.ctx.director)
        with self.assertRaises(ValidationError):
            self.ctx.draft(category=inactive_cat)
        off_centre = create_centre(actor=self.ctx.director, code="ZZZ", name="Off centre")
        deactivate_centre(off_centre, actor=self.ctx.director)
        with self.assertRaises(ValidationError):
            self.ctx.draft(centre=off_centre)

    def test_e2e_k_responsive_documented_not_browser(self):
        """Browser widths exercised separately; automatable template smoke only."""
        self.ctx.assert_template_has_bootstrap("finance/expense_list.html")
        self.ctx.assert_template_has_bootstrap("finance/expense_detail.html")

    def test_e2e_l_migration_tables_present(self):
        self.ctx.assert_expense_tables_exist()
        constraint_names = {c.name for c in Expense._meta.constraints}
        self.assertIn("finance_expense_amount_positive", constraint_names)