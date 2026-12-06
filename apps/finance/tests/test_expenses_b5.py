"""P018-B5 recurring expense workflows and E2E A–O."""

from __future__ import annotations

import tempfile
from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.enquiries.tests.factories import make_user
from apps.finance.expense_approvals import approve_expense, reject_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import (
    outstanding_payable,
    record_expense_payment,
    reverse_expense_payment,
    valid_paid_amount,
)
from apps.finance.expenses import submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import (
    Expense,
    ExpensePayment,
    RecurringExpense,
    RecurringExpenseOccurrence,
    RecurringExpenseSequence,
)
from apps.finance.recurring_expenses import (
    create_recurring_expense,
    generate_expense_from_occurrence,
    list_eligible_virtual_occurrences,
    pause_recurring_expense,
    resume_recurring_expense,
    revise_recurring_expense,
    skip_recurring_occurrence,
)
from apps.finance.recurring_schedule import add_calendar_months, iter_schedule_periods
from common.permissions import (
    can_create_recurring_expenses,
    can_generate_recurring_expense,
    can_manage_recurring_expense_config,
    can_skip_recurring_occurrence,
    can_view_recurring_expenses,
)


class RecurringB5Base(TestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir)
        self.settings_override.enable()
        self.director = make_user(username="b5_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="b5_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="b5_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="b5_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="b5_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="RCA", name="Rec Centre A")
        self.centre_b = create_centre(actor=self.director, code="RCB", name="Rec Centre B")
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_a)
        assign_user_to_centre(actor=self.director, user=self.finance, centre=self.centre_a)
        self.category = create_expense_category(
            actor=self.director, name="Facilities", code="FAC"
        )

    def tearDown(self):
        self.settings_override.disable()

    def _template(self, *, actor=None, centre=None, **kwargs):
        today = business_today()
        data = {
            "title": "Office rent",
            "description": "Monthly rent",
            "vendor_name": "Landlord Co",
            "vendor_contact": "",
            "amount_type": RecurringExpense.AmountType.FIXED,
            "expected_amount": Decimal("34300.00"),
            "frequency": RecurringExpense.Frequency.MONTHLY,
            "schedule_anchor_date": date(today.year, today.month, 5)
            if today.day >= 5
            else date(today.year, today.month, 1),
            "start_date": today - timedelta(days=70),
            "end_date": None,
        }
        data.update(kwargs)
        return create_recurring_expense(
            actor=actor or self.director,
            centre=centre or self.centre_a,
            category=self.category,
            **data,
        )


class RecurringScheduleTests(TestCase):
    def test_month_end_anchor_preserved(self):
        d1 = date(2024, 1, 31)
        d2 = add_calendar_months(d1, 1, anchor_day=31)
        d3 = add_calendar_months(d2, 1, anchor_day=31)
        self.assertEqual(d2, date(2024, 2, 29))
        self.assertEqual(d3, date(2024, 3, 31))

    def test_quarterly_and_annual(self):
        periods = iter_schedule_periods(
            start_date=date(2024, 1, 15),
            schedule_anchor_date=date(2024, 1, 15),
            frequency=RecurringExpense.Frequency.QUARTERLY,
            max_periods=4,
        )
        self.assertEqual(
            [p.due_date for p in periods],
            [date(2024, 1, 15), date(2024, 4, 15), date(2024, 7, 15), date(2024, 10, 15)],
        )
        annual = iter_schedule_periods(
            start_date=date(2024, 3, 1),
            schedule_anchor_date=date(2024, 3, 1),
            frequency=RecurringExpense.Frequency.ANNUALLY,
            max_periods=2,
        )
        self.assertEqual([p.due_date for p in annual], [date(2024, 3, 1), date(2025, 3, 1)])


class RecurringPermissionsTests(RecurringB5Base):
    def test_role_matrix(self):
        self.assertTrue(can_view_recurring_expenses(self.manager))
        self.assertTrue(can_create_recurring_expenses(self.finance))
        self.assertTrue(can_generate_recurring_expense(self.manager))
        self.assertFalse(can_manage_recurring_expense_config(self.manager))
        self.assertFalse(can_skip_recurring_occurrence(self.finance))
        self.assertTrue(can_manage_recurring_expense_config(self.admin))
        self.assertFalse(can_view_recurring_expenses(self.counsellor))


