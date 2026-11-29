from pathlib import Path

from django.contrib.staticfiles import finders
from django.template import Context, Template
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_user
from common.branding import BRANDING, get_branding


class BrandingConfigTests(SimpleTestCase):
    def test_centralized_branding_identity(self):
        branding = get_branding()
        self.assertIs(branding, BRANDING)
        self.assertEqual(branding["app_name"], "OjasIMS")
        self.assertEqual(branding["app_full_name"], "Ojas Institute Management System")
        self.assertEqual(
            branding["company_name"],
            "Mythri Ojas Technologies Private Limited",
        )
        self.assertEqual(branding["company_short_name"], "Mythri Ojas")
        self.assertEqual(branding["logo_alt"], "Mythri Ojas Technologies")
        self.assertEqual(branding["release_label"], "Release 1")
        self.assertEqual(branding["centre_label"], "Anantapuramu")
        self.assertEqual(branding["compact_mark"], "OJ")
        self.assertEqual(
            branding["logo_static_path"],
            "images/branding/mythri-ojas-logo-256.jpg",
        )
        self.assertEqual(
            branding["logo_original_static_path"],
            "images/branding/mythri-ojas-logo.jpg",
        )

    def test_logo_assets_are_discoverable_and_original_is_unchanged(self):
        original = finders.find("images/branding/mythri-ojas-logo.jpg")
        derivative = finders.find("images/branding/mythri-ojas-logo-256.jpg")
        favicon = finders.find("images/branding/ojasims-favicon.svg")
        self.assertIsNotNone(original)
        self.assertIsNotNone(derivative)
        self.assertIsNotNone(favicon)
        self.assertGreater(Path(original).stat().st_size, 100_000)
        self.assertLess(Path(derivative).stat().st_size, Path(original).stat().st_size)
        self.assertTrue(Path(favicon).read_text(encoding="utf-8").startswith("<svg"))


class BrandingComponentTests(SimpleTestCase):
    def _render(self, variant):
        template = Template(
            "{% load branding %}"
            '{% branding_mark variant="' + variant + '" %}'
        )
        return template.render(Context({}))

    def test_sidebar_variant_renders_logo_and_product_identity(self):
        html = self._render("sidebar")
        self.assertIn("mythri-ojas-logo-256.jpg", html)
        self.assertIn("OjasIMS", html)
        self.assertIn("Mythri Ojas Technologies", html)
        self.assertIn('data-ojas-brand-logo', html)
        self.assertIn('data-brand-slot="logo"', html)
        self.assertIn("app-brand-compact", html)
        self.assertIn(">OJ<", html)
        self.assertIn('alt=""', html)

    def test_topbar_variant_is_compact_product_text(self):
        html = self._render("topbar")
        self.assertIn("app-topbar-brand", html)
        self.assertIn("OjasIMS", html)
        self.assertNotIn("mythri-ojas-logo", html)
        self.assertIn('aria-label="OjasIMS home"', html)

    def test_text_and_logo_variants_are_ready_for_future_surfaces(self):
        text_html = self._render("text")
        self.assertIn("ojas-branding--text", text_html)
        self.assertIn("OjasIMS", text_html)
        self.assertIn("Mythri Ojas Technologies", text_html)
        self.assertNotIn("<img", text_html)

        logo_html = self._render("logo")
        self.assertIn("ojas-branding--logo", logo_html)
        self.assertIn("mythri-ojas-logo-256.jpg", logo_html)
        self.assertIn('alt="Mythri Ojas Technologies"', logo_html)
        self.assertIn("ojas-branding-fallback", logo_html)

    def test_auth_variant_renders_login_branding(self):
        html = self._render("auth")
        self.assertIn("ojas-branding--auth", html)
        self.assertIn("mythri-ojas-logo-256.jpg", html)
        self.assertIn("OjasIMS", html)
        self.assertIn("Ojas Institute Management System", html)
        self.assertIn('alt="Mythri Ojas Technologies"', html)


class BrandingShellIntegrationTests(TestCase):
    def setUp(self):
        self.user = make_user(username="branding_user", role=User.Role.COUNSELLOR)
        self.client.force_login(self.user)

    def test_authenticated_shell_uses_central_branding(self):
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("mythri-ojas-logo-256.jpg", html)
        self.assertIn("ojasims-favicon.svg", html)
        self.assertIn("Anantapuramu", html)
        self.assertIn("Release 1", html)
        self.assertIn("app-topbar-brand", html)
        self.assertIn("app-brand-compact", html)
        self.assertRegex(
            html,
            r'<form method="post" action="/accounts/logout/"[^>]*>[\s\S]*?csrfmiddlewaretoken',
        )
        self.assertIn('data-nav="dashboard"', html)
        self.assertIn('data-nav="enquiry"', html)
        self.assertIn('data-nav="admissions"', html)

    def test_login_page_uses_auth_branding_without_the_shell(self):
        self.client.logout()
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "app-sidebar")
        self.assertNotContains(response, "app-shell.js")
        self.assertContains(response, "mythri-ojas-logo-256.jpg")
        self.assertContains(response, "ojas-branding--auth")
        self.assertContains(response, "Welcome back")
