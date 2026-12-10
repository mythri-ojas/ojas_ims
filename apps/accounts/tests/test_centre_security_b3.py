"""P021-B3 focused Centre isolation unit tests (F-AUTHZ-02 / F-OBJ-01 remainder)."""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import (
    SESSION_SELECTED_CENTRE_ID,
    assign_user_to_centre,
    resolve_selected_centre_id,
    revoke_centre_membership,
    set_selected_centre,
)
from apps.core.centres import create_centre
from apps.core.models import UserCentreMembership
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import create_expense_draft
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, RecurringExpense
from apps.finance.recurring_expenses import create_recurring_expense
from common.permissions import can_use_centre_selector


class CentreSelectorAuthorizationTests(TestCase):
    def setUp(self):
        self.director = make_user(username="b3_sel_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="b3_sel_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="b3_sel_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B3A", name="B3 Centre A")
        self.centre_b = create_centre(actor=self.director, code="B3B", name="B3 Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )

    def test_no_membership_cannot_open_selector(self):
        self.assertFalse(can_use_centre_selector(self.counsellor))
        c = Client()
        self.assertTrue(c.login(username="b3_sel_cou", password="pass12345"))
        self.assertEqual(c.get(reverse("centre_select")).status_code, 403)

    def test_authorized_selection_succeeds(self):
        c = Client()
        self.assertTrue(c.login(username="b3_sel_mgr", password="pass12345"))
        resp = c.post(
            reverse("centre_select"),
            {"centre": self.centre_a.pk, "next": "/"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(c.session.get(SESSION_SELECTED_CENTRE_ID), self.centre_a.pk)

    def test_unauthorized_centre_selection_rejected(self):
        c = Client()
        self.assertTrue(c.login(username="b3_sel_mgr", password="pass12345"))
        resp = c.post(reverse("centre_select"), {"centre": self.centre_b.pk})
        # Form rejects unauthorized centre ids (not in queryset) or service ValidationError.
        self.assertIn(resp.status_code, (200, 400))
        self.assertNotEqual(c.session.get(SESSION_SELECTED_CENTRE_ID), self.centre_b.pk)

    def test_set_default_requires_selector_permission(self):
        membership = UserCentreMembership.objects.get(user=self.manager, centre=self.centre_a)
        c = Client()
        self.assertTrue(c.login(username="b3_sel_cou", password="pass12345"))
        resp = c.post(reverse("centre_membership_set_default", kwargs={"pk": membership.pk}))
        self.assertEqual(resp.status_code, 403)

    def test_set_default_foreign_membership_is_404(self):
        other = make_user(username="b3_sel_oth", role=User.Role.MANAGER)
        m_other = assign_user_to_centre(
            actor=self.director, user=other, centre=self.centre_b, make_default=True
        )
        c = Client()
        self.assertTrue(c.login(username="b3_sel_mgr", password="pass12345"))
        resp = c.post(reverse("centre_membership_set_default", kwargs={"pk": m_other.pk}))
        self.assertEqual(resp.status_code, 404)


class CentreObjectIsolationTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="b3_obj_dir", role=User.Role.DIRECTOR)
        self.mgr_a = make_user(username="b3_obj_mga", role=User.Role.MANAGER)
        self.centre_a = create_centre(actor=self.director, code="B3OA", name="B3 Obj A")
        self.centre_b = create_centre(actor=self.director, code="B3OB", name="B3 Obj B")
        assign_user_to_centre(
            actor=self.director, user=self.mgr_a, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B3 Obj Cat", code="B3OC")
        self.exp_b = create_expense_draft(
            actor=self.director,
            centre=self.centre_b,
            category=self.cat,
            title="B-only expense",
            expense_date=self.today,
            vendor_name="Vendor B",
            amount=Decimal("1000.00"),
            documents_available=False,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="pending",
        )
        self.rec_b = create_recurring_expense(
            actor=self.director,
            centre=self.centre_b,
            category=self.cat,
            title="B-only recurring",
            description="Cross-centre isolation",
            vendor_name="Vendor B",
            vendor_contact="",
            amount_type=RecurringExpense.AmountType.FIXED,
            expected_amount=Decimal("500.00"),
            frequency=RecurringExpense.Frequency.MONTHLY,
            schedule_anchor_date=self.today.replace(day=1),
            start_date=self.today,
            end_date=None,
        )

    def test_cross_centre_expense_detail_404(self):
        c = Client()
        self.assertTrue(c.login(username="b3_obj_mga", password="pass12345"))
        self.assertEqual(
            c.get(reverse("expense_detail", kwargs={"pk": self.exp_b.pk})).status_code,
            404,
        )

    def test_cross_centre_recurring_detail_404(self):
        c = Client()
        self.assertTrue(c.login(username="b3_obj_mga", password="pass12345"))
        self.assertEqual(
            c.get(reverse("recurring_expense_detail", kwargs={"pk": self.rec_b.pk})).status_code,
            404,
        )


class MembershipRevocationSessionTests(TestCase):
    def test_revoked_membership_blocks_selector_and_clears_preference(self):
        director = make_user(username="b3_rev_dir", role=User.Role.DIRECTOR)
        manager = make_user(username="b3_rev_mgr", role=User.Role.MANAGER)
        centre = create_centre(actor=director, code="B3R", name="B3 Revoke")
        membership = assign_user_to_centre(
            actor=director, user=manager, centre=centre, make_default=True
        )
        c = Client()
        self.assertTrue(c.login(username="b3_rev_mgr", password="pass12345"))
        session = c.session
        session[SESSION_SELECTED_CENTRE_ID] = centre.pk
        session.save()
        revoke_centre_membership(membership, actor=director)
        self.assertEqual(c.get(reverse("centre_select")).status_code, 403)
        rf = RequestFactory()
        req = rf.get("/")
        req.user = manager
        req.session = c.session
        with self.assertRaises(ValidationError):
            set_selected_centre(req, centre.pk)
        self.assertIsNone(resolve_selected_centre_id(req))
        req.session.save()
        self.assertNotIn(SESSION_SELECTED_CENTRE_ID, c.session)
