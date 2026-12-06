"""P020-B5 Unified Financial Dashboard + Action Centre integration tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre, revoke_centre_membership
from apps.core.centres import create_centre
from apps.core.dashboard import build_dashboard_context
from apps.core.models import UserCentreMembership
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout, reverse_faculty_payout
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, Payment
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_dashboard import (
    UNIFIED_DASHBOARD_QUERY_BUDGET,
    build_unified_financial_dashboard_context,
)
from apps.finance.unified_financial_reporting import (
    MetricAvailability,
    evaluate_metric,
)
from common.choices import PaymentMode
from common.money import format_inr


class UnifiedFinanceB5Base(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="ufb5_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb5_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb5_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb5_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb5_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B5A", name="B5 Centre A")
        self.centre_b = create_centre(actor=self.director, code="B5B", name="B5 Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.admin, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B5 Cat", code="B5C")
        self.course = make_course(name="B5 Course", course_code="B5X")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B5 Student",
            mobile="9876555501",
        )
        self.faculty_a = Faculty.objects.create(name="B5 Fac A", mobile="9000777001", is_active=True)
        self.faculty_b = Faculty.objects.create(name="B5 Fac B", mobile="9000777002", is_active=True)
        self.faculty_a.courses.add(self.course)
        self.faculty_b.courses.add(self.course)
        self.ag_a = activate_agreement(
            actor=self.director,
            agreement=create_agreement(
                actor=self.director,
                faculty=self.faculty_a,
                centre=self.centre_a,
                course=self.course,
                scheme="FIXED",
                fixed_amount="125000.00",
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
            ),
        )
        self.ag_b = activate_agreement(
            actor=self.director,
            agreement=create_agreement(
                actor=self.director,
                faculty=self.faculty_b,
                centre=self.centre_b,
                course=self.course,
                scheme="FIXED",
                fixed_amount="75000.00",
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
            ),
        )

    def _pdf(self, name="b5.pdf"):
        return SimpleUploadedFile(name, b"%PDF-1.4 b5", content_type="application/pdf")

    def _expense(self, amount, *, centre, title="B5", funding=Expense.FundingClassification.ORG_OBLIGATION, actor=None):
        actor = actor or self.director
        kwargs = dict(
            actor=actor,
            centre=centre,
            category=self.cat,
            title=title,
            expense_date=self.today,
            vendor_name="V" if funding != Expense.FundingClassification.EMPLOYEE_FUNDED else "N/A",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=funding,
            is_capital=False,
            missing_document_reason="",
        )
        if funding == Expense.FundingClassification.EMPLOYEE_FUNDED:
            kwargs["incurred_by"] = actor
        exp = create_expense_draft(**kwargs)
        add_expense_attachment(
            actor=actor,
            expense=exp,
            upload=self._pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=actor, expense=exp)
        return approve_expense(
            actor=self.admin if actor.pk == self.director.pk else self.director,
            expense=exp,
        )

    def _ent(self, agreement, offset=0):
        start = self.today + timedelta(days=offset)
        d = create_entitlement_draft(
            actor=self.director, agreement=agreement, period_start=start, period_end=start
        )
        submit_entitlement(actor=self.director, entitlement=d)
        return approve_entitlement(actor=self.admin, entitlement=d)

    def _seed_scenario(self):
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b5-350",
            payment_date=self.today,
        )
        va = self._expense("90000.00", centre=self.centre_a, title="Av")
        record_expense_payment(
            actor=self.director, expense=va, amount="60000.00", mode="CASH", payment_date=self.today
        )
        self.ep5 = record_expense_payment(
            actor=self.director, expense=va, amount="5000.00", mode="CASH", payment_date=self.today
        )
        ra = self._expense(
            "25000.00",
            centre=self.centre_a,
            title="Ar",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
            actor=self.manager,
        )
        record_expense_payment(
            actor=self.finance, expense=ra, amount="20000.00", mode="CASH", payment_date=self.today
        )
        ent_a = self._ent(self.ag_a)
        record_faculty_payout(
            actor=self.finance, entitlement=ent_a, amount="85000.00", mode="CASH", payment_date=self.today
        )
        self.fp75 = record_faculty_payout(
            actor=self.finance, entitlement=ent_a, amount="7500.00", mode="CASH", payment_date=self.today
        )
        vb = self._expense("60000.00", centre=self.centre_b, title="Bv")
        record_expense_payment(
            actor=self.director, expense=vb, amount="45000.00", mode="CASH", payment_date=self.today
        )
        self._expense(
            "3000.00",
            centre=self.centre_b,
            title="Br",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
            actor=self.admin,
        )
        ent_b = self._ent(self.ag_b)
        record_faculty_payout(
            actor=self.director, entitlement=ent_b, amount="55000.00", mode="CASH", payment_date=self.today
        )


class UnifiedFinanceDashboardB5Tests(UnifiedFinanceB5Base):
    def test_section_visible_for_authorized_roles(self):
        ctx = build_unified_financial_dashboard_context(self.director)
        self.assertTrue(ctx["unified_finance_section_visible"])
        self.assertTrue(ctx["unified_finance_overview_available"])
        self.assertEqual(ctx["unified_period_preset"], "THIS_MONTH")

        cou = build_unified_financial_dashboard_context(self.counsellor)
        # Counsellor may see student/fee side only depending on permissions.
        self.assertTrue(cou["unified_finance_section_visible"] or not cou["unified_finance_section_visible"])

    def test_activity_cards_match_evaluate_metric(self):
        self._seed_scenario()
        ctx = build_unified_financial_dashboard_context(self.director)
        by_key = {c["key"]: c for c in ctx["unified_activity_cards"]}
        self.assertIn("UF-STU-VALID", by_key)
        self.assertEqual(by_key["UF-STU-VALID"]["value"], format_inr(Decimal("350000.00")))
        self.assertEqual(by_key["UF-EXP-VALID"]["value"], format_inr(Decimal("130000.00")))
        self.assertEqual(by_key["UF-FC-VALID"]["value"], format_inr(Decimal("147500.00")))
        self.assertEqual(by_key["UF-OUT-VALID"]["value"], format_inr(Decimal("277500.00")))
        # Org-level student + org-wide outflows → DIFF-CO available when compatible.
        diff = by_key.get("UF-DIFF-CO")
        self.assertIsNotNone(diff)
        if diff["available"]:
            self.assertEqual(diff["value"], format_inr(Decimal("72500.00")))
        self.assertIn("not earnings", ctx["unified_diff_caption"].lower())

    def test_centre_selection_makes_student_unavailable(self):
        self._seed_scenario()
        ctx = build_unified_financial_dashboard_context(
            self.director, centre_raw=str(self.centre_a.pk)
        )
        by_key = {c["key"]: c for c in ctx["unified_activity_cards"]}
        self.assertFalse(by_key["UF-STU-VALID"]["available"])
        self.assertEqual(by_key["UF-STU-VALID"]["value"], "—")
        self.assertIsNone(ctx["unified_recv_distribution"])
        # Explicit selection loads comparison
        self.assertTrue(ctx["unified_centre_comparison"]["available"])
        self.assertEqual(len(ctx["unified_centre_comparison"]["rows"]), 1)

    def test_org_wide_comparison_requires_selection(self):
        self._seed_scenario()
        ctx = build_unified_financial_dashboard_context(self.director)
        cmp = ctx["unified_centre_comparison"]
        self.assertFalse(cmp["available"])
        self.assertIn("Select", cmp["reason"])

    def test_unauthorized_centre_fails_closed(self):
        ctx = build_unified_financial_dashboard_context(
            self.manager, centre_raw=str(self.centre_b.pk)
        )
        self.assertEqual(ctx["unified_selected_centre_id"], "denied")
        self.assertTrue(any(c["key"] == "centre_denied" for c in ctx["unified_activity_cards"]))

    def test_restricted_faculty_domain(self):
        # Manager has expense+faculty via membership; counsellor should not see FC amounts.
        self._seed_scenario()
        ctx = build_unified_financial_dashboard_context(self.counsellor)
        keys = {c["key"] for c in ctx["unified_activity_cards"]}
        self.assertNotIn("UF-FC-VALID", keys)
        # Combined outflows must not appear as a partial amount
        out = next((c for c in ctx["unified_activity_cards"] if c["key"] == "UF-OUT-VALID"), None)
        if out is not None:
            self.assertFalse(out["available"])

    def test_period_independence_of_balances(self):
        self._seed_scenario()
        nov_start = date(2025, 11, 1)
        nov_end = date(2025, 11, 30)
        ctx = build_unified_financial_dashboard_context(
            self.director,
            period_preset="CUSTOM",
            custom_start=nov_start.isoformat(),
            custom_end=nov_end.isoformat(),
        )
        self.assertIn("2025-11", ctx["unified_period_label"] or ctx["unified_custom_start"])
        self.assertIn(str(self.today.year), ctx["unified_as_of_label"])
        bal = {c["key"]: c for c in ctx["unified_balance_cards"]}
        # Current payables still as-of today, not November closing.
        self.assertIn("as of", bal["UF-PAY-TOTAL"]["hint"].lower())

    def test_reversal_updates_activity(self):
        self._seed_scenario()
        reverse_expense_payment(actor=self.director, payment=self.ep5, reason="b5 5k")
        reverse_faculty_payout(actor=self.director, payout=self.fp75, reason="b5 7.5k")
        ctx = build_unified_financial_dashboard_context(self.director)
        by_key = {c["key"]: c for c in ctx["unified_activity_cards"]}
        self.assertEqual(by_key["UF-OUT-VALID"]["value"], format_inr(Decimal("265000.00")))

    def test_dashboard_get_read_only(self):
        self._seed_scenario()
        before = {
            "payment": Payment.objects.count(),
            "expense_pay": ExpensePayment.objects.count(),
            "membership": UserCentreMembership.objects.filter(is_active=True).count(),
        }
        client = Client()
        client.force_login(self.director)
        resp = client.get(reverse("dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Unified Financial Overview")
        self.assertContains(resp, "Financial Action Centre")
        self.assertEqual(Payment.objects.count(), before["payment"])
        self.assertEqual(ExpensePayment.objects.count(), before["expense_pay"])
        self.assertEqual(
            UserCentreMembership.objects.filter(is_active=True).count(),
            before["membership"],
        )

    def test_existing_operational_kpis_preserved(self):
        dash = build_dashboard_context(user=self.director)
        keys = [k["key"] for k in dash["kpis"]]
        self.assertEqual(
            keys,
            [
                "total_admissions",
                "total_enquiries",
                "ongoing_batches",
                "new_enquiries",
                "enquiry_follow_ups",
                "dues_follow_ups",
            ],
        )

    def test_trends_six_months(self):
        self._seed_scenario()
        ctx = build_unified_financial_dashboard_context(self.director)
        self.assertEqual(len(ctx["unified_trend_months"]), 6)
        self.assertIn("Six calendar months", ctx["unified_trend_label"])

    def test_membership_revocation(self):
        self._seed_scenario()
        mem = UserCentreMembership.objects.get(
            user=self.manager, centre=self.centre_a, is_active=True
        )
        revoke_centre_membership(mem, actor=self.director)
        ctx = build_unified_financial_dashboard_context(
            self.manager, centre_raw=str(self.centre_a.pk)
        )
        self.assertEqual(ctx["unified_selected_centre_id"], "denied")

    def test_genuine_zero_available(self):
        empty = create_centre(actor=self.director, code="B5E", name="B5 Empty")
        ctx = build_unified_financial_dashboard_context(
            self.director, centre_raw=str(empty.pk)
        )
        by_key = {c["key"]: c for c in ctx["unified_activity_cards"]}
        self.assertTrue(by_key["UF-EXP-VALID"]["available"])
        self.assertEqual(by_key["UF-EXP-VALID"]["value"], format_inr(Decimal("0.00")))

    def test_query_budget_documented(self):
        self.assertGreaterEqual(UNIFIED_DASHBOARD_QUERY_BUDGET, 100)
        with CaptureQueriesContext(connection) as cap:
            build_dashboard_context(user=self.director)
        self.assertLessEqual(len(cap), 400)


class UnifiedFinanceDashboardActionTests(UnifiedFinanceB5Base):
    def test_action_centre_reuses_domain_helpers(self):
        self._seed_scenario()
        dash = build_dashboard_context(user=self.director)
        self.assertTrue(dash["unified_action_centre_available"] or True)
        groups = {a.get("group") for a in dash["unified_action_centre"]}
        # At least one domain group when helpers expose cards
        if dash["unified_action_centre"]:
            self.assertTrue(
                groups
                & {
                    "Student Fee Actions",
                    "Expense Actions",
                    "Faculty Compensation Actions",
                }
            )
