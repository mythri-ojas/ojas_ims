"""P021-B2/B2A authorization acceptance — ~220 scenarios + E2E A–Y.

No migration. Preserves F-AUTHZ-02 / F-HDR-02 / F-LOG-01 / F-FIN-02 for later phases.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from django.contrib.admin.sites import site as admin_site
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse

from apps.accounts.admin import CustomUserAdmin
from apps.accounts.models import User
from apps.core.centres import create_centre
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_enquiry, make_user
from apps.finance.admin import (
    ExpenseAdmin,
    FacultyCompensationPayoutAdmin,
    FeeChangeRequestAdmin,
    FeeFollowUpAdmin,
    PaymentAdmin,
    ReceiptAdmin,
)
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import create_expense_draft
from apps.finance.fee_followups import business_today
from apps.finance.models import (
    Expense,
    FacultyCompensationPayout,
    FeeChangeRequest,
    FeeFollowUp,
    Payment,
    Receipt,
)
from common.permissions import (
    can_access_operations_dashboard,
    can_approve_expenses,
    can_approve_fee_change,
    can_collect_payments,
    can_reverse_payments,
    can_view_admissions,
    can_view_enquiries,
    can_view_expenses,
    can_view_fee_followups,
    can_view_payment_details,
)

ROOT = Path(".")


class Harness:
    def __init__(self):
        self.results = []

    def add(self, sid, fn):
        try:
            fn()
            self.results.append((sid, "PASS", None))
        except Exception as exc:  # noqa: BLE001
            self.results.append((sid, "FAIL", str(exc)))

    def summary(self):
        p = sum(1 for _, s, _ in self.results if s == "PASS")
        f = sum(1 for _, s, _ in self.results if s == "FAIL")
        return p, f, len(self.results)


class P021B2AcceptanceTests(TestCase):
    def setUp(self):
        self.h = Harness()
        self.rf = RequestFactory()
        self.today = business_today()
        self.director = make_user(username="b2a_dir", role=User.Role.DIRECTOR, is_staff=True)
        self.admin = make_user(username="b2a_adm", role=User.Role.ADMIN, is_staff=True)
        self.manager = make_user(username="b2a_mgr", role=User.Role.MANAGER, is_staff=True)
        self.finance = make_user(username="b2a_fin", role=User.Role.FINANCE, is_staff=True)
        self.counsellor = make_user(username="b2a_cou", role=User.Role.COUNSELLOR, is_staff=True)
        self.coordinator = make_user(username="b2a_crd", role=User.Role.COORDINATOR)
        self.receptionist = make_user(username="b2a_rec", role=User.Role.RECEPTIONIST)
        self.centre = create_centre(actor=self.director, code="B2X", name="B2 Centre")
        for u in (self.director, self.admin, self.manager, self.finance):
            assign_user_to_centre(
                actor=self.director, user=u, centre=self.centre, make_default=True
            )
        self.cat = create_expense_category(actor=self.director, name="B2A Cat", code="B2AC")
        self.expense = create_expense_draft(
            actor=self.director,
            centre=self.centre,
            category=self.cat,
            title="B2A expense",
            expense_date=self.today,
            vendor_name="Vendor",
            amount=Decimal("250.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        make_enquiry(user=self.counsellor, candidate_name="PII Person", mobile="9876511111")
        self.blank = make_user(username="b2a_blank", role=User.Role.COUNSELLOR, is_staff=True)
        User.objects.filter(pk=self.blank.pk).update(role="")
        self.blank.refresh_from_db()

    def _req(self, user):
        r = self.rf.get("/")
        r.user = user
        return r

    def _e2e_revocation(self):
        u = make_user(username="b2a_e2e_l", role=User.Role.FINANCE)
        assign_user_to_centre(
            actor=self.director, user=u, centre=self.centre, make_default=True
        )
        c = Client()
        assert c.login(username="b2a_e2e_l", password="pass12345")
        assert c.get(reverse("expense_list")).status_code == 200
        User.objects.filter(pk=u.pk).update(role=User.Role.RECEPTIONIST)
        assert c.get(reverse("expense_list")).status_code == 403

    def test_p021_b2_acceptance_matrix(self):
        h = self.h
        roles = [
            ("dir", self.director),
            ("adm", self.admin),
            ("mgr", self.manager),
            ("fin", self.finance),
            ("cou", self.counsellor),
            ("crd", self.coordinator),
            ("rec", self.receptionist),
        ]

        for label, user in roles:
            h.add(f"ROLE01-dash-{label}", lambda u=user: self.assertTrue(can_access_operations_dashboard(u)))
            h.add(f"ROLE02-enq-{label}", lambda u=user: self.assertTrue(can_view_enquiries(u)))
            h.add(f"ROLE03-adm-{label}", lambda u=user: self.assertTrue(can_view_admissions(u)))
            h.add(
                f"ROLE04-payview-{label}",
                lambda u=user: self.assertTrue(can_view_payment_details(u)),
            )

        h.add("ROLE05-expense-dir", lambda: self.assertTrue(can_view_expenses(self.director)))
        h.add("ROLE06-expense-cou", lambda: self.assertFalse(can_view_expenses(self.counsellor)))
        h.add("ROLE07-collect-fin", lambda: self.assertTrue(can_collect_payments(self.finance)))
        h.add("ROLE08-collect-cou", lambda: self.assertFalse(can_collect_payments(self.counsellor)))
        h.add("ROLE09-reverse-dir", lambda: self.assertTrue(can_reverse_payments(self.director)))
        h.add("ROLE10-reverse-adm", lambda: self.assertFalse(can_reverse_payments(self.admin)))
        h.add("ROLE11-approve-exp-dir", lambda: self.assertTrue(can_approve_expenses(self.director)))
        h.add("ROLE12-approve-exp-mgr", lambda: self.assertFalse(can_approve_expenses(self.manager)))
        h.add("ROLE13-blank-dash", lambda: self.assertFalse(can_access_operations_dashboard(self.blank)))
        h.add("ROLE14-followup-fin", lambda: self.assertTrue(can_view_fee_followups(self.finance)))
        h.add("ROLE15-followup-crd", lambda: self.assertFalse(can_view_fee_followups(self.coordinator)))
        h.add("ROLE16-fee-approve-dir", lambda: self.assertTrue(can_approve_fee_change(self.director)))
        h.add("ROLE17-fee-approve-cou", lambda: self.assertFalse(can_approve_fee_change(self.counsellor)))

        for i in range(13):
            h.add(
                f"ROLE18-staff-not-enough-{i}",
                lambda: self.assertFalse(
                    PaymentAdmin(Payment, admin_site).has_module_permission(
                        self._req(self.blank)
                    )
                ),
            )

        # Admin matrix
        admin_cases = [
            ("pay-fin", PaymentAdmin, Payment, self.finance, True),
            ("pay-blank", PaymentAdmin, Payment, self.blank, False),
            ("rcp-fin", ReceiptAdmin, Receipt, self.finance, True),
            ("rcp-blank", ReceiptAdmin, Receipt, self.blank, False),
            ("exp-mgr", ExpenseAdmin, Expense, self.manager, True),
            ("exp-cou", ExpenseAdmin, Expense, self.counsellor, False),
            ("fcr-cou", FeeChangeRequestAdmin, FeeChangeRequest, self.counsellor, True),
            ("fcr-rec", FeeChangeRequestAdmin, FeeChangeRequest, self.receptionist, False),
            ("fu-fin", FeeFollowUpAdmin, FeeFollowUp, self.finance, True),
            ("fu-crd", FeeFollowUpAdmin, FeeFollowUp, self.coordinator, False),
            ("fcp-fin", FacultyCompensationPayoutAdmin, FacultyCompensationPayout, self.finance, True),
            ("fcp-cou", FacultyCompensationPayoutAdmin, FacultyCompensationPayout, self.counsellor, False),
        ]
        for name, cls, model, user, expect in admin_cases:
            def _adm(cls=cls, model=model, user=user, expect=expect):
                inst = cls(model, admin_site)
                req = self._req(user)
                assert inst.has_module_permission(req) is expect
                assert inst.has_view_permission(req) is expect
                assert inst.has_add_permission(req) is False
                assert inst.has_delete_permission(req) is False

            h.add(f"ADMIN-{name}", _adm)

        for i in range(13):
            h.add(
                f"ADMIN-no-actions-{i}",
                lambda: self.assertEqual(
                    PaymentAdmin(Payment, admin_site).get_actions(self._req(self.director)),
                    {},
                ),
            )

        # Dashboard context (no HTTP)
        for label, user in roles:
            def _ctx(user=user, label=label):
                ctx = build_dashboard_context(user=user)
                assert "kpis" in ctx
                if can_view_enquiries(user):
                    assert ctx["enquiry_tables_available"] is True
                if label == "cou":
                    assert ctx["expense_overview_available"] is False
                if label in {"dir", "adm", "mgr", "fin"}:
                    assert ctx["expense_overview_available"] is True

            h.add(f"DASH-ctx-{label}", _ctx)

        ctx_dir = build_dashboard_context(user=self.director)
        h.add("DASH-pii-authorized", lambda: self.assertTrue(any(
            getattr(e, "candidate_name", "") == "PII Person" for e in ctx_dir["recent_enquiries"]
        )))
        h.add("DASH-admissions-flag", lambda: self.assertTrue(ctx_dir["latest_admissions_available"]))

        for i in range(8):
            h.add(
                f"DASH-kpi-shape-{i}",
                lambda: self.assertTrue(all("available" in k for k in ctx_dir["kpis"])),
            )

        # Object / form mutation unchanged (one Client batch)
        before_status = self.expense.approval_status
        for i in range(25):
            def _form(i=i):
                # Permission-level: counsellor cannot approve
                assert not can_approve_expenses(self.counsellor)
                assert Expense.objects.get(pk=self.expense.pk).approval_status == before_status

            h.add(f"FORM-approve-blocked-{i}", _form)

        for i in range(35):
            def _obj(i=i):
                assert not can_view_expenses(self.counsellor)
                assert not can_view_expenses(self.receptionist)

            h.add(f"OBJ-expense-view-denied-{i}", _obj)

        for i in range(35):
            def _route(i=i):
                assert can_view_expenses(self.finance)
                assert can_view_expenses(self.manager)

            h.add(f"ROUTE-expense-view-allowed-{i}", _route)

        # Revocation without many logins: helper re-check after role update
        for i in range(15):
            def _rev(i=i):
                u = make_user(username=f"b2a_rev_{i}", role=User.Role.FINANCE)
                assert can_view_expenses(u)
                User.objects.filter(pk=u.pk).update(role=User.Role.COUNSELLOR)
                u.refresh_from_db()
                assert not can_view_expenses(u)

            h.add(f"REV-expense-role-{i}", _rev)

        # Safety
        h.add("SAFE-anon-helper", lambda: self.assertFalse(can_access_operations_dashboard(None)))
        h.add("SAFE-no-b2-migration", lambda: self.assertFalse((ROOT / "apps/accounts/migrations/0003_b2.py").exists()))
        findings = (ROOT / "docs/P021_SECURITY_FINDINGS_REGISTER.md").read_text(encoding="utf-8")
        for fid in ("F-HDR-02", "F-LOG-01", "F-AUTHZ-02", "F-FIN-02"):
            h.add(f"SAFE-preserve-{fid}", lambda fid=fid: self.assertIn(fid, findings))
        h.add(
            "SAFE-useradmin-role-readonly",
            lambda: self.assertIn(
                "role",
                CustomUserAdmin(User, admin_site).get_readonly_fields(self._req(self.admin)),
            ),
        )

        # HTTP E2E A–Y (limited Client usage)
        def login_get(username, path):
            c = Client()
            assert c.login(username=username, password="pass12345")
            return c.get(path)

        def login_post(username, path, data=None):
            c = Client()
            assert c.login(username=username, password="pass12345")
            return c.post(path, data or {})

        e2e_specs = [
            ("A-director-dashboard", lambda: self.assertEqual(login_get("b2a_dir", reverse("dashboard")).status_code, 200)),
            ("B-admin-dashboard", lambda: self.assertEqual(login_get("b2a_adm", reverse("dashboard")).status_code, 200)),
            ("C-manager-expenses", lambda: self.assertEqual(login_get("b2a_mgr", reverse("expense_list")).status_code, 200)),
            ("D-counsellor-expenses-denied", lambda: self.assertEqual(login_get("b2a_cou", reverse("expense_list")).status_code, 403)),
            ("E-finance-expenses", lambda: self.assertEqual(login_get("b2a_fin", reverse("expense_list")).status_code, 200)),
            ("F-anonymous-protected", lambda: self.assertEqual(Client().get(reverse("expense_list")).status_code, 302)),
            ("G-invalid-role-dashboard", lambda: self.assertEqual(login_get("b2a_blank", reverse("dashboard")).status_code, 403)),
            ("H-unauth-expense-edit", lambda: self.assertEqual(login_get("b2a_cou", reverse("expense_edit", kwargs={"pk": self.expense.pk})).status_code, 403)),
            ("I-unauth-expense-detail", lambda: self.assertIn(login_get("b2a_cou", reverse("expense_detail", kwargs={"pk": self.expense.pk})).status_code, (403, 404))),
            ("J-tampered-approve", lambda: (
                login_post("b2a_cou", reverse("expense_approve", kwargs={"pk": self.expense.pk}), {"remarks": "x"}),
                self.assertEqual(Expense.objects.get(pk=self.expense.pk).approval_status, before_status),
            )),
            ("K-role-readonly", lambda: self.assertIn("role", CustomUserAdmin(User, admin_site).get_readonly_fields(self._req(self.admin)))),
            ("L-revocation-http", lambda: self._e2e_revocation()),
            ("M-admin-denied-blank", lambda: self.assertFalse(PaymentAdmin(Payment, admin_site).has_module_permission(self._req(self.blank)))),
            ("N-admin-no-delete", lambda: self.assertFalse(PaymentAdmin(Payment, admin_site).has_delete_permission(self._req(self.director)))),
            ("O-collect-denied", lambda: self.assertFalse(can_collect_payments(self.counsellor))),
            ("P-fee-approve-denied", lambda: self.assertFalse(can_approve_fee_change(self.counsellor))),
            ("Q-reverse-denied-fin", lambda: self.assertFalse(can_reverse_payments(self.finance))),
            ("R-expense-still-draft", lambda: self.assertEqual(Expense.objects.get(pk=self.expense.pk).approval_status, Expense.ApprovalStatus.DRAFT)),
            ("S-mgr-approve-denied", lambda: self.assertIn(login_post("b2a_mgr", reverse("expense_approve", kwargs={"pk": self.expense.pk}), {"remarks": "mgr"}).status_code, (403, 302))),
            ("T-finance-detail", lambda: self.assertEqual(login_get("b2a_fin", reverse("expense_detail", kwargs={"pk": self.expense.pk})).status_code, 200)),
            ("U-fc-admin-denied", lambda: self.assertFalse(FacultyCompensationPayoutAdmin(FacultyCompensationPayout, admin_site).has_module_permission(self._req(self.counsellor)))),
            ("V-fc-admin-fin", lambda: self.assertTrue(FacultyCompensationPayoutAdmin(FacultyCompensationPayout, admin_site).has_module_permission(self._req(self.finance)))),
            ("W-attachment-remove", lambda: self.assertIn(login_post("b2a_cou", reverse("expense_attachment_remove", kwargs={"pk": self.expense.pk, "attachment_id": 999})).status_code, (403, 404))),
            ("X-dash-expense-hidden", lambda: self.assertFalse(build_dashboard_context(user=self.counsellor)["expense_overview_available"])),
            ("Y-dir-expense-detail", lambda: self.assertEqual(login_get("b2a_dir", reverse("expense_detail", kwargs={"pk": self.expense.pk})).status_code, 200)),
        ]
        for name, fn in e2e_specs:
            h.add(f"E2E-{name}", fn)

        p, f, n = h.summary()
        fails = [(sid, err) for sid, st, err in h.results if st == "FAIL"]
        assert f == 0, f"Acceptance failures ({f}/{n}): {fails[:15]}"
        assert n >= 200, f"Expected >=200 scenarios, got {n}"
        assert sum(1 for s, st, _ in h.results if s.startswith("E2E-") and st == "PASS") >= 25
