"""P018-B1A additional acceptance coverage (boundaries, DB uniqueness, ACC extras)."""

from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_categories import (
    create_expense_category,
    deactivate_expense_category,
    normalize_category_code,
    normalize_category_name,
    update_expense_category,
)
from apps.finance.forms_expense_categories import ExpenseCategoryForm
from apps.finance.models import ExpenseCategory


class ExpenseCategoryBoundaryAcceptanceTests(TestCase):
    def setUp(self):
        self.director = make_user(username="b1a_dir", role=User.Role.DIRECTOR)

    def test_name_length_120_ok_121_rejected(self):
        ok = create_expense_category(actor=self.director, name="N" * 120)
        self.assertEqual(len(ok.name), 120)
        with self.assertRaises(ValidationError):
            create_expense_category(actor=self.director, name="N" * 121)

    def test_code_length_32_ok_33_rejected(self):
        code32 = "A" * 32
        ok = create_expense_category(actor=self.director, name="Code Len OK", code=code32)
        self.assertEqual(ok.code, code32)
        with self.assertRaises(ValidationError):
            create_expense_category(actor=self.director, name="Code Len Bad", code="A" * 33)

    def test_valid_and_invalid_code_examples(self):
        for raw, expected in (
            ("RENT", "RENT"),
            ("ELEC", "ELEC"),
            ("IT_EQUIPMENT", "IT_EQUIPMENT"),
            ("OFFICE-01", "OFFICE-01"),
            ("MKTG2027", "MKTG2027"),
            ("rent", "RENT"),
            ("office-01", "OFFICE-01"),
        ):
            self.assertEqual(normalize_category_code(raw), expected)
        for bad in ("OFFICE RENT", "RENT@01", "IT/01", "RENT.01", "RENT#01"):
            with self.assertRaises(ValidationError):
                normalize_category_code(bad)

    def test_form_enforces_description_2001(self):
        form = ExpenseCategoryForm(
            data={
                "name": "Form Desc",
                "code": "",
                "description": "d" * 2001,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("description", form.errors)

    def test_db_backed_name_uniqueness_integrity(self):
        create_expense_category(actor=self.director, name="Unique Name", code="UN1")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ExpenseCategory.objects.create(
                    name="unique name",
                    code="UN2",
                    description="",
                    is_active=True,
                    created_by=self.director,
                    updated_by=self.director,
                )

    def test_db_backed_code_uniqueness_integrity(self):
        create_expense_category(actor=self.director, name="Code One", code="SAME")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ExpenseCategory.objects.create(
                    name="Code Two",
                    code="SAME",
                    description="",
                    is_active=True,
                    created_by=self.director,
                    updated_by=self.director,
                )

    def test_whitespace_normalized_name(self):
        self.assertEqual(normalize_category_name("  Office Rent  "), "Office Rent")

    def test_edit_retains_name_and_noop(self):
        cat = create_expense_category(actor=self.director, name="Keep Name", code="KEEP")
        before = cat.updated_at
        updated = update_expense_category(
            cat,
            actor=self.director,
            name="Keep Name",
            code="KEEP",
            description="",
        )
        self.assertEqual(updated.pk, cat.pk)
        # no-op returns locked row without forcing a description change
        self.assertEqual(updated.name, "Keep Name")


class ExpenseCategoryListOrmAcceptanceTests(TestCase):
    def test_list_query_count_stable_at_100(self):
        director = make_user(username="b1a_orm", role=User.Role.DIRECTOR)
        ExpenseCategory.objects.bulk_create(
            [
                ExpenseCategory(
                    name=f"ORM Acc {i:03d}",
                    code=f"OA{i:03d}",
                    description="",
                    is_active=True,
                    created_by=director,
                    updated_by=director,
                )
                for i in range(100)
            ]
        )
        self.client.force_login(director)
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse("expense_category_list"))
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 12)


