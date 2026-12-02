import re
from pathlib import Path

from django.contrib.auth.models import AnonymousUser
from django.contrib.staticfiles import finders
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import resolve, reverse

from apps.accounts.models import User
from apps.core.templatetags.shell import (
    nav_current,
    user_initials,
    user_label,
    user_role_label,
)
from apps.enquiries.tests.factories import make_course, make_enquiry, make_user


def _nav_anchor(html, section):
    match = re.search(rf'<a\b[^>]*data-nav="{section}"[^>]*>', html)
    return match.group(0) if match else ""


def _breadcrumb(html):
    match = re.search(r'<nav class="app-breadcrumbs"[\s\S]*?</nav>', html)
    return match.group(0) if match else ""


class ShellHelperTests(SimpleTestCase):
    def test_nav_current_follows_named_routes(self):
        request = RequestFactory().get("/")
        request.resolver_match = resolve("/")
        self.assertEqual(nav_current({"request": request}, "dashboard"), "page")
        self.assertEqual(nav_current({"request": request}, "enquiry"), "")

        request.resolver_match = resolve("/enquiries/new/")
        self.assertEqual(nav_current({"request": request}, "enquiry"), "page")

        request.resolver_match = resolve("/enquiries/8/")
        self.assertEqual(nav_current({"request": request}, "enquiry"), "page")
        self.assertEqual(nav_current({"request": request}, "admissions"), "")

        request.resolver_match = resolve("/enquiries/8/edit/")
        self.assertEqual(nav_current({"request": request}, "enquiry"), "page")

        request.resolver_match = resolve("/enquiries/8/follow-ups/new/")
        self.assertEqual(nav_current({"request": request}, "enquiry"), "page")

        request.resolver_match = resolve("/courses/")
        self.assertEqual(nav_current({"request": request}, "courses"), "page")
        self.assertEqual(nav_current({"request": request}, "enquiry"), "")

        request.resolver_match = resolve("/faculty/")
        self.assertEqual(nav_current({"request": request}, "faculty"), "page")
        self.assertEqual(nav_current({"request": request}, "courses"), "")

        request.resolver_match = resolve("/batches/")
        self.assertEqual(nav_current({"request": request}, "batches"), "page")
        self.assertEqual(nav_current({"request": request}, "faculty"), "")

        request.resolver_match = resolve("/admissions/")
        self.assertEqual(nav_current({"request": request}, "admissions"), "page")
        self.assertEqual(nav_current({"request": request}, "dashboard"), "")

        request.resolver_match = resolve("/finance/fee-dues/")
        self.assertEqual(nav_current({"request": request}, "fee_dues"), "page")
        self.assertEqual(nav_current({"request": request}, "admissions"), "")

        request.resolver_match = resolve("/admin/")
        self.assertEqual(nav_current({"request": request}, "dashboard"), "")
        self.assertEqual(nav_current({"request": request}, "enquiry"), "")
        self.assertEqual(nav_current({"request": request}, "admissions"), "")
        self.assertEqual(nav_current({"request": request}, "courses"), "")
        self.assertEqual(nav_current({"request": request}, "faculty"), "")
        self.assertEqual(nav_current({"request": request}, "batches"), "")
        self.assertEqual(nav_current({"request": request}, "fee_dues"), "")

    def test_nav_current_without_a_match_is_empty(self):
        self.assertEqual(nav_current({}, "dashboard"), "")
        self.assertEqual(nav_current({"request": None}, "enquiry"), "")
        request = RequestFactory().get("/")
        self.assertEqual(nav_current({"request": request}, "dashboard"), "")

    def test_user_label_and_initials_use_the_account_or_a_safe_fallback(self):
        anonymous = AnonymousUser()
        self.assertEqual(user_label(anonymous), "Account")
        self.assertEqual(user_initials(anonymous), "OJ")
        self.assertEqual(user_role_label(anonymous), "")

        named = User(
            username="ignored",
            first_name="Venu",
            last_name="Prasad",
            role=User.Role.MANAGER,
        )
        self.assertEqual(user_label(named), "Venu Prasad")
        self.assertEqual(user_initials(named), "VP")
        self.assertEqual(user_role_label(named), "Manager")

        username_only = User(username="shelluser", role=User.Role.RECEPTIONIST)
        self.assertEqual(user_label(username_only), "shelluser")
        self.assertEqual(user_initials(username_only), "SH")
        self.assertEqual(user_role_label(username_only), "Receptionist")

        blank = User(username="...")
        self.assertEqual(user_initials(blank), "OJ")


