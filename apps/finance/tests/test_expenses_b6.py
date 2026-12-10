"""P018-B6 advanced register and expense reports — core + E2E A–T highlights."""

from __future__ import annotations

import tempfile
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import (
    outstanding_payable,
    record_expense_payment,
    reverse_expense_payment,
    valid_paid_amount,
)
from apps.finance.expense_report_periods import (
    PERIOD_CUSTOM,
    indian_financial_year_bounds,
    resolve_report_period,
)
from apps.finance.expense_reports import (
    approved_amount_no_join_multiply,
    category_obligation_report,
    current_approved_obligations,
    financial_overview,
    payment_activity_for_period,
    payment_mode_report,
    recurring_expense_report,
)
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment
from apps.finance.recurring_expenses import (
    create_recurring_expense,
    generate_expense_from_occurrence,
    list_eligible_virtual_occurrences,
)


def _pdf(name="bill.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 test", content_type="application/pdf")


class ExpenseB6Base(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        self.settings_override.enable()
        self.director = make_user(username="b6_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b6_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="b6_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b6_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="b6_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B6A", name="Report Centre A")
        self.centre_b = create_centre(actor=self.director, code="B6B", name="Report Centre B")
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_a)
        assign_user_to_centre(actor=self.director, user=self.finance, centre=self.centre_a)
        self.cat_rent = create_expense_category(actor=self.director, name="Rent", code="RNT")
        self.cat_util = create_expense_category(actor=self.director, name="Utilities", code="UTL")
        self.cat_reimb = create_expense_category(
            actor=self.director, name="Staff claims", code="CLM"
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
        exp = create_expense_draft(
            actor=actor,
            centre=centre,
            category=category,
            title=title,
            expense_date=expense_date or today,
            vendor_name="Vendor Co" if funding != Expense.FundingClassification.EMPLOYEE_FUNDED else "N/A",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=funding,
            is_capital=False,
            missing_document_reason="",
            incurred_by=self.manager if funding == Expense.FundingClassification.EMPLOYEE_FUNDED else None,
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


class PeriodHelperTests(TestCase):
    def test_default_this_month_and_fy(self):
        today = date(2026, 12, 6)
        period = resolve_report_period(preset="THIS_MONTH", as_of=today)
        self.assertEqual(period.start, date(2026, 12, 1))
        self.assertEqual(period.end, today)
        fy_start, fy_end = indian_financial_year_bounds(today)
        self.assertEqual(fy_start, date(2026, 4, 1))
        self.assertEqual(fy_end, date(2027, 3, 31))
        custom = resolve_report_period(
            preset=PERIOD_CUSTOM, start=date(2026, 1, 1), end=date(2026, 1, 31)
        )
        self.assertEqual(custom.start, date(2026, 1, 1))


class FinancialReconciliationTests(ExpenseB6Base):
    def test_mandatory_reconciliation_example(self):
        rent = self._create_approved(title="Office rent", amount="34300.00", category=self.cat_rent)
        elec = self._create_approved(
            title="Electricity", amount="6500.00", category=self.cat_util
        )
        reimb = self._create_approved(
            title="Travel claim",
            amount="2500.00",
            category=self.cat_reimb,
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
        )
        obl = current_approved_obligations(self.director)
        self.assertEqual(obl.approved_amount, Decimal("43300.00"))

        record_expense_payment(
            actor=self.finance,
            expense=rent,
            amount=Decimal("20000.00"),
            mode=ExpensePayment.Mode.BANK_TRANSFER,
            transaction_reference="NEFT-R",
        )
        elec_pay = record_expense_payment(
            actor=self.finance,
            expense=elec,
            amount=Decimal("6500.00"),
            mode=ExpensePayment.Mode.UPI,
            transaction_reference="UPI-E",
        )
        record_expense_payment(
            actor=self.finance,
            expense=reimb,
            amount=Decimal("1000.00"),
            mode=ExpensePayment.Mode.CASH,
        )

        self.assertEqual(
            valid_paid_amount(rent) + valid_paid_amount(elec) + valid_paid_amount(reimb),
            Decimal("27500.00"),
        )
        obl = current_approved_obligations(self.director)
        self.assertEqual(obl.vendor_payable, Decimal("14300.00"))
        self.assertEqual(obl.reimbursement_payable, Decimal("1500.00"))
        self.assertEqual(obl.combined_payable, Decimal("15800.00"))

        reverse_expense_payment(
            actor=self.director, payment=elec_pay, reason="Wrong electricity posting"
        )
        obl = current_approved_obligations(self.director)
        self.assertEqual(obl.approved_amount, Decimal("43300.00"))
        self.assertEqual(
            valid_paid_amount(rent) + valid_paid_amount(elec) + valid_paid_amount(reimb),
            Decimal("21000.00"),
        )
        self.assertEqual(obl.vendor_payable, Decimal("20800.00"))
        self.assertEqual(obl.reimbursement_payable, Decimal("1500.00"))
        self.assertEqual(obl.combined_payable, Decimal("22300.00"))

        cats = {r["category_name"]: r for r in category_obligation_report(self.director)}
        self.assertEqual(cats["Rent"]["approved_amount"], Decimal("34300.00"))
        modes = payment_mode_report(
            self.director, resolve_report_period(preset="THIS_MONTH")
        )
        total_mode = next(r for r in modes if r["mode"] == "_TOTAL")
        self.assertEqual(total_mode["amount"], Decimal("21000.00"))

    def test_join_multiplication_guard(self):
        e1 = self._create_approved(title="A", amount="10000.00")
        e2 = self._create_approved(title="B", amount="10000.00")
        for exp in (e1, e2):
            record_expense_payment(
                actor=self.finance,
                expense=exp,
                amount=Decimal("1000.00"),
                mode=ExpensePayment.Mode.CASH,
            )
            record_expense_payment(
                actor=self.finance,
                expense=exp,
                amount=Decimal("500.00"),
                mode=ExpensePayment.Mode.UPI,
                transaction_reference=f"U{exp.pk}",
            )
        # Multiple payments + prior approval history must not inflate approved total.
        self.assertGreaterEqual(
            ExpensePayment.objects.filter(expense__in=[e1, e2]).count(), 4
        )
        total = approved_amount_no_join_multiply(self.director)
        self.assertEqual(total, Decimal("20000.00"))
        obl = current_approved_obligations(self.director)
        self.assertEqual(obl.approved_amount, Decimal("20000.00"))

    def test_cross_month_reversal_semantics(self):
        nov = date(2026, 11, 10)
        # Create with November expense date — may need backdated reason
        exp = create_expense_draft(
            actor=self.manager,
            centre=self.centre_a,
            category=self.cat_rent,
            title="Nov rent",
            expense_date=nov,
            vendor_name="Landlord",
            amount=Decimal("10000.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
            backdated_reason="Historical test row",
        )
        add_expense_attachment(
            actor=self.manager,
            expense=exp,
            upload=_pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.manager, expense=exp)
        approve_expense(actor=self.director, expense=exp)
        pay = record_expense_payment(
            actor=self.finance,
            expense=exp,
            amount=Decimal("10000.00"),
            mode=ExpensePayment.Mode.BANK_TRANSFER,
            transaction_reference="NOV1",
            payment_date=nov,
            backdate_reason="Synthetic November payment for period tests",
        )
        reverse_expense_payment(actor=self.director, payment=pay, reason="Correction")
        nov_period = resolve_report_period(
            preset=PERIOD_CUSTOM, start=date(2026, 11, 1), end=date(2026, 11, 30)
        )
        activity_nov = payment_activity_for_period(self.director, nov_period)
        self.assertEqual(activity_nov.gross_recorded_amount, Decimal("10000.00"))
        self.assertEqual(activity_nov.valid_posted_amount, Decimal("0.00"))
        today = business_today()
        dec_period = resolve_report_period(
            preset=PERIOD_CUSTOM, start=date(today.year, today.month, 1), end=today
        )
        activity_dec = payment_activity_for_period(self.director, dec_period)
        self.assertGreaterEqual(activity_dec.reversal_adjustment_amount, Decimal("10000.00"))

    def test_recurring_estimates_excluded(self):
        today = business_today()
        rec = create_recurring_expense(
            actor=self.director,
            centre=self.centre_a,
            category=self.cat_rent,
            title="Lease",
            vendor_name="LL",
            amount_type="FIXED",
            expected_amount=Decimal("50000.00"),
            frequency="MONTHLY",
            schedule_anchor_date=today,
            start_date=today,
        )
        report = recurring_expense_report(self.director)
        self.assertGreaterEqual(report["active_fixed_expected_sum"], Decimal("50000.00"))
        obl = current_approved_obligations(self.director)
        self.assertEqual(obl.approved_amount, Decimal("0.00"))
        items = list_eligible_virtual_occurrences(rec)
        if items:
            generate_expense_from_occurrence(
                actor=self.manager,
                recurring=rec,
                period_key=items[0].period_key,
                series_index=items[0].series_index,
            )
        # Still no approved obligation until approve
        obl = current_approved_obligations(self.director)
        self.assertEqual(obl.approved_amount, Decimal("0.00"))


class ReportViewsTests(ExpenseB6Base):
    def test_reports_and_register_access(self):
        self._create_approved(title="Supplies", amount="100.00")
        client = Client()
        client.force_login(self.director)
        self.assertEqual(client.get(reverse("expense_reports")).status_code, 200)
        self.assertEqual(
            client.get(reverse("expense_reports") + "?report=category").status_code, 200
        )
        self.assertEqual(
            client.get(reverse("expense_reports") + "?report=reversals").status_code, 200
        )
        self.assertEqual(client.get(reverse("expense_list")).status_code, 200)
        client.force_login(self.counsellor)
        self.assertEqual(client.get(reverse("expense_reports")).status_code, 403)

    def test_centre_isolation_on_reports(self):
        exp = create_expense_draft(
            actor=self.director,
            centre=self.centre_b,
            category=self.cat_rent,
            title="B only",
            expense_date=business_today(),
            vendor_name="Vendor B",
            amount=Decimal("900.00"),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        add_expense_attachment(
            actor=self.director,
            expense=exp,
            upload=_pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.director, expense=exp)
        approve_expense(actor=self.admin, expense=exp)
        client = Client()
        client.force_login(self.manager)
        r = client.get(reverse("expense_reports") + "?report=centre")
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "Report Centre B")

    def test_payment_mode_filter_exists_semantics(self):
        exp = self._create_approved(title="Multi mode", amount="3000.00")
        record_expense_payment(
            actor=self.finance, expense=exp, amount=Decimal("1000.00"), mode=ExpensePayment.Mode.CASH
        )
        record_expense_payment(
            actor=self.finance,
            expense=exp,
            amount=Decimal("500.00"),
            mode=ExpensePayment.Mode.UPI,
            transaction_reference="M1",
        )
        client = Client()
        client.force_login(self.director)
        r = client.get(reverse("expense_list") + "?payment_mode=UPI")
        self.assertContains(r, "Multi mode")
        self.assertContains(r, "At least one matching")
