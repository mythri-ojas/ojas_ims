from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.enquiries.tests.factories import make_user


class LoginPagePresentationTests(TestCase):
    def test_login_page_renders_branded_auth_layout(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("auth-shell", html)
        self.assertIn("css/auth.css", html)
        self.assertIn("js/auth.js", html)
        self.assertIn("design-tokens.css", html)
        self.assertIn("typography.css", html)
        self.assertIn("mythri-ojas-logo-256.jpg", html)
        self.assertIn("Welcome back", html)
        self.assertIn("Need assistance? Contact your administrator.", html)
        self.assertIn("Mythri Ojas Technologies Private Limited", html)
        self.assertIn("Release 1", html)
        self.assertNotIn("app-sidebar", html)
        self.assertNotIn("app-shell.js", html)
        self.assertNotIn("Forgot Password", html)
        self.assertNotIn("Remember Me", html)
        self.assertNotIn("Register", html)

    def test_login_form_preserves_django_field_names_and_csrf(self):
        response = self.client.get(reverse("login"))
        html = response.content.decode()
        self.assertIn('name="csrfmiddlewaretoken"', html)
        self.assertIn('name="username"', html)
        self.assertIn('name="password"', html)
        self.assertIn('id="id_username"', html)
        self.assertIn('id="id_password"', html)
        self.assertIn('autocomplete="username"', html)
        self.assertIn('autocomplete="current-password"', html)
        self.assertIn('id="passwordVisibilityToggle"', html)
        self.assertIn('type="button"', html)
        self.assertIn('method="post"', html)

    def test_auth_assets_are_discoverable(self):
        self.assertIsNotNone(finders.find("css/auth.css"))
        self.assertIsNotNone(finders.find("js/auth.js"))
        css = finders.find("css/auth.css")
        text = open(css, encoding="utf-8").read()
        self.assertIn(".auth-shell", text)
        self.assertIn(".auth-brand-panel", text)
        script = open(finders.find("js/auth.js"), encoding="utf-8").read()
        self.assertIn("passwordVisibilityToggle", script)
        self.assertIn("is-logo-fallback", script)


class LoginAuthenticationTests(TestCase):
    def setUp(self):
        self.user = make_user(
            username="login_user",
            role=User.Role.COUNSELLOR,
            first_name="Login",
            last_name="User",
        )

    def test_invalid_credentials_stay_on_login_with_generic_error(self):
        response = self.client.post(
            reverse("login"),
            {"username": "login_user", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("auth-alert", html)
        self.assertIn("role=\"alert\"", html)
        self.assertIn("Please enter a correct username and password", html)
        self.assertIn('value="login_user"', html)
        self.assertNotIn('value="wrong-password"', html)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_valid_login_redirects_to_dashboard(self):
        response = self.client.post(
            reverse("login"),
            {"username": "login_user", "password": "pass12345"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("dashboard"))

    def test_next_parameter_redirects_to_safe_internal_path(self):
        response = self.client.post(
            reverse("login") + "?next=/enquiries/",
            {
                "username": "login_user",
                "password": "pass12345",
                "next": "/enquiries/",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/enquiries/")

    def test_external_next_parameter_is_not_honored(self):
        response = self.client.post(
            reverse("login"),
            {
                "username": "login_user",
                "password": "pass12345",
                "next": "https://evil.example/phish",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("dashboard"))

    def test_protected_page_redirects_anonymous_users_to_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_logout_returns_to_login_and_clears_session(self):
        self.client.login(username="login_user", password="pass12345")
        response = self.client.post(reverse("logout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("login"))
        follow = self.client.get(reverse("dashboard"))
        self.assertEqual(follow.status_code, 302)
        self.assertIn("/accounts/login/", follow.url)
