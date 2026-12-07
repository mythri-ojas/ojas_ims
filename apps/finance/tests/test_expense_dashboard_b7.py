"""P018-B7 dashboard expense integration — core, reconciliation, E2E A–T highlights."""

from __future__ import annotations

import tempfile
from datetime import date, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre, revoke_centre_membership
from apps.core.centres import create_centre
from apps.core.dashboard import build_dashboard_context
from apps.core.models import UserCentreMembership
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_dashboard import build_expense_dashboard_context
from apps.finance.expense_payments import (
    record_expense_payment,
    reverse_expense_payment,
)
from apps.finance.expense_report_periods import resolve_report_period
from apps.finance.expense_reports import (
    current_approved_obligations,
    payment_activity_for_period,
)
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, RecurringExpense
from apps.finance.recurring_expenses import (
    create_recurring_expense,
    generate_expense_from_occurrence,
    list_eligible_virtual_occurrences,
)


def _pdf(name="bill.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 test", content_type="application/pdf")


class ExpenseDashboardB7Base(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        self.settings_override.enable()
        self.director = make_user(username="b7_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b7_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="b7_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b7_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="b7_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B7A", name="Dash Centre A")
        self.centre_b = create_centre(actor=self.director, code="B7B", name="Dash Centre B")
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_a)
        assign_user_to_centre(actor=self.director, user=self.finance, centre=self.centre_a)
        assign_user_to_centre(actor=self.director, user=self.admin, centre=self.centre_a)
        self.cat_rent = create_expense_category(actor=self.director, name="Rent", code="RNT7")
        self.cat_util = create_expense_category(
            actor=self.director, name="Utilities", code="UTL7"
        )
        self.cat_reimb = create_expense_category(
            actor=self.director, name="Staff claims", code="CLM7"
        )

    def tearDown(self):
        self.settings_override.disable()

    def _create_approved(
        self,
        *,
        title,
        amount,
        category=None,
        centre=None,
        funding=Expense.FundingClassification.ORG_OBLIGATION,
        expense_date=None,
        actor=None,
    ):
        actor = actor or self.manager
        centre = centre or self.centre_a
        category = category or self.cat_rent
        today = business_today()
        use_date = expense_date or today
        draft_kwargs = {}
        if use_date < today:
            draft_kwargs["backdated_reason"] = "Authorized historical expense date"
        exp = create_expense_draft(
            actor=actor,
            centre=centre,
            category=category,
            title=title,
            expense_date=use_date,
            vendor_name=(
                "Vendor Co"
                if funding != Expense.FundingClassification.EMPLOYEE_FUNDED
                else "N/A"
            ),
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=funding,
            is_capital=False,
            missing_document_reason="",
            incurred_by=(
                self.manager
                if funding == Expense.FundingClassification.EMPLOYEE_FUNDED
                else None
            ),
            **draft_kwargs,
        )
        add_expense_attachment(
            actor=actor,
            expense=exp,
            upload=_pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=actor, expense=exp)
        approve_expense(actor=self.director, expense=exp)
        exp.refresh_from_db()
        return exp


class ExpenseDashboardVisibilityTests(ExpenseDashboardB7Base):
    def test_counsellor_expense_section_hidden(self):
        ctx = build_expense_dashboard_context(self.counsellor)
        self.assertFalse(ctx["expense_overview_available"])
        self.assertEqual(ctx["expense_financial_cards"], [])
        dash = build_dashboard_context(user=self.counsellor)
        self.assertFalse(dash["expense_overview_available"])
        self.client.force_login(self.counsellor)
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertNotIn("Expense Overview", html)
        self.assertIn("Fee Dues", html)
        self.assertIn("Total Admissions", html)

    def test_director_sees_expense_overview(self):
        self._create_approved(title="Visible rent", amount="1000.00")
        self.client.force_login(self.director)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Expense Overview", html)
        self.assertIn("Expense Action Centre", html)
        self.assertIn("Monthly Expense Trend", html)
        self.assertIn("Recent Expense Records", html)
        self.assertIn("Total Admissions", html)
        self.assertIn("Fee Dues", html)