class RecurringCoreWorkflowTests(RecurringB5Base):
    def test_numbering_and_create(self):
        rec = self._template()
        year = business_today().year
        self.assertTrue(rec.recurring_number.startswith(f"REC-{year}-"))
        self.assertEqual(rec.status, RecurringExpense.Status.ACTIVE)
        self.assertEqual(RecurringExpenseSequence.objects.get(year=year).next_value, 2)

    def test_missed_occurrences_remain_visible(self):
        rec = self._template(start_date=date(2026, 1, 5), schedule_anchor_date=date(2026, 1, 5))
        items = list_eligible_virtual_occurrences(
            rec, today=date(2026, 3, 6), upcoming_days=30
        )
        dues = [i.due_date for i in items]
        self.assertIn(date(2026, 1, 5), dues)
        self.assertIn(date(2026, 2, 5), dues)
        self.assertIn(date(2026, 3, 5), dues)

    def test_generate_draft_no_payment(self):
        rec = self._template()
        items = list_eligible_virtual_occurrences(rec)
        self.assertTrue(items)
        occ, expense = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=rec,
            period_key=items[0].period_key,
            series_index=items[0].series_index,
        )
        self.assertEqual(occ.status, RecurringExpenseOccurrence.Status.GENERATED)
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.DRAFT)
        self.assertIsNone(expense.expense_number)
        self.assertEqual(
            expense.funding_classification,
            Expense.FundingClassification.ORG_OBLIGATION,
        )
        self.assertEqual(ExpensePayment.objects.filter(expense=expense).count(), 0)

    def test_duplicate_generation_idempotent(self):
        rec = self._template()
        item = list_eligible_virtual_occurrences(rec)[0]
        occ1, exp1 = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=rec,
            period_key=item.period_key,
            series_index=item.series_index,
        )
        occ2, exp2 = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=rec,
            period_key=item.period_key,
            series_index=item.series_index,
        )
        self.assertEqual(occ1.pk, occ2.pk)
        self.assertEqual(exp1.pk, exp2.pk)
        self.assertEqual(
            RecurringExpenseOccurrence.objects.filter(recurring=rec).count(), 1
        )

    def test_variable_requires_actual_amount(self):
        rec = self._template(
            amount_type=RecurringExpense.AmountType.VARIABLE,
            expected_amount=None,
            title="Electricity",
        )
        item = list_eligible_virtual_occurrences(rec)[0]
        with self.assertRaises(ValidationError):
            generate_expense_from_occurrence(
                actor=self.manager,
                recurring=rec,
                period_key=item.period_key,
                series_index=item.series_index,
            )
        occ, expense = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=rec,
            period_key=item.period_key,
            series_index=item.series_index,
            actual_amount=Decimal("4125.50"),
        )
        self.assertEqual(expense.amount, Decimal("4125.50"))

    def test_fixed_deviation_requires_reason(self):
        rec = self._template()
        item = list_eligible_virtual_occurrences(rec)[0]
        with self.assertRaises(ValidationError):
            generate_expense_from_occurrence(
                actor=self.manager,
                recurring=rec,
                period_key=item.period_key,
                series_index=item.series_index,
                actual_amount=Decimal("35000.00"),
            )
        occ, expense = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=rec,
            period_key=item.period_key,
            series_index=item.series_index,
            actual_amount=Decimal("35000.00"),
            amount_deviation_reason="Landlord increased rent",
        )
        self.assertEqual(expense.amount, Decimal("35000.00"))
        rec.refresh_from_db()
        self.assertEqual(rec.expected_amount, Decimal("34300.00"))

    def test_skip_and_pause_resume(self):
        rec = self._template()
        item = list_eligible_virtual_occurrences(rec)[0]
        skip_recurring_occurrence(
            actor=self.director,
            recurring=rec,
            reason="Vendor holiday",
            period_key=item.period_key,
            series_index=item.series_index,
        )
        with self.assertRaises(ValidationError):
            generate_expense_from_occurrence(
                actor=self.manager,
                recurring=rec,
                period_key=item.period_key,
                series_index=item.series_index,
            )
        pause_recurring_expense(actor=self.admin, recurring=rec, reason="Temp close")
        rec.refresh_from_db()
        self.assertEqual(rec.status, RecurringExpense.Status.PAUSED)
        resume_recurring_expense(actor=self.admin, recurring=rec, reason="Reopened")
        rec.refresh_from_db()
        self.assertEqual(rec.status, RecurringExpense.Status.ACTIVE)

    def test_revision_preserves_generated(self):
        rec = self._template()
        item = list_eligible_virtual_occurrences(rec)[0]
        occ, expense = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=rec,
            period_key=item.period_key,
            series_index=item.series_index,
        )
        revise_recurring_expense(
            actor=self.director,
            recurring=rec,
            reason="Rent revision",
            expected_amount=Decimal("36000.00"),
        )
        occ.refresh_from_db()
        expense.refresh_from_db()
        self.assertEqual(expense.amount, Decimal("34300.00"))
        self.assertEqual(occ.expected_amount_snapshot, Decimal("34300.00"))

    def test_centre_isolation(self):
        rec_b = self._template(centre=self.centre_b, title="HYD rent")
        client = Client()
        client.force_login(self.manager)
        response = client.get(reverse("recurring_expense_detail", kwargs={"pk": rec_b.pk}))
        self.assertEqual(response.status_code, 404)

    def test_counsellor_denied(self):
        client = Client()
        client.force_login(self.counsellor)
        response = client.get(reverse("recurring_expense_list"))
        self.assertEqual(response.status_code, 403)

    def test_get_does_not_generate(self):
        rec = self._template()
        item = list_eligible_virtual_occurrences(rec)[0]
        client = Client()
        client.force_login(self.manager)
        url = (
            reverse("recurring_occurrence_generate", kwargs={"pk": rec.pk})
            + f"?period_key={item.period_key}&series_index={item.series_index}"
        )
        response = client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            RecurringExpenseOccurrence.objects.filter(recurring=rec).count(), 0
        )


