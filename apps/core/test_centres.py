"""P018-CF-B1 Centre Master tests."""

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centres import (
    create_centre,
    deactivate_centre,
    reactivate_centre,
    update_centre,
)
from apps.core.models import Centre
from apps.enquiries.tests.factories import make_user


class CentreModelTests(TestCase):
    def setUp(self):
        self.director = make_user(username="ctr_dir", role=User.Role.DIRECTOR)

    def test_create_defaults_and_normalization(self):
        centre = create_centre(
            actor=self.director,
            code=" atp ",
            name="  Anantapuramu  ",
            city="Anantapuramu",
        )
        self.assertEqual(centre.code, "ATP")
        self.assertEqual(centre.name, "Anantapuramu")
        self.assertTrue(centre.is_active)
        self.assertEqual(centre.created_by_id, self.director.pk)

    def test_ci_duplicate_name_and_code(self):
        create_centre(actor=self.director, code="ATP", name="Anantapuramu")
        with self.assertRaises(ValidationError):
            create_centre(actor=self.director, code="ATP2", name="anantapuramu")
        with self.assertRaises(ValidationError):
            create_centre(actor=self.director, code="atp", name="Other")

    def test_invalid_code_rejected(self):
        with self.assertRaises(ValidationError):
            create_centre(actor=self.director, code="A", name="Too Short")
        with self.assertRaises(ValidationError):
            create_centre(actor=self.director, code="OFFICE RENT", name="Bad Space")

    def test_lifecycle_preserves_identity(self):
        centre = create_centre(actor=self.director, code="BLR", name="Test Centre")
        pk = centre.pk
        created_at = centre.created_at
        deactivate_centre(centre, actor=self.director)
        centre.refresh_from_db()
        self.assertFalse(centre.is_active)
        self.assertEqual(centre.pk, pk)
        self.assertEqual(centre.created_at, created_at)
        reactivate_centre(centre, actor=self.director)
        centre.refresh_from_db()
        self.assertTrue(centre.is_active)
        self.assertEqual(Centre.objects.filter(code="BLR").count(), 1)

    def test_constraints_present(self):
        names = {c.name for c in Centre._meta.constraints}
        self.assertIn("core_centre_name_ci_uniq", names)
        self.assertIn("core_centre_code_uniq", names)


class CentrePermissionTests(TestCase):
    def setUp(self):
        self.centre = create_centre(
            actor=make_user(username="ctr_seed", role=User.Role.DIRECTOR),
            code="ATP",
            name="Anantapuramu",
        )
        self.director = make_user(username="ctr_per_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ctr_per_admin", role=User.Role.ADMIN)
        self.manager = make_user(username="ctr_per_mgr", role=User.Role.MANAGER)
        self.counsellor = make_user(username="ctr_per_cou", role=User.Role.COUNSELLOR)

    def test_director_admin_manage(self):
        for user in (self.director, self.admin):
            self.client.force_login(user)
            response = self.client.get(reverse("centre_list"))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Add Centre")

    def test_manager_counsellor_denied(self):
        for user in (self.manager, self.counsellor):
            self.client.force_login(user)
            response = self.client.get(reverse("centre_list"))
            self.assertEqual(response.status_code, 403)

    def test_anonymous_redirect(self):
        response = self.client.get(reverse("centre_list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_get_does_not_mutate(self):
        self.client.force_login(self.director)
        before = Centre.objects.get(pk=self.centre.pk).is_active
        self.client.get(reverse("centre_deactivate", kwargs={"pk": self.centre.pk}))
        self.centre.refresh_from_db()
        self.assertEqual(self.centre.is_active, before)


class CentreRegisterTests(TestCase):
    def setUp(self):
        self.director = make_user(username="ctr_reg_dir", role=User.Role.DIRECTOR)
        self.client.force_login(self.director)
        Centre.objects.all().delete()
        self.active = create_centre(
            actor=self.director, code="ACT", name="Active Centre", city="City A"
        )
        self.inactive = create_centre(
            actor=self.director, code="INA", name="Inactive Centre"
        )
        deactivate_centre(self.inactive, actor=self.director)

    def test_kpis_filters_search(self):
        response = self.client.get(reverse("centre_list"))
        stats = response.context["stats"]
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["active_count"] + stats["inactive_count"], stats["total"])
        active = self.client.get(reverse("centre_list"), {"status": "active"})
        self.assertEqual([c.name for c in active.context["centres"]], ["Active Centre"])
        search = self.client.get(reverse("centre_list"), {"q": "  inactive  "})
        self.assertContains(search, "Inactive Centre")

    def test_create_edit_lifecycle_http(self):
        created = self.client.post(
            reverse("centre_create"),
            {
                "code": "xyz",
                "name": "  XYZ Centre  ",
                "address": "",
                "city": "Town",
                "state": "",
                "postal_code": "",
                "phone": "",
                "email": "",
            },
        )
        self.assertEqual(created.status_code, 302)
        centre = Centre.objects.get(code="XYZ")
        self.assertEqual(centre.name, "XYZ Centre")
        edit = self.client.post(
            reverse("centre_update", kwargs={"pk": centre.pk}),
            {
                "code": "XYZ",
                "name": "XYZ Centre",
                "address": "Line 1",
                "city": "Town",
                "state": "",
                "postal_code": "",
                "phone": "",
                "email": "",
            },
        )
        self.assertEqual(edit.status_code, 302)
        deactivate = self.client.post(
            reverse("centre_deactivate", kwargs={"pk": centre.pk})
        )
        self.assertEqual(deactivate.status_code, 302)
        centre.refresh_from_db()
        self.assertFalse(centre.is_active)

    def test_query_budget_bounded(self):
        for i in range(30):
            create_centre(
                actor=self.director,
                code=f"C{i:02d}",
                name=f"Centre {i:02d}",
            )
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse("centre_list"))
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 20)

    def test_sidebar_visibility(self):
        home = self.client.get(reverse("dashboard"))
        self.assertContains(home, 'data-nav="centres"')
        counsellor = make_user(username="ctr_nav_cou", role=User.Role.COUNSELLOR)
        self.client.force_login(counsellor)
        home2 = self.client.get(reverse("dashboard"))
        self.assertNotContains(home2, 'data-nav="centres"')
