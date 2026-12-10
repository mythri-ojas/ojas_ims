"""P018-CF-B2/B3 centre membership and selection tests."""

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import (
    SESSION_SELECTED_CENTRE_ID,
    assign_user_to_centre,
    can_access_centre,
    get_authorized_centre_ids,
    reactivate_centre_membership,
    resolve_selected_centre_id,
    revoke_centre_membership,
    set_default_centre_membership,
    set_selected_centre,
)
from apps.core.centres import create_centre, deactivate_centre
from apps.core.models import UserCentreMembership
from apps.enquiries.tests.factories import make_user


class CentreMembershipTests(TestCase):
    def setUp(self):
        self.director = make_user(username="ucm_dir", role=User.Role.DIRECTOR)
        self.manager = make_user(username="ucm_mgr", role=User.Role.MANAGER)
        self.accountant = make_user(username="ucm_fin", role=User.Role.FINANCE)
        self.centre_a = create_centre(actor=self.director, code="ATP", name="Centre A")
        self.centre_b = create_centre(actor=self.director, code="HYD", name="Centre B")

    def test_assign_multiple_and_unique(self):
        a = assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a
        )
        b = assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_b
        )
        self.assertTrue(a.is_active)
        self.assertTrue(b.is_active)
        self.assertEqual(
            UserCentreMembership.objects.filter(user=self.manager, is_active=True).count(),
            2,
        )
        with self.assertRaises(ValidationError):
            assign_user_to_centre(
                actor=self.director, user=self.manager, centre=self.centre_a
            )

    def test_revoke_and_stale_session(self):
        membership = assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a
        )
        self.client.force_login(self.manager)
        session = self.client.session
        session[SESSION_SELECTED_CENTRE_ID] = self.centre_a.pk
        session.save()
        revoke_centre_membership(membership, actor=self.director)
        self.assertFalse(can_access_centre(self.manager, self.centre_a))
        # P021-B3: revoked membership cannot use the selector (F-AUTHZ-02).
        response = self.client.get(reverse("centre_select"))
        self.assertEqual(response.status_code, 403)
        # Session preference is not authorization; resolve clears stale ids.
        from django.test import RequestFactory

        req = RequestFactory().get("/")
        req.user = self.manager
        req.session = self.client.session
        with self.assertRaises(ValidationError):
            set_selected_centre(req, self.centre_a.pk)
        self.assertIsNone(resolve_selected_centre_id(req))
        req.session.save()
        self.assertNotIn(SESSION_SELECTED_CENTRE_ID, self.client.session)

    def test_inactive_centre_blocks_new_membership(self):
        deactivate_centre(self.centre_a, actor=self.director)
        with self.assertRaises(ValidationError):
            assign_user_to_centre(
                actor=self.director, user=self.manager, centre=self.centre_a
            )

    def test_org_wide_director_vs_membership_manager(self):
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a
        )
        self.assertIn(self.centre_a.pk, get_authorized_centre_ids(self.director))
        self.assertIn(self.centre_b.pk, get_authorized_centre_ids(self.director))
        self.assertEqual(get_authorized_centre_ids(self.manager), {self.centre_a.pk})
        self.assertFalse(can_access_centre(self.manager, self.centre_b))

    def test_manager_cannot_assign(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse("centre_membership_assign", kwargs={"pk": self.centre_a.pk}),
            {"user": self.accountant.pk},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(UserCentreMembership.objects.count(), 0)

    def test_default_and_reactivate(self):
        m = assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a
        )
        self.assertTrue(m.is_default)
        m2 = assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_b
        )
        set_default_centre_membership(m2, actor=self.director)
        m.refresh_from_db()
        m2.refresh_from_db()
        self.assertFalse(m.is_default)
        self.assertTrue(m2.is_default)
        revoke_centre_membership(m2, actor=self.director)
        reactivate_centre_membership(m2, actor=self.director)
        m2.refresh_from_db()
        self.assertTrue(m2.is_active)

    def test_unscoped_modules_still_work_without_membership(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        # Expense categories remain organization-wide for manager view role
        from common.permissions import can_view_expense_categories

        self.assertTrue(can_view_expense_categories(self.manager))

    def test_http_assign_revoke(self):
        self.client.force_login(self.director)
        created = self.client.post(
            reverse("centre_membership_assign", kwargs={"pk": self.centre_a.pk}),
            {"user": self.manager.pk, "make_default": "on"},
        )
        self.assertEqual(created.status_code, 302)
        membership = UserCentreMembership.objects.get(
            user=self.manager, centre=self.centre_a
        )
        revoke = self.client.post(
            reverse("centre_membership_revoke", kwargs={"pk": membership.pk})
        )
        self.assertEqual(revoke.status_code, 302)
        membership.refresh_from_db()
        self.assertFalse(membership.is_active)