class ExpenseCategoryAcceptanceExtrasTests(TestCase):
    """ACC-oriented gates that must stay true for P018-B1A."""

    def test_acc_schema_inventory_nine_fields_only(self):
        field_names = {f.name for f in ExpenseCategory._meta.get_fields() if hasattr(f, "attname")}
        # Concrete stored fields only (exclude reverse relations).
        concrete = {f.name for f in ExpenseCategory._meta.concrete_fields}
        self.assertEqual(
            concrete,
            {
                "id",
                "name",
                "code",
                "description",
                "is_active",
                "created_by",
                "updated_by",
                "created_at",
                "updated_at",
            },
        )
        self.assertFalse(hasattr(ExpenseCategory, "normalized_name"))
        self.assertNotIn("normalized_name", concrete)

    def test_acc_no_expense_transaction_models(self):
        """Expense draft/B3 approval history allowed; payment/recurring models remain future."""
        from django.apps import apps

        model_names = {m.__name__ for m in apps.get_models()}
        self.assertIn("Centre", model_names)
        self.assertIn("UserCentreMembership", model_names)
        self.assertIn("Expense", model_names)
        self.assertIn("ExpenseSequence", model_names)
        self.assertIn("ExpenseAttachment", model_names)
        self.assertIn("ExpenseApprovalHistory", model_names)
        self.assertIn("ExpensePayment", model_names)
        self.assertIn("ExpensePaymentSequence", model_names)
        # P018-B5 added recurring models; keep non-expense location aliases banned.
        self.assertIn("RecurringExpense", model_names)
        self.assertIn("RecurringExpenseOccurrence", model_names)
        self.assertIn("RecurringExpenseSequence", model_names)
        self.assertIn("RecurringExpenseChangeHistory", model_names)
        for banned in (
            "Location",
            "Branch",
            "Campus",
            "UserCentre",
        ):
            self.assertNotIn(banned, model_names)

    def test_acc_admin_blocks_add_delete_and_bulk(self):
        from django.contrib.admin.sites import site

        director = make_user(username="b1a_admin_dir", role=User.Role.DIRECTOR)
        director.is_staff = True
        director.is_superuser = True
        director.save()
        model_admin = site._registry[ExpenseCategory]
        request = type("R", (), {"user": director})()
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))
        self.assertEqual(model_admin.get_actions(request), {})

    def test_acc_production_receipt_defaults_preserved(self):
        from django.conf import settings

        # Test settings intentionally differ for isolated synthetic issuance.
        # Production defaults live in config.settings.base — inspect via source constants.
        from config.settings import base as base_settings

        self.assertFalse(base_settings.RECEIPT_ISSUANCE_ENABLED)
        self.assertFalse(base_settings.RECEIPT_EXTERNAL_REGISTER_VERIFIED)
        self.assertTrue(base_settings.RECEIPT_VOID_INTEGRATION_READY)
        self.assertFalse(base_settings.RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED)

    def test_acc_kpi_invariant_empty_and_mixed(self):
        from apps.finance.expense_categories import expense_category_summary_stats

        director = make_user(username="b1a_kpi", role=User.Role.DIRECTOR)
        ExpenseCategory.objects.all().delete()
        empty = expense_category_summary_stats()
        self.assertEqual(empty["total"], 0)
        self.assertEqual(empty["active_count"], 0)
        self.assertEqual(empty["inactive_count"], 0)
        a = create_expense_category(actor=director, name="KPI Active", code="KA1")
        b = create_expense_category(actor=director, name="KPI Inactive", code="KI1")
        deactivate_expense_category(b, actor=director)
        stats = expense_category_summary_stats()
        self.assertEqual(stats["total"], stats["active_count"] + stats["inactive_count"])
        self.assertEqual(stats["total"], 2)
        self.assertEqual(a.is_active, True)

    def test_acc_failed_validation_does_not_create_row(self):
        director = make_user(username="b1a_partial", role=User.Role.DIRECTOR)
        before = ExpenseCategory.objects.count()
        with self.assertRaises(ValidationError):
            create_expense_category(actor=director, name="Partial", code="BAD CODE")
        self.assertEqual(ExpenseCategory.objects.count(), before)