class ExpenseDashboardReconciliationTests(ExpenseDashboardB7Base):
    def test_mandatory_financial_reconciliation(self):
        rent = self._create_approved(
            title="Office rent", amount="34300.00", category=self.cat_rent
        )
        elec = self._create_approved(
            title="Electricity", amount="6500.00", category=self.cat_util
        )
        reimb = self._create_approved(
            title="Travel claim",
            amount="2500.00",
            category=self.cat_reimb,
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
        )
        record_expense_payment(
            actor=self.finance,
            expense=rent,
            amount=Decimal("20000.00"),
            mode=ExpensePayment.Mode.BANK_TRANSFER,
            transaction_reference="NEFT-R7",
        )
        elec_pay = record_expense_payment(
            actor=self.finance,
            expense=elec,
            amount=Decimal("6500.00"),
            mode=ExpensePayment.Mode.UPI,
            transaction_reference="UPI-E7",
        )
        record_expense_payment(
            actor=self.finance,
            expense=reimb,
            amount=Decimal("1000.00"),
            mode=ExpensePayment.Mode.CASH,
        )

        ctx = build_expense_dashboard_context(self.director)
        cards = {c["key"]: c for c in ctx["expense_financial_cards"]}
        self.assertEqual(cards["approved_obligations_month"]["amount"], Decimal("43300.00"))
        self.assertEqual(cards["vendor_payables"]["amount"], Decimal("14300.00"))
        self.assertEqual(cards["reimbursement_payables"]["amount"], Decimal("1500.00"))
        # Valid recorded payments this month includes all three.
        self.assertEqual(cards["valid_payments_month"]["amount"], Decimal("27500.00"))

        reverse_expense_payment(
            actor=self.director, payment=elec_pay, reason="Wrong electricity posting"
        )
        ctx2 = build_expense_dashboard_context(self.director)
        cards2 = {c["key"]: c for c in ctx2["expense_financial_cards"]}
        self.assertEqual(cards2["approved_obligations_month"]["amount"], Decimal("43300.00"))
        self.assertEqual(cards2["valid_payments_month"]["amount"], Decimal("21000.00"))
        self.assertEqual(cards2["vendor_payables"]["amount"], Decimal("20800.00"))
        self.assertEqual(cards2["reimbursement_payables"]["amount"], Decimal("1500.00"))
        self.assertEqual(
            ctx2["expense_reversal_month"]["reversals"], Decimal("6500.00")
        )
        # Reconcile with B6 helpers.
        obl = current_approved_obligations(self.director)
        self.assertEqual(obl.vendor_payable, cards2["vendor_payables"]["amount"])
        self.assertEqual(
            obl.reimbursement_payable, cards2["reimbursement_payables"]["amount"]
        )
        month = resolve_report_period(preset="THIS_MONTH")
        pay = payment_activity_for_period(self.director, month)
        self.assertEqual(pay.valid_posted_amount, cards2["valid_payments_month"]["amount"])
        self.assertIn("accounting corrections", ctx2["expense_reversal_month"]["hint"].lower())
        self.assertIn("not cash returned", ctx2["expense_reversal_month"]["hint"].lower())

    def test_recurring_estimate_excluded_until_approved(self):
        today = business_today()
        recurring = create_recurring_expense(
            actor=self.director,
            centre=self.centre_a,
            category=self.cat_rent,
            title="Monthly rent template",
            description="Dashboard recurring",
            frequency=RecurringExpense.Frequency.MONTHLY,
            amount_type=RecurringExpense.AmountType.FIXED,
            expected_amount=Decimal("34300.00"),
            vendor_name="Landlord",
            vendor_contact="",
            start_date=today - timedelta(days=70),
            schedule_anchor_date=(
                date(today.year, today.month, 5)
                if today.day >= 5
                else date(today.year, today.month, 1)
            ),
            end_date=None,
        )
        ctx0 = build_expense_dashboard_context(self.director)
        self.assertEqual(
            ctx0["expense_financial_cards"][0]["amount"], Decimal("0.00")
        )
        virtuals = list_eligible_virtual_occurrences(recurring, upcoming_days=60)
        self.assertTrue(virtuals)
        item = virtuals[0]
        _occ, exp = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=recurring,
            period_key=item.period_key,
            series_index=item.series_index,
        )
        ctx_draft = build_expense_dashboard_context(self.director)
        self.assertEqual(
            {c["key"]: c for c in ctx_draft["expense_financial_cards"]}[
                "approved_obligations_month"
            ]["amount"],
            Decimal("0.00"),
        )
        submit_expense(actor=self.manager, expense=exp)
        approve_expense(actor=self.director, expense=exp)
        ctx_appr = build_expense_dashboard_context(self.director)
        cards = {c["key"]: c for c in ctx_appr["expense_financial_cards"]}
        self.assertEqual(cards["approved_obligations_month"]["amount"], Decimal("34300.00"))
        record_expense_payment(
            actor=self.finance,
            expense=exp,
            amount=Decimal("34300.00"),
            mode=ExpensePayment.Mode.BANK_TRANSFER,
            transaction_reference="NEFT-REC",
        )
        ctx_pay = build_expense_dashboard_context(self.director)
        cards_pay = {c["key"]: c for c in ctx_pay["expense_financial_cards"]}
        self.assertEqual(cards_pay["valid_payments_month"]["amount"], Decimal("34300.00"))
        # Estimate must not double-count.
        self.assertEqual(cards_pay["approved_obligations_month"]["amount"], Decimal("34300.00"))


