from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from apps.enquiries.tests.factories import make_user


STYLESHEETS = (
    "css/design-tokens.css",
    "css/typography.css",
    "css/base.css",
    "css/components.css",
    "css/responsive.css",
)

FONT_FILES = (
    "fonts/inter/Inter-Variable-latin.woff2",
    "fonts/inter/Inter-Variable-latin-ext.woff2",
    "fonts/inter/OFL.txt",
    "fonts/plus-jakarta-sans/PlusJakartaSans-Variable-latin.woff2",
    "fonts/plus-jakarta-sans/PlusJakartaSans-Variable-latin-ext.woff2",
    "fonts/plus-jakarta-sans/OFL.txt",
)


class DesignSystemAssetTests(TestCase):
    def test_authenticated_pages_load_the_design_stylesheets(self):
        self.client.force_login(make_user())
        for url_name in ("dashboard", "enquiry_list", "admission_list"):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 200)
            html = response.content.decode()
            for sheet in STYLESHEETS:
                self.assertIn(sheet, html)

    def test_login_page_still_renders(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome back")
        self.assertContains(response, "css/auth.css")
        self.assertNotContains(response, "css/base.css")

    def test_font_and_token_files_are_discoverable(self):
        for relative_path in FONT_FILES:
            self.assertIsNotNone(finders.find(relative_path), relative_path)
        tokens = finders.find("css/design-tokens.css")
        self.assertIsNotNone(tokens)
        text = open(tokens, encoding="utf-8").read()
        self.assertIn("--ojas-brand-navy: #071B36", text)
        self.assertIn("--ojas-primary: #167D83", text)
        self.assertIn("--ojas-primary-hover: #11666D", text)
        self.assertIsNotNone(finders.find("images/branding/mythri-ojas-logo.jpg"))