class ApplicationShellTests(TestCase):
    def setUp(self):
        self.user = make_user(
            username="shell_counsellor",
            first_name="Venu",
            last_name="Prasad",
            role=User.Role.COUNSELLOR,
        )
        self.finance = make_user(
            username="shell_finance",
            role=User.Role.FINANCE,
        )
        self.course = make_course(name="Shell Course")
        self.client.force_login(self.user)

    def test_authenticated_shell_renders_navigation_and_logout(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Skip to main content", html)
        self.assertIn('id="main-content"', html)
        self.assertIn('id="appSidebar"', html)
        self.assertIn("offcanvas-lg", html)
        self.assertIn("Anantapuramu", html)
        self.assertIn("Release 1", html)
        self.assertIn("Mythri Ojas Technologies", html)
        self.assertIn('data-brand-slot="logo"', html)
        self.assertIn("mythri-ojas-logo-256.jpg", html)
        self.assertIn("ojasims-favicon.svg", html)
        self.assertIn('data-ojas-branding', html)
        self.assertIn('href="/"', html)
        self.assertIn(f'href="{reverse("enquiry_list")}"', html)
        self.assertIn(f'href="{reverse("admission_list")}"', html)
        self.assertIn(f'href="{reverse("fee_dues_list")}"', html)
        self.assertIn('data-nav="fee_dues"', html)
        self.assertIn("js/app-shell.js", html)
        self.assertIn("ojasims.ui.sidebarCollapsed", html)
        self.assertRegex(
            html,
            r'<form method="post" action="/accounts/logout/"[^>]*>[\s\S]*?csrfmiddlewaretoken',
        )
        self.assertNotIn('href="/accounts/logout/"', html)
        self.assertIn("Venu Prasad", html)
        self.assertIn("Counsellor", html)
        self.assertIn(">VP<", html)
        self.assertIn('aria-label="Account menu for Venu Prasad"', html)

    def test_active_navigation_follows_the_current_route(self):
        cases = {
            "dashboard": reverse("dashboard"),
            "enquiry": reverse("enquiry_list"),
            "admissions": reverse("admission_list"),
        }
        for section, url in cases.items():
            with self.subTest(section=section):
                html = self.client.get(url).content.decode()
                anchor = _nav_anchor(html, section)
                self.assertIn('aria-current="page"', anchor)
                self.assertIn("is-active", anchor)
                for other in cases:
                    if other == section:
                        continue
                    self.assertNotIn('aria-current="page"', _nav_anchor(html, other))

        enquiry = make_enquiry(user=self.user, course=self.course)
        for url in (
            reverse("enquiry_detail", args=[enquiry.pk]),
            reverse("enquiry_update", args=[enquiry.pk]),
        ):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertIn('aria-current="page"', _nav_anchor(html, "enquiry"))
                self.assertNotIn('aria-current="page"', _nav_anchor(html, "dashboard"))

    def test_breadcrumbs_use_known_routes(self):
        dashboard = _breadcrumb(self.client.get(reverse("dashboard")).content.decode())
        self.assertIn("Dashboard", dashboard)
        self.assertNotIn("enquiry_list", dashboard)

        enquiry = _breadcrumb(self.client.get(reverse("enquiry_list")).content.decode())
        self.assertIn(">Enquiry</li>", enquiry.replace(" ", "").replace("\n", "") or enquiry)
        self.assertIn("Enquiry", enquiry)
        self.assertNotIn("New Enquiry", enquiry)

        created = _breadcrumb(self.client.get(reverse("enquiry_create")).content.decode())
        self.assertIn("New Enquiry", created)
        self.assertIn(reverse("enquiry_list"), created)

        enquiry = make_enquiry(user=self.user, course=self.course, candidate_name="Shell Candidate")
        detail = _breadcrumb(
            self.client.get(reverse("enquiry_detail", args=[enquiry.pk])).content.decode()
        )
        self.assertIn("Details", detail)
        self.assertIn(reverse("enquiry_list"), detail)

        edit = _breadcrumb(
            self.client.get(reverse("enquiry_update", args=[enquiry.pk])).content.decode()
        )
        self.assertIn("Edit Enquiry", edit)

        admissions = _breadcrumb(self.client.get(reverse("admission_list")).content.decode())
        self.assertIn("Admissions", admissions)

    def test_existing_roles_still_see_the_same_navigation(self):
        for user in (self.user, self.finance):
            self.client.force_login(user)
            html = self.client.get(reverse("dashboard")).content.decode()
            for section in (
                "dashboard",
                "enquiry",
                "courses",
                "faculty",
                "batches",
                "admissions",
            ):
                self.assertIn(f'data-nav="{section}"', html)

    def test_long_username_is_rendered_in_the_profile_control(self):
        long_name = "a" * 40
        self.client.force_login(make_user(username=long_name, role=User.Role.COORDINATOR))
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn(long_name, html)
        self.assertIn("app-user-name", html)
        self.assertIn("Coordinator", html)

    def test_django_message_is_rendered_once_in_the_shell(self):
        response = self.client.post(
            reverse("enquiry_create"),
            {
                "candidate_name": "Sneha Reddy",
                "mobile": "9123456789",
                "course": self.course.pk,
                "source": "PHONE",
                "status": "NEW",
                "remarks": "Called after ads",
                "next_follow_up_at": "",
                "next_follow_up_action": "",
                "assigned_to": "",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertEqual(html.count("created for"), 1)
        self.assertEqual(html.count("alert-success"), 1)
        self.assertIn('class="app-messages"', html)
        self.assertIn('role="status"', html)

    def test_login_page_does_not_use_the_shell(self):
        self.client.logout()
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "app-sidebar")
        self.assertNotContains(response, "app-topbar")
        self.assertNotContains(response, "app-shell.js")
        self.assertContains(response, "auth-shell")
        self.assertContains(response, "Welcome back")

    def test_shell_assets_keep_the_layout_tokens(self):
        tokens = Path(finders.find("css/design-tokens.css")).read_text(encoding="utf-8")
        self.assertIn("--ojas-sidebar-width: 256px", tokens)
        self.assertIn("--ojas-sidebar-width-collapsed: 76px", tokens)
        self.assertIn("--ojas-topbar-height: 64px", tokens)

        shell = Path(finders.find("css/base.css")).read_text(encoding="utf-8")
        self.assertIn("var(--ojas-sidebar)", shell)
        self.assertIn("992px", shell)
        self.assertNotIn("#17324d", shell)

        script = Path(finders.find("js/app-shell.js")).read_text(encoding="utf-8")
        self.assertIn("ojasims.ui.sidebarCollapsed", script)
        self.assertIn("Offcanvas", script)
        self.assertIn("data-ojas-brand-logo", script)
        self.assertIn("is-logo-fallback", script)