class ExpenseDashboardCentreIsolationTests(ExpenseDashboardB7Base):
    def test_centre_isolation_and_revocation(self):
        self._create_approved(
            title="A rent", amount="1000.00", centre=self.centre_a
        )
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_b)
        mgr_b = make_user(username="b7_mgr_b", role=User.Role.MANAGER)
        assign_user_to_centre(actor=self.director, user=mgr_b, centre=self.centre_b)
        create_expense_draft(
            actor=mgr_b,
            centre=self.centre_b,
            category=self.cat_rent,
            title="B draft only",
            expense_date=business_today(),
            vendor_name="Other",
            amount=Decimal("9999.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        # Approved only on A for manager A scope.
        exp_b = self._create_approved(
            title="B rent",
            amount="5000.00",
            centre=self.centre_b,
            actor=mgr_b,
        )
        self.assertEqual(exp_b.centre_id, self.centre_b.pk)

        ctx_dir = build_expense_dashboard_context(self.director)
        cards_dir = {c["key"]: c for c in ctx_dir["expense_financial_cards"]}
        self.assertEqual(cards_dir["approved_obligations_month"]["amount"], Decimal("6000.00"))

        ctx_mgr = build_expense_dashboard_context(self.manager)
        # Manager still assigned to A (and B after assign) — org membership may include both.
        # Revoke B membership from manager if present, keep A.
        # Ensure finance sees only A.
        ctx_fin = build_expense_dashboard_context(self.finance)
        cards_fin = {c["key"]: c for c in ctx_fin["expense_financial_cards"]}
        self.assertEqual(cards_fin["approved_obligations_month"]["amount"], Decimal("1000.00"))

        membership = UserCentreMembership.objects.get(
            user=self.finance, centre=self.centre_a, is_active=True
        )
        revoke_centre_membership(membership, actor=self.director)
        ctx_revoked = build_expense_dashboard_context(self.finance)
        cards_rev = {c["key"]: c for c in ctx_revoked["expense_financial_cards"]}
        self.assertEqual(cards_rev["approved_obligations_month"]["amount"], Decimal("0.00"))


class ExpenseDashboardDateBasisTests(ExpenseDashboardB7Base):
    def test_cross_month_payment_vs_obligation(self):
        nov = date(2026, 11, 15)
        rent = self._create_approved(
            title="Nov rent", amount="10000.00", expense_date=nov
        )
        pay = record_expense_payment(
            actor=self.finance,
            expense=rent,
            amount=Decimal("10000.00"),
            mode=ExpensePayment.Mode.CASH,
            payment_date=nov,
            backdate_reason="Historical November payment",
        )
        reverse_expense_payment(
            actor=self.director, payment=pay, reason="December correction"
        )
        # as_of must include the reversal business date (business_today), while
        # keeping November obligations outside the current calendar month.
        as_of = business_today()
        ctx = build_expense_dashboard_context(self.director, as_of=as_of)
        cards = {c["key"]: c for c in ctx["expense_financial_cards"]}
        self.assertEqual(cards["approved_obligations_month"]["amount"], Decimal("0.00"))
        # Current payable still reflects unpaid approved expense.
        self.assertEqual(cards["vendor_payables"]["amount"], Decimal("10000.00"))
        # December reversal adjustment appears in month reversal layer.
        self.assertEqual(ctx["expense_reversal_month"]["reversals"], Decimal("10000.00"))


class ExpenseDashboardPreservationTests(ExpenseDashboardB7Base):
    def test_existing_kpis_and_fee_dues_preserved(self):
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
        self.assertTrue(
            dash["fee_dues_overview_available"] or dash["fee_dues_followup_centre_available"]
        )
        self.assertTrue(dash["expense_overview_available"])

    def test_get_dashboard_immutable(self):
        self._create_approved(title="Immutable", amount="100.00")
        before = Expense.objects.count()
        self.client.force_login(self.director)
        self.client.get(reverse("dashboard"))
        self.assertEqual(Expense.objects.count(), before)
        self.assertEqual(
            ExpensePayment.objects.filter(status=ExpensePayment.Status.POSTED).count(),
            0,
        )


class ExpenseDashboardOrmTests(ExpenseDashboardB7Base):
    def test_query_budget_bounded_empty_and_populated(self):
        with CaptureQueriesContext(connection) as empty_cap:
            empty_ctx = build_dashboard_context(user=self.director)
        self.assertLessEqual(
            len(empty_cap), empty_ctx["dashboard_query_budget"] + 5
        )

        for i in range(10):
            exp = self._create_approved(title=f"ORM {i}", amount="100.00")
            record_expense_payment(
                actor=self.finance,
                expense=exp,
                amount=Decimal("50.00"),
                mode=ExpensePayment.Mode.CASH,
            )

        with CaptureQueriesContext(connection) as pop_cap:
            pop_ctx = build_dashboard_context(user=self.director)
        self.assertLessEqual(len(pop_cap), pop_ctx["dashboard_query_budget"] + 5)
        # P020-B5 adds unified overview queries; growth must stay bounded (not N×rows).
        self.assertLessEqual(len(pop_cap), len(empty_cap) + 80)


class ExpenseDashboardDrilldownTests(ExpenseDashboardB7Base):
    def test_card_urls_resolve(self):
        self._create_approved(title="Drill", amount="250.00")
        ctx = build_expense_dashboard_context(self.director)
        self.client.force_login(self.director)
        for card in ctx["expense_financial_cards"] + ctx["expense_action_centre"]:
            resp = self.client.get(card["url"])
            self.assertIn(resp.status_code, (200, 302), msg=card["key"])
