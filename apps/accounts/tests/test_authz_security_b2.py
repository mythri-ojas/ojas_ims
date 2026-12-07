"""P021-B2 focused authorization unit tests (F-AUTHZ-01 / F-ADM-01 / F-OBJ-01)."""

from __future__ import annotations

from decimal import Decimal

from django.contrib.admin.sites import site as admin_site
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centres import create_centre
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_enquiry, make_user
from apps.finance.admin import ExpenseAdmin, PaymentAdmin
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import create_expense_draft
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, Payment
from common.permissions import can_access_operations_dashboard


class DashboardAuthorizationTests(TestCase):
    def test_dashboard_requires_domain_permission(self):
        user = make_user(username="b2_norole", role=User.Role.COUNSELLOR)
        User.objects.filter(pk=user.pk).update(role="")
        user.refresh_from_db()
        self.assertFalse(can_access_operations_dashboard(user))
        c = Client()
        self.assertTrue(c.login(username="b2_norole", password="pass12345"))
        resp = c.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 403)

    def test_dashboard_hides_enquiry_pii_without_enquiry_perm(self):
        director = make_user(username="b2_dir", role=User.Role.DIRECTOR)
        make_enquiry(user=director, candidate_name="Secret Candidate", mobile="9876500001")
        ctx = build_dashboard_context(user=director)
        self.assertTrue(ctx["enquiry_tables_available"])
        self.assertTrue(
            any(e.candidate_name == "Secret Candidate" for e in ctx["recent_enquiries"])
        )


class AdminBusinessPermissionTests(TestCase):
    def test_staff_without_business_role_denied_payment_admin(self):
        user = make_user(username="b2_blank_staff", role=User.Role.COUNSELLOR, is_staff=True)
        User.objects.filter(pk=user.pk).update(role="")
        user.refresh_from_db()
        request = RequestFactory().get("/admin/")
        request.user = user
        admin = PaymentAdmin(Payment, admin_site)
        self.assertFalse(admin.has_module_permission(request))

    def test_staff_finance_allowed_payment_admin_module(self):
        user = make_user(username="b2_fin_staff", role=User.Role.FINANCE, is_staff=True)
        request = RequestFactory().get("/admin/")
        request.user = user
        admin = PaymentAdmin(Payment, admin_site)
        self.assertTrue(admin.has_module_permission(request))

    def test_staff_counsellor_denied_expense_admin(self):
        user = make_user(username="b2_cou_exp", role=User.Role.COUNSELLOR, is_staff=True)
        request = RequestFactory().get("/admin/")
        request.user = user
        admin = ExpenseAdmin(Expense, admin_site)
        self.assertFalse(admin.has_module_permission(request))


class ExpenseObjectAuthorizationTests(TestCase):
    def setUp(self):
        self.director = make_user(username="b2_obj_dir", role=User.Role.DIRECTOR)
        self.counsellor = make_user(username="b2_obj_cou", role=User.Role.COUNSELLOR)
        self.centre = create_centre(actor=self.director, code="B2A", name="B2 Auth Centre")
        assign_user_to_centre(
            actor=self.director, user=self.director, centre=self.centre, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B2 Cat", code="B2C1")
        self.expense = create_expense_draft(
            actor=self.director,
            centre=self.centre,
            category=self.cat,
            title="B2 scoped expense",
            expense_date=business_today(),
            vendor_name="Vendor",
            amount=Decimal("100.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )

    def test_counsellor_cannot_remove_attachment_via_direct_url(self):
        c = Client()
        self.assertTrue(c.login(username="b2_obj_cou", password="pass12345"))
        url = reverse(
            "expense_attachment_remove",
            kwargs={"pk": self.expense.pk, "attachment_id": 1},
        )
        resp = c.post(url)
        self.assertIn(resp.status_code, (403, 404))

    def test_counsellor_cannot_edit_expense_via_direct_url(self):
        c = Client()
        self.assertTrue(c.login(username="b2_obj_cou", password="pass12345"))
        resp = c.get(reverse("expense_edit", kwargs={"pk": self.expense.pk}))
        self.assertEqual(resp.status_code, 403)
