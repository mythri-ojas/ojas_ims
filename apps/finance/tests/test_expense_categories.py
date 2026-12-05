"""P018-B1 Expense Category Master tests (MOD/LIF/PER/REG/SEC coverage)."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_categories import (
    create_expense_category,
    deactivate_expense_category,
    reactivate_expense_category,
    update_expense_category,
)
from apps.finance.models import ExpenseCategory
from django.core.exceptions import ValidationError


def _make_category(**kwargs):
    actor = kwargs.pop("actor", None)
    if actor is None:
        actor = make_user(username=f"cat_actor_{ExpenseCategory.objects.count()}", role=User.Role.DIRECTOR)
    return create_expense_category(
        actor=actor,
        name=kwargs.get("name", "Office Rent"),
        code=kwargs.get("code"),
        description=kwargs.get("description", ""),
    )


class ExpenseCategoryModelTests(TestCase):
    def setUp(self):
        self.director = make_user(username="exp_dir", role=User.Role.DIRECTOR)

    def test_mod_create_defaults_and_fields(self):
        cat = create_expense_category(
            actor=self.director,
            name="  Office Rent  ",
            code="rent",
            description="Monthly rent",
        )
        self.assertEqual(cat.name, "Office Rent")
        self.assertEqual(cat.code, "RENT")
        self.assertTrue(cat.is_active)
        self.assertEqual(cat.created_by_id, self.director.pk)
        self.assertEqual(cat.updated_by_id, self.director.pk)

    def test_mod_whitespace_name_rejected(self):
        with self.assertRaises(ValidationError):
            create_expense_category(actor=self.director, name="   ")

    def test_mod_case_insensitive_duplicate_name(self):
        create_expense_category(actor=self.director, name="Office Rent", code="RENT")
        with self.assertRaises(ValidationError):
            create_expense_category(actor=self.director, name="office rent", code="RENT2")

    def test_mod_duplicate_against_inactive(self):
        cat = create_expense_category(actor=self.director, name="Electricity", code="ELEC")
        deactivate_expense_category(cat, actor=self.director)
        with self.assertRaises(ValidationError):
            create_expense_category(actor=self.director, name="electricity", code="ELEC2")
        with self.assertRaises(ValidationError):
            create_expense_category(actor=self.director, name="Other", code="elec")

    def test_mod_edit_unchanged_name_and_code(self):
        cat = create_expense_category(actor=self.director, name="Internet", code="NET")
        updated = update_expense_category(
            cat,
            actor=self.director,
            name="Internet",
            code="NET",
            description="Updated notes",
        )
        self.assertEqual(updated.pk, cat.pk)
        self.assertEqual(updated.description, "Updated notes")

    def test_mod_multiple_without_code(self):
        a = create_expense_category(actor=self.director, name="Misc A")
        b = create_expense_category(actor=self.director, name="Misc B")
        self.assertIsNone(a.code)
        self.assertIsNone(b.code)

    def test_mod_code_character_rules(self):
        ok = create_expense_category(actor=self.director, name="IT Gear", code="it_equipment-01")
        self.assertEqual(ok.code, "IT_EQUIPMENT-01")
        with self.assertRaises(ValidationError):
            create_expense_category(actor=self.director, name="Bad Space", code="OFFICE RENT")
        with self.assertRaises(ValidationError):
            create_expense_category(actor=self.director, name="Bad At", code="RENT@01")

    def test_mod_description_length_boundary(self):
        create_expense_category(
            actor=self.director,
            name="Desc OK",
            description="x" * 2000,
        )
        with self.assertRaises(ValidationError):
            create_expense_category(
                actor=self.director,
                name="Desc Bad",
                description="x" * 2001,
            )

    def test_mod_constraints_present(self):
        constraint_names = {
            c.name for c in ExpenseCategory._meta.constraints
        }
        self.assertIn("finance_expensecategory_name_ci_uniq", constraint_names)
        self.assertIn("finance_expensecategory_code_uniq", constraint_names)
        index_names = {idx.name for idx in ExpenseCategory._meta.indexes}
        self.assertIn("finance_expcat_active_name_idx", index_names)


class ExpenseCategoryLifecycleTests(TestCase):
    def setUp(self):
        self.director = make_user(username="exp_lif_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="exp_lif_admin", role=User.Role.ADMIN)

    def test_lif_deactivate_reactivate_preserves_identity(self):
        cat = create_expense_category(actor=self.director, name="Travel", code="TRV")
        pk = cat.pk
        created_at = cat.created_at
        created_by = cat.created_by_id
        deactivate_expense_category(cat, actor=self.admin)
        cat.refresh_from_db()
        self.assertFalse(cat.is_active)
        self.assertEqual(cat.pk, pk)
        self.assertEqual(cat.created_at, created_at)
        self.assertEqual(cat.created_by_id, created_by)
        self.assertEqual(cat.updated_by_id, self.admin.pk)
        reactivate_expense_category(cat, actor=self.director)
        cat.refresh_from_db()
        self.assertTrue(cat.is_active)
        self.assertEqual(ExpenseCategory.objects.filter(name="Travel").count(), 1)

    def test_lif_noop_deactivate_reactivate(self):
        cat = create_expense_category(actor=self.director, name="Bank Charges", code="BANK")
        first = deactivate_expense_category(cat, actor=self.director)
        second = deactivate_expense_category(first, actor=self.admin)
        self.assertFalse(second.is_active)
        third = reactivate_expense_category(second, actor=self.director)
        fourth = reactivate_expense_category(third, actor=self.admin)
        self.assertTrue(fourth.is_active)


class ExpenseCategoryPermissionTests(TestCase):
    def setUp(self):
        self.cat = _make_category(name="Marketing", code="MKT")
        self.director = make_user(username="exp_per_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="exp_per_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="exp_per_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="exp_per_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="exp_per_cou", role=User.Role.COUNSELLOR)

    def test_per_director_admin_manage(self):
        for user in (self.director, self.admin):
            self.client.force_login(user)
            response = self.client.get(reverse("expense_category_list"))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Add Category")

    def test_per_manager_accountant_readonly(self):
        for user in (self.manager, self.accountant):
            self.client.force_login(user)
            response = self.client.get(reverse("expense_category_list"))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Marketing")
            self.assertNotContains(response, 'id="openNewExpenseCategoryBtn"')
            create = self.client.post(
                reverse("expense_category_create"),
                {"name": "Blocked", "code": "BLK", "description": ""},
            )
            self.assertEqual(create.status_code, 403)
            edit = self.client.post(
                reverse("expense_category_update", kwargs={"pk": self.cat.pk}),
                {"name": "Marketing Changed", "code": "MKT", "description": ""},
            )
            self.assertEqual(edit.status_code, 403)
            deactivate = self.client.post(
                reverse("expense_category_deactivate", kwargs={"pk": self.cat.pk}),
            )
            self.assertEqual(deactivate.status_code, 403)

    def test_per_counsellor_and_anonymous_denied(self):
        self.client.force_login(self.counsellor)
        response = self.client.get(reverse("expense_category_list"))
        self.assertEqual(response.status_code, 403)
        self.client.logout()
        anon = self.client.get(reverse("expense_category_list"))
        self.assertEqual(anon.status_code, 302)
        self.assertIn("/accounts/login/", anon.url)

    def test_per_get_does_not_mutate(self):
        self.client.force_login(self.director)
        before = ExpenseCategory.objects.get(pk=self.cat.pk).is_active
        self.client.get(reverse("expense_category_deactivate", kwargs={"pk": self.cat.pk}))
        self.cat.refresh_from_db()
        self.assertEqual(self.cat.is_active, before)


class ExpenseCategoryRegisterTests(TestCase):
    def setUp(self):
        self.director = make_user(username="exp_reg_dir", role=User.Role.DIRECTOR)
        self.client.force_login(self.director)
        ExpenseCategory.objects.all().delete()
        self.active = create_expense_category(
            actor=self.director, name="Utilities Power", code="ACT"
        )
        self.inactive = create_expense_category(
            actor=self.director, name="Legacy Supplies", code="INA"
        )
        deactivate_expense_category(self.inactive, actor=self.director)

    def test_reg_kpis_and_filters(self):
        response = self.client.get(reverse("expense_category_list"))
        self.assertEqual(response.status_code, 200)
        stats = response.context["stats"]
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["active_count"], 1)
        self.assertEqual(stats["inactive_count"], 1)
        self.assertEqual(stats["total"], stats["active_count"] + stats["inactive_count"])

        active = self.client.get(reverse("expense_category_list"), {"status": "active"})
        names = [c.name for c in active.context["categories"]]
        self.assertEqual(names, ["Utilities Power"])

        inactive = self.client.get(reverse("expense_category_list"), {"status": "inactive"})
        names = [c.name for c in inactive.context["categories"]]
        self.assertEqual(names, ["Legacy Supplies"])

        search = self.client.get(reverse("expense_category_list"), {"q": "  legacy  "})
        self.assertContains(search, "Legacy Supplies")

        code_search = self.client.get(reverse("expense_category_list"), {"q": "ACT"})
        self.assertContains(code_search, "Utilities Power")

    def test_reg_pagination(self):
        for i in range(25):
            create_expense_category(
                actor=self.director,
                name=f"Paged Category {i:02d}",
                code=f"P{i:02d}",
            )
        page1 = self.client.get(reverse("expense_category_list"), {"page_size": "20"})
        self.assertEqual(len(page1.context["categories"]), 20)
        page2 = self.client.get(
            reverse("expense_category_list"),
            {"page_size": "20", "page": "2"},
        )
        self.assertEqual(page2.status_code, 200)
        self.assertGreaterEqual(len(page2.context["categories"]), 1)

    def test_reg_e2e_create_duplicate_lifecycle(self):
        created = self.client.post(
            reverse("expense_category_create"),
            {"name": "  Office Rent  ", "code": "rent", "description": "Lease"},
        )
        self.assertEqual(created.status_code, 302)
        cat = ExpenseCategory.objects.get(code="RENT")
        self.assertEqual(cat.name, "Office Rent")

        dup_name = self.client.post(
            reverse("expense_category_create"),
            {"name": "office rent", "code": "RENT2", "description": ""},
        )
        self.assertEqual(dup_name.status_code, 400)
        self.assertEqual(ExpenseCategory.objects.filter(name__iexact="office rent").count(), 1)

        dup_code = self.client.post(
            reverse("expense_category_create"),
            {"name": "Other Rent", "code": "Rent", "description": ""},
        )
        self.assertEqual(dup_code.status_code, 400)

        edit = self.client.post(
            reverse("expense_category_update", kwargs={"pk": cat.pk}),
            {"name": "Office Rent", "code": "RENT", "description": "Updated lease"},
        )
        self.assertEqual(edit.status_code, 302)
        cat.refresh_from_db()
        self.assertEqual(cat.description, "Updated lease")

        deactivate = self.client.post(
            reverse("expense_category_deactivate", kwargs={"pk": cat.pk}),
        )
        self.assertEqual(deactivate.status_code, 302)
        cat.refresh_from_db()
        self.assertFalse(cat.is_active)

        reactivate = self.client.post(
            reverse("expense_category_reactivate", kwargs={"pk": cat.pk}),
        )
        self.assertEqual(reactivate.status_code, 302)
        cat.refresh_from_db()
        self.assertTrue(cat.is_active)

    def test_reg_html_escaped(self):
        create_expense_category(
            actor=self.director,
            name="Safe Cat",
            description='<script>alert("x")</script>',
        )
        response = self.client.get(reverse("expense_category_list"), {"q": "Safe Cat"})
        self.assertNotContains(response, "<script>alert")
        self.assertContains(response, "&lt;script&gt;")

    def test_reg_spoof_actors_ignored(self):
        other = make_user(username="spoof_target", role=User.Role.ADMIN)
        response = self.client.post(
            reverse("expense_category_create"),
            {
                "name": "Actor Bound",
                "code": "ACTR",
                "description": "",
                "created_by": other.pk,
                "updated_by": other.pk,
            },
        )
        self.assertEqual(response.status_code, 302)
        cat = ExpenseCategory.objects.get(code="ACTR")
        self.assertEqual(cat.created_by_id, self.director.pk)
        self.assertEqual(cat.updated_by_id, self.director.pk)

    def test_reg_query_budget_bounded(self):
        for i in range(30):
            create_expense_category(
                actor=self.director,
                name=f"Query Cat {i:02d}",
                code=f"Q{i:02d}",
            )
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse("expense_category_list"))
        self.assertEqual(response.status_code, 200)
        # Auth + session + summary aggregate + page query (+ related) should stay bounded.
        self.assertLessEqual(len(ctx), 20)


class ExpenseCategoryNavTests(TestCase):
    def test_sidebar_visibility(self):
        director = make_user(username="exp_nav_dir", role=User.Role.DIRECTOR)
        counsellor = make_user(username="exp_nav_cou", role=User.Role.COUNSELLOR)
        self.client.force_login(director)
        home = self.client.get(reverse("dashboard"))
        self.assertContains(home, 'data-nav="expenses"')
        self.assertContains(home, reverse("expense_category_list"))
        self.client.force_login(counsellor)
        home2 = self.client.get(reverse("dashboard"))
        self.assertNotContains(home2, 'data-nav="expenses"')