class RecurringFinancialE2ETests(RecurringB5Base):
    def test_e2e_rent_generate_approve_pay_reverse(self):
        rec = self._template()
        item = list_eligible_virtual_occurrences(rec)[0]
        occ, expense = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=rec,
            period_key=item.period_key,
            series_index=item.series_index,
        )
        self.assertEqual(expense.amount, Decimal("34300.00"))
        self.assertEqual(ExpensePayment.objects.count(), 0)

        submit_expense(actor=self.manager, expense=expense)
        expense.refresh_from_db()
        self.assertEqual(expense.approval_status, Expense.ApprovalStatus.PENDING_APPROVAL)
        self.assertTrue(expense.expense_number.startswith("EXP-"))

        approve_expense(actor=self.director, expense=expense)
        expense.refresh_from_db()
        self.assertEqual(outstanding_payable(expense), Decimal("34300.00"))

        pay1 = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=Decimal("20000.00"),
            mode=ExpensePayment.Mode.BANK_TRANSFER,
            transaction_reference="NEFT1",
        )
        self.assertEqual(outstanding_payable(expense), Decimal("14300.00"))
        pay2 = record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=Decimal("14300.00"),
            mode=ExpensePayment.Mode.UPI,
            transaction_reference="UPI1",
        )
        self.assertEqual(outstanding_payable(expense), Decimal("0.00"))
        reverse_expense_payment(actor=self.director, payment=pay2, reason="Bank bounce")
        self.assertEqual(outstanding_payable(expense), Decimal("14300.00"))
        self.assertEqual(valid_paid_amount(expense), Decimal("20000.00"))

        occ.refresh_from_db()
        self.assertEqual(occ.expense_id, expense.pk)
        self.assertEqual(
            RecurringExpenseOccurrence.objects.filter(recurring=rec).count(), 1
        )
        rec.refresh_from_db()
        self.assertEqual(rec.expected_amount, Decimal("34300.00"))
        self.assertEqual(pay1.status, ExpensePayment.Status.POSTED)

    def test_rejected_expense_keeps_occurrence_link(self):
        rec = self._template()
        item = list_eligible_virtual_occurrences(rec)[0]
        occ, expense = generate_expense_from_occurrence(
            actor=self.manager,
            recurring=rec,
            period_key=item.period_key,
            series_index=item.series_index,
        )
        submit_expense(actor=self.manager, expense=expense)
        reject_expense(actor=self.director, expense=expense, reason="Wrong vendor")
        occ.refresh_from_db()
        self.assertEqual(occ.status, RecurringExpenseOccurrence.Status.GENERATED)
        self.assertEqual(occ.expense_id, expense.pk)
        with self.assertRaises(ValidationError):
            # Already generated — skip blocked
            skip_recurring_occurrence(
                actor=self.director,
                recurring=rec,
                reason="retry",
                period_key=item.period_key,
                series_index=item.series_index,
            )


class RecurringViewsSmokeTests(RecurringB5Base):
    def test_register_and_create_form(self):
        client = Client()
        client.force_login(self.director)
        self.assertEqual(client.get(reverse("recurring_expense_list")).status_code, 200)
        self.assertEqual(client.get(reverse("recurring_expense_create")).status_code, 200)
        today = business_today()
        response = client.post(
            reverse("recurring_expense_create"),
            {
                "centre": self.centre_a.pk,
                "category": self.category.pk,
                "title": "Internet",
                "description": "Fibre",
                "vendor_name": "ISP",
                "vendor_contact": "",
                "amount_type": "FIXED",
                "expected_amount": "999.00",
                "frequency": "MONTHLY",
                "custom_interval_days": "",
                "schedule_anchor_date": today.isoformat(),
                "start_date": today.isoformat(),
                "end_date": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(RecurringExpense.objects.filter(title="Internet").exists())

    def test_manager_cannot_pause(self):
        rec = self._template()
        client = Client()
        client.force_login(self.manager)
        response = client.get(reverse("recurring_expense_pause", kwargs={"pk": rec.pk}))
        self.assertEqual(response.status_code, 403)


class RecurringOrmBudgetTests(RecurringB5Base):
    def test_register_query_budget_small(self):
        for i in range(10):
            self._template(title=f"Template {i}", vendor_name=f"V{i}")
        client = Client()
        client.force_login(self.director)
        from django.test.utils import CaptureQueriesContext
        from django.db import connection

        with CaptureQueriesContext(connection) as ctx:
            response = client.get(reverse("recurring_expense_list"))
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 30)
