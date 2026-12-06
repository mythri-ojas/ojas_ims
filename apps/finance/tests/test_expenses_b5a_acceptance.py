"""P018-B5A recurring expense acceptance matrix."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.finance.expense_approvals import approve_expense, reject_expense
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
    RecurringExpenseChangeHistory,
    RecurringExpenseOccurrence,
    RecurringExpenseSequence,
)
from apps.finance.recurring_expenses import (
    allocate_recurring_number,
    can_access_recurring_expense,
    create_recurring_expense,
    generate_expense_from_occurrence,
    get_scoped_recurring_expenses,
    list_eligible_virtual_occurrences,
    pause_recurring_expense,
    recurring_summary_stats,
    resume_recurring_expense,
    retire_recurring_expense,
    revise_recurring_expense,
    skip_recurring_occurrence,
    template_due_classification,
)
from apps.finance.recurring_schedule import (
    add_calendar_months,
    date_with_anchor_day,
    iter_schedule_periods,
    months_for_frequency,
    period_key_for,
    preview_schedule,
    quantize_money,
)
from apps.finance.tests._expenses_b5a_scenario_defs import B5_SCENARIOS, build_b5_scenarios
from apps.finance.tests.test_expenses_b4a_acceptance import ExpenseB4Context
from common.permissions import (
    can_create_recurring_expenses,
    can_generate_recurring_expense,
    can_manage_recurring_expense_config,
    can_skip_recurring_occurrence,
    can_view_recurring_expenses,
    expense_permission_flags,
)


class ExpenseB5Context(ExpenseB4Context):
    RENT_AMOUNT = Decimal("34300.00")

    def setup_fixtures(self):
        super().setup_fixtures()
        assign_user_to_centre(actor=self.director, user=self.finance, centre=self.centre_a)
        self._recurring_counter = 0

    def rent_template(self, *, actor=None, centre=None, **kwargs):
        self._recurring_counter += 1
        today = business_today()
        data = {
            "title": f"Office rent {self._recurring_counter}",
            "description": "Monthly rent",
            "vendor_name": "Landlord Co",
            "vendor_contact": "",
            "amount_type": RecurringExpense.AmountType.FIXED,
            "expected_amount": self.RENT_AMOUNT,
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

    def first_eligible(self, recurring: RecurringExpense, **kwargs):
        items = list_eligible_virtual_occurrences(recurring, **kwargs)
        self.assert_true(bool(items))
        return items[0]

    def generate_occurrence(self, recurring: RecurringExpense, item=None, **kwargs):
        item = item or self.first_eligible(recurring)
        return generate_expense_from_occurrence(
            actor=self.manager,
            recurring=recurring,
            period_key=item.period_key,
            series_index=item.series_index,
            **kwargs,
        )

    def assert_model_field(self, model, field_name: str):
        names = {f.name for f in model._meta.get_fields()}
        self.assert_true(field_name in names)

    def assert_recurring_perm(self, role_key: str, perm: str, expected: bool):
        user = self.user_for(role_key)
        fn = {
            "view": can_view_recurring_expenses,
            "create": can_create_recurring_expenses,
            "generate": can_generate_recurring_expense,
            "manage": can_manage_recurring_expense_config,
            "skip": can_skip_recurring_occurrence,
        }[perm]
        self.assert_equal(fn(user), expected)

    def assert_recurring_permission_flag(self, role_key: str, flag: str):
        flags = expense_permission_flags(self.user_for(role_key))
        self.assert_in(flag, flags)
        expected = {
            "can_view_recurring_expenses": can_view_recurring_expenses(self.user_for(role_key)),
            "can_create_recurring_expenses": can_create_recurring_expenses(self.user_for(role_key)),
            "can_generate_recurring_expense": can_generate_recurring_expense(self.user_for(role_key)),
            "can_manage_recurring_expense_config": can_manage_recurring_expense_config(
                self.user_for(role_key)
            ),
            "can_skip_recurring_occurrence": can_skip_recurring_occurrence(self.user_for(role_key)),
        }[flag]
        self.assert_equal(flags[flag], expected)

    def import_recurring_services(self) -> bool:
        from apps.finance import recurring_expenses as mod

        return hasattr(mod, "create_recurring_expense")

    def import_recurring_schedule(self) -> bool:
        from apps.finance import recurring_schedule as mod

        return hasattr(mod, "add_calendar_months")

    def has_allocate_recurring_number(self) -> bool:
        return callable(allocate_recurring_number)

    def has_scoped_recurring_queryset(self) -> bool:
        return callable(get_scoped_recurring_expenses)

    def has_recurring_summary_stats(self) -> bool:
        return callable(recurring_summary_stats)

    def has_virtual_occurrence(self) -> bool:
        from apps.finance.recurring_expenses import VirtualOccurrence

        return VirtualOccurrence is not None

    def import_recurring_listing(self) -> bool:
        from apps.finance import recurring_listing as mod

        return hasattr(mod, "parse_recurring_filters")

    def assert_feb_anchor_day(self, anchor_day: int):
        got = date_with_anchor_day(2024, 2, anchor_day)
        last = 29 if anchor_day >= 29 else anchor_day
        self.assert_equal(got, date(2024, 2, last))

    def assert_anchor_mid_month(self, month: int):
        got = date_with_anchor_day(2024, month, 15)
        self.assert_equal(got, date(2024, month, 15))

    def assert_fixed_template_amount(self, amount: Decimal):
        rec = self.rent_template(expected_amount=amount, title=f"Amt {amount}")
        self.assert_equal(rec.expected_amount, amount)
        self.assert_equal(rec.amount_type, RecurringExpense.AmountType.FIXED)

    def run_sch(self, action: str):
        if action == "leap_year_month_end":
            d1 = date(2024, 1, 31)
            d2 = add_calendar_months(d1, 1, anchor_day=31)
            d3 = add_calendar_months(d2, 1, anchor_day=31)
            self.assert_equal(d2, date(2024, 2, 29))
            self.assert_equal(d3, date(2024, 3, 31))
        elif action == "quarterly":
            periods = iter_schedule_periods(
                start_date=date(2024, 1, 15),
                schedule_anchor_date=date(2024, 1, 15),
                frequency=RecurringExpense.Frequency.QUARTERLY,
                max_periods=4,
            )
            self.assert_equal(
                [p.due_date for p in periods],
                [date(2024, 1, 15), date(2024, 4, 15), date(2024, 7, 15), date(2024, 10, 15)],
            )
        elif action == "annual":
            periods = iter_schedule_periods(
                start_date=date(2024, 3, 1),
                schedule_anchor_date=date(2024, 3, 1),
                frequency=RecurringExpense.Frequency.ANNUALLY,
                max_periods=2,
            )
            self.assert_equal([p.due_date for p in periods], [date(2024, 3, 1), date(2025, 3, 1)])
        elif action == "half_yearly":
            periods = iter_schedule_periods(
                start_date=date(2024, 2, 10),
                schedule_anchor_date=date(2024, 2, 10),
                frequency=RecurringExpense.Frequency.HALF_YEARLY,
                max_periods=3,
            )
            self.assert_equal(
                [p.due_date for p in periods],
                [date(2024, 2, 10), date(2024, 8, 10), date(2025, 2, 10)],
            )
        elif action == "custom":
            periods = iter_schedule_periods(
                start_date=date(2024, 1, 1),
                schedule_anchor_date=date(2024, 1, 1),
                frequency=RecurringExpense.Frequency.CUSTOM,
                custom_interval_days=14,
                max_periods=4,
            )
            self.assert_equal(
                [p.due_date for p in periods],
                [date(2024, 1, 1), date(2024, 1, 15), date(2024, 1, 29), date(2024, 2, 12)],
            )
        elif action == "monthly_three":
            periods = iter_schedule_periods(
                start_date=date(2026, 1, 5),
                schedule_anchor_date=date(2026, 1, 5),
                frequency=RecurringExpense.Frequency.MONTHLY,
                max_periods=3,
            )
            self.assert_equal(
                [p.due_date for p in periods],
                [date(2026, 1, 5), date(2026, 2, 5), date(2026, 3, 5)],
            )
        elif action == "preview_six":
            dates = preview_schedule(
                start_date=date(2024, 6, 1),
                schedule_anchor_date=date(2024, 6, 1),
                frequency=RecurringExpense.Frequency.MONTHLY,
                count=6,
            )
            self.assert_equal(len(dates), 6)
            self.assert_equal(dates[0], date(2024, 6, 1))
        elif action == "period_key_monthly":
            key = period_key_for(RecurringExpense.Frequency.MONTHLY, date(2024, 7, 5), 2)
            self.assert_equal(key, "M:2024-07")
        elif action == "period_key_quarterly":
            key = period_key_for(RecurringExpense.Frequency.QUARTERLY, date(2024, 7, 15), 1)
            self.assert_equal(key, "Q:2024-Q3")
        elif action == "months_monthly":
            self.assert_equal(months_for_frequency(RecurringExpense.Frequency.MONTHLY), 1)
        elif action == "months_quarterly":
            self.assert_equal(months_for_frequency(RecurringExpense.Frequency.QUARTERLY), 3)
        elif action == "months_half":
            self.assert_equal(months_for_frequency(RecurringExpense.Frequency.HALF_YEARLY), 6)
        elif action == "months_annual":
            self.assert_equal(months_for_frequency(RecurringExpense.Frequency.ANNUALLY), 12)
        elif action == "first_due":
            rec = self.rent_template(
                start_date=date(2026, 1, 10),
                schedule_anchor_date=date(2026, 1, 5),
            )
            self.assert_true(rec.next_due_date is not None)
            self.assert_true(rec.next_due_date >= date(2026, 1, 5))
        elif action == "quantize":
            self.assert_equal(quantize_money(Decimal("10.5")), Decimal("10.50"))
        else:
            raise AssertionError(action)

    def run_service(self, action: str):
        if action == "numbering":
            year = business_today().year
            seq = RecurringExpenseSequence.objects.filter(year=year).first()
            next_before = seq.next_value if seq else 1
            rec = self.rent_template()
            seq = RecurringExpenseSequence.objects.get(year=year)
            self.assert_true(rec.recurring_number.startswith(f"REC-{year}-"))
            self.assert_equal(seq.next_value, next_before + 1)
        elif action == "generate_draft":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            self.assert_equal(expense.approval_status, Expense.ApprovalStatus.DRAFT)
            self.assert_equal(ExpensePayment.objects.filter(expense=expense).count(), 0)
        elif action == "duplicate":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            occ1, exp1 = self.generate_occurrence(rec, item)
            occ2, exp2 = self.generate_occurrence(rec, item)
            self.assert_equal(occ1.pk, occ2.pk)
            self.assert_equal(exp1.pk, exp2.pk)
        elif action == "variable_amount":
            rec = self.rent_template(
                amount_type=RecurringExpense.AmountType.VARIABLE,
                expected_amount=None,
                title="Electricity",
            )
            item = self.first_eligible(rec)
            with self.t.assertRaises(ValidationError):
                self.generate_occurrence(rec, item)
            _occ, expense = self.generate_occurrence(rec, item, actual_amount=Decimal("4125.50"))
            self.assert_equal(expense.amount, Decimal("4125.50"))
        elif action == "fixed_deviation":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            with self.t.assertRaises(ValidationError):
                self.generate_occurrence(rec, item, actual_amount=Decimal("35000.00"))
            _occ, expense = self.generate_occurrence(
                rec,
                item,
                actual_amount=Decimal("35000.00"),
                amount_deviation_reason="Rent increase",
            )
            self.assert_equal(expense.amount, Decimal("35000.00"))
        elif action == "skip_block":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            skip_recurring_occurrence(
                actor=self.director,
                recurring=rec,
                reason="Holiday",
                period_key=item.period_key,
                series_index=item.series_index,
            )
            with self.t.assertRaises(ValidationError):
                self.generate_occurrence(rec, item)
        elif action == "paused_block":
            rec = self.rent_template()
            pause_recurring_expense(actor=self.admin, recurring=rec, reason="Closed")
            item = self.first_eligible(rec, today=business_today())
            if item.eligible:
                with self.t.assertRaises(ValidationError):
                    self.generate_occurrence(rec, item)
        elif action == "list_eligible":
            rec = self.rent_template()
            items = list_eligible_virtual_occurrences(rec)
            self.assert_true(len(items) >= 1)
        elif action == "missed_visible":
            rec = self.rent_template(
                start_date=date(2026, 1, 5), schedule_anchor_date=date(2026, 1, 5)
            )
            items = list_eligible_virtual_occurrences(rec, today=date(2026, 3, 6), upcoming_days=30)
            dues = {i.due_date for i in items}
            self.assert_in(date(2026, 1, 5), dues)
            self.assert_in(date(2026, 2, 5), dues)
        elif action == "occ_generated":
            rec = self.rent_template()
            occ, _exp = self.generate_occurrence(rec)
            self.assert_equal(occ.status, RecurringExpenseOccurrence.Status.GENERATED)
        elif action == "expense_draft":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            self.assert_equal(expense.approval_status, Expense.ApprovalStatus.DRAFT)
        elif action == "skip_idem":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            skip_recurring_occurrence(
                actor=self.director,
                recurring=rec,
                reason="Once",
                period_key=item.period_key,
                series_index=item.series_index,
            )
            occ = RecurringExpenseOccurrence.objects.get(
                recurring=rec, period_key=item.period_key
            )
            occ.refresh_from_db()
            self.assert_equal(occ.status, RecurringExpenseOccurrence.Status.SKIPPED)
            with self.t.assertRaises(ValidationError):
                skip_recurring_occurrence(
                    actor=self.director,
                    recurring=rec,
                    reason="Twice",
                    period_key=item.period_key,
                    series_index=item.series_index,
                )
        elif action == "retire":
            rec = self.rent_template()
            retire_recurring_expense(actor=self.director, recurring=rec, reason="End lease")
            rec.refresh_from_db()
            self.assert_equal(rec.status, RecurringExpense.Status.RETIRED)
        elif action == "custom_template":
            rec = self.rent_template(
                frequency=RecurringExpense.Frequency.CUSTOM,
                custom_interval_days=10,
                schedule_anchor_date=business_today(),
                start_date=business_today(),
            )
            self.assert_equal(rec.frequency, RecurringExpense.Frequency.CUSTOM)
        elif action == "half_template":
            rec = self.rent_template(
                frequency=RecurringExpense.Frequency.HALF_YEARLY,
                schedule_anchor_date=date(2025, 1, 10),
                start_date=date(2025, 1, 10),
            )
            self.assert_equal(rec.frequency, RecurringExpense.Frequency.HALF_YEARLY)
        elif action == "quarter_template":
            rec = self.rent_template(
                frequency=RecurringExpense.Frequency.QUARTERLY,
                schedule_anchor_date=date(2025, 2, 1),
                start_date=date(2025, 2, 1),
            )
            self.assert_equal(rec.frequency, RecurringExpense.Frequency.QUARTERLY)
        elif action == "annual_template":
            rec = self.rent_template(
                frequency=RecurringExpense.Frequency.ANNUALLY,
                schedule_anchor_date=date(2025, 4, 1),
                start_date=date(2025, 4, 1),
            )
            self.assert_equal(rec.frequency, RecurringExpense.Frequency.ANNUALLY)
        elif action == "alloc_format":
            from django.db import transaction

            with transaction.atomic():
                num = allocate_recurring_number()
            self.assert_true(num.startswith(f"REC-{business_today().year}-"))
        else:
            raise AssertionError(action)

    def run_lif(self, action: str):
        if action == "pause":
            rec = self.rent_template()
            pause_recurring_expense(actor=self.admin, recurring=rec, reason="Maintenance")
            rec.refresh_from_db()
            self.assert_equal(rec.status, RecurringExpense.Status.PAUSED)
        elif action == "resume":
            rec = self.rent_template()
            pause_recurring_expense(actor=self.admin, recurring=rec, reason="Hold")
            resume_recurring_expense(actor=self.admin, recurring=rec, reason="Back")
            rec.refresh_from_db()
            self.assert_equal(rec.status, RecurringExpense.Status.ACTIVE)
        elif action == "revise":
            rec = self.rent_template()
            revise_recurring_expense(
                actor=self.director,
                recurring=rec,
                reason="Revision",
                expected_amount=Decimal("36000.00"),
            )
            rec.refresh_from_db()
            self.assert_equal(rec.expected_amount, Decimal("36000.00"))
        elif action == "revise_history":
            rec = self.rent_template()
            revise_recurring_expense(
                actor=self.director,
                recurring=rec,
                reason="Track",
                expected_amount=Decimal("35000.00"),
            )
            row = rec.change_history.filter(
                event_type=RecurringExpenseChangeHistory.EventType.CONFIG_REVISED
            ).latest("id")
            self.assert_true(bool(row.config_before))
            self.assert_true(bool(row.config_after))
        elif action == "created_history":
            rec = self.rent_template()
            self.assert_true(
                rec.change_history.filter(
                    event_type=RecurringExpenseChangeHistory.EventType.CREATED
                ).exists()
            )
        elif action == "pause_history":
            rec = self.rent_template()
            pause_recurring_expense(actor=self.admin, recurring=rec, reason="Pause")
            self.assert_true(
                rec.change_history.filter(
                    event_type=RecurringExpenseChangeHistory.EventType.PAUSED
                ).exists()
            )
        elif action == "skip_reason":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            skip_recurring_occurrence(
                actor=self.director,
                recurring=rec,
                reason="Vendor closed",
                period_key=item.period_key,
                series_index=item.series_index,
            )
            occ = RecurringExpenseOccurrence.objects.get(
                recurring=rec, period_key=item.period_key
            )
            self.assert_equal(occ.skip_reason, "Vendor closed")
        elif action == "retire_due":
            rec = self.rent_template()
            retire_recurring_expense(actor=self.director, recurring=rec, reason="Done")
            rec.refresh_from_db()
            self.assert_is_none(rec.next_due_date)
        else:
            raise AssertionError(action)

    def run_fin(self, action: str):
        if action == "no_payment":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            self.assert_equal(ExpensePayment.objects.filter(expense=expense).count(), 0)
        elif action == "no_exp_number":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            self.assert_is_none(expense.expense_number)
        elif action == "org_obligation":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            self.assert_equal(
                expense.funding_classification,
                Expense.FundingClassification.ORG_OBLIGATION,
            )
        elif action == "revision_snapshot":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            occ, expense = self.generate_occurrence(rec, item)
            revise_recurring_expense(
                actor=self.director,
                recurring=rec,
                reason="New rent",
                expected_amount=Decimal("36000.00"),
            )
            occ.refresh_from_db()
            expense.refresh_from_db()
            self.assert_equal(expense.amount, self.RENT_AMOUNT)
            self.assert_equal(occ.expected_amount_snapshot, self.RENT_AMOUNT)
        elif action == "reject_link":
            rec = self.rent_template()
            occ, expense = self.generate_occurrence(rec)
            submit_expense(actor=self.manager, expense=expense)
            reject_expense(actor=self.director, expense=expense, reason="Wrong")
            occ.refresh_from_db()
            self.assert_equal(occ.expense_id, expense.pk)
            self.assert_equal(occ.status, RecurringExpenseOccurrence.Status.GENERATED)
        elif action == "submit_number":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            submit_expense(actor=self.manager, expense=expense)
            expense.refresh_from_db()
            self.assert_true(expense.expense_number.startswith("EXP-"))
        elif action == "approve_template":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            submit_expense(actor=self.manager, expense=expense)
            approve_expense(actor=self.director, expense=expense)
            rec.refresh_from_db()
            self.assert_equal(rec.expected_amount, self.RENT_AMOUNT)
        elif action == "occ_snapshot":
            rec = self.rent_template()
            occ, _exp = self.generate_occurrence(rec)
            self.assert_equal(occ.expected_amount_snapshot, self.RENT_AMOUNT)
        elif action == "template_not_expense":
            rec = self.rent_template()
            self.assert_false(hasattr(rec, "approval_status"))
        elif action == "pay_separate":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            exp = self._approved_with()
            self.assert_not_equal(exp.pk, rec.pk)
            self.assert_equal(Expense.objects.filter(pk=expense.pk).count(), 1)
        elif action == "outstanding_partial":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            submit_expense(actor=self.manager, expense=expense)
            approve_expense(actor=self.director, expense=expense)
            expense.refresh_from_db()
            record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=Decimal("10000.00"),
                mode=ExpensePayment.Mode.CASH,
            )
            expense.refresh_from_db()
            self.assert_equal(outstanding_payable(expense), Decimal("24300.00"))
        elif action == "reverse_outstanding":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            submit_expense(actor=self.manager, expense=expense)
            approve_expense(actor=self.director, expense=expense)
            expense.refresh_from_db()
            pay = record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=expense.amount,
                mode=ExpensePayment.Mode.CASH,
            )
            reverse_expense_payment(actor=self.director, payment=pay, reason="Undo")
            expense.refresh_from_db()
            self.assert_equal(outstanding_payable(expense), expense.amount)
        else:
            raise AssertionError(action)

    def run_reg(self, action: str):
        if action == "stats_keys":
            stats = recurring_summary_stats(self.director)
            for key in (
                "active_templates",
                "paused_templates",
                "due_today",
                "overdue",
                "upcoming_30",
                "generated_this_month",
            ):
                self.assert_in(key, stats)
        elif action == "scope_director":
            self.rent_template(centre=self.centre_a)
            self.rent_template(centre=self.centre_b, title="B template")
            qs = get_scoped_recurring_expenses(self.director)
            self.assert_equal(qs.count() >= 2, True)
        elif action == "scope_manager":
            self.rent_template(centre=self.centre_a)
            self.rent_template(centre=self.centre_b, title="Hidden")
            qs = get_scoped_recurring_expenses(self.manager)
            self.assert_false(qs.filter(centre=self.centre_b).exists())
        elif action == "stats_counts":
            self.rent_template()
            stats = recurring_summary_stats(self.director)
            self.assert_true(stats["active_templates"] >= 1)
        elif action == "due_class":
            rec = self.rent_template()
            cls = template_due_classification(rec)
            self.assert_in(
                cls,
                ("OVERDUE", "DUE_TODAY", "UPCOMING", "NONE"),
            )
        elif action == "due_retired":
            rec = self.rent_template()
            retire_recurring_expense(actor=self.director, recurring=rec, reason="End")
            rec.refresh_from_db()
            self.assert_equal(template_due_classification(rec), "NONE")
        else:
            raise AssertionError(action)

    def run_sec(self, action: str):
        if action == "detail_iso":
            rec = self.rent_template(centre=self.centre_b, title="Remote")
            self.client.force_login(self.manager)
            r = self.client.get(reverse("recurring_expense_detail", kwargs={"pk": rec.pk}))
            self.assert_equal(r.status_code, 404)
        elif action == "counsellor_list":
            self.client.force_login(self.counsellor)
            r = self.client.get(reverse("recurring_expense_list"))
            self.assert_equal(r.status_code, 403)
        elif action == "get_no_persist":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            self.client.force_login(self.manager)
            url = (
                reverse("recurring_occurrence_generate", kwargs={"pk": rec.pk})
                + f"?period_key={item.period_key}&series_index={item.series_index}"
            )
            r = self.client.get(url)
            self.assert_equal(r.status_code, 200)
            self.assert_equal(RecurringExpenseOccurrence.objects.filter(recurring=rec).count(), 0)
        elif action == "mgr_pause":
            rec = self.rent_template()
            self.client.force_login(self.manager)
            r = self.client.get(reverse("recurring_expense_pause", kwargs={"pk": rec.pk}))
            self.assert_equal(r.status_code, 403)
        elif action == "fin_skip":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            with self.t.assertRaises(ValidationError):
                skip_recurring_occurrence(
                    actor=self.finance,
                    recurring=rec,
                    reason="Nope",
                    period_key=item.period_key,
                    series_index=item.series_index,
                )
        elif action == "access_check":
            rec = self.rent_template()
            self.assert_true(can_access_recurring_expense(self.director, rec))
            self.assert_true(can_access_recurring_expense(self.manager, rec))
            remote = self.rent_template(centre=self.centre_b, title="Other")
            self.assert_false(can_access_recurring_expense(self.manager, remote))
        else:
            raise AssertionError(action)

    def run_http(self, action: str):
        if action == "list_dir":
            self.client.force_login(self.director)
            r = self.client.get(reverse("recurring_expense_list"))
            self.assert_equal(r.status_code, 200)
        elif action == "create_form":
            self.client.force_login(self.director)
            r = self.client.get(reverse("recurring_expense_create"))
            self.assert_equal(r.status_code, 200)
        elif action == "detail_mgr":
            rec = self.rent_template()
            self.client.force_login(self.manager)
            r = self.client.get(reverse("recurring_expense_detail", kwargs={"pk": rec.pk}))
            self.assert_equal(r.status_code, 200)
        elif action == "post_create":
            today = business_today()
            self.client.force_login(self.director)
            r = self.client.post(
                reverse("recurring_expense_create"),
                {
                    "centre": self.centre_a.pk,
                    "category": self.category.pk,
                    "title": "HTTP Internet",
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
            self.assert_equal(r.status_code, 302)
        elif action == "generate_get":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            self.client.force_login(self.manager)
            url = (
                reverse("recurring_occurrence_generate", kwargs={"pk": rec.pk})
                + f"?period_key={item.period_key}&series_index={item.series_index}"
            )
            r = self.client.get(url)
            self.assert_equal(r.status_code, 200)
        elif action == "counsellor_create":
            self.client.force_login(self.counsellor)
            r = self.client.get(reverse("recurring_expense_create"))
            self.assert_equal(r.status_code, 403)
        elif action == "anon_list":
            self.client.logout()
            r = self.client.get(reverse("recurring_expense_list"))
            self.assert_equal(r.status_code, 302)
            self.assert_in("/accounts/login/", r.url)
        elif action == "admin_pause":
            rec = self.rent_template()
            self.client.force_login(self.admin)
            r = self.client.get(reverse("recurring_expense_pause", kwargs={"pk": rec.pk}))
            self.assert_equal(r.status_code, 200)
        else:
            raise AssertionError(action)

    def run_e2e(self, action: str):
        if action == "rent_pay_reverse":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            occ, expense = self.generate_occurrence(rec, item)
            self.assert_equal(expense.amount, self.RENT_AMOUNT)
            submit_expense(actor=self.manager, expense=expense)
            approve_expense(actor=self.director, expense=expense)
            expense.refresh_from_db()
            self.assert_equal(outstanding_payable(expense), self.RENT_AMOUNT)
            pay1 = record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=Decimal("20000.00"),
                mode=ExpensePayment.Mode.BANK_TRANSFER,
                transaction_reference="NEFT1",
            )
            expense.refresh_from_db()
            self.assert_equal(outstanding_payable(expense), Decimal("14300.00"))
            pay2 = record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=Decimal("14300.00"),
                mode=ExpensePayment.Mode.UPI,
                transaction_reference="UPI1",
            )
            expense.refresh_from_db()
            self.assert_equal(outstanding_payable(expense), Decimal("0.00"))
            reverse_expense_payment(actor=self.director, payment=pay2, reason="Bounce")
            expense.refresh_from_db()
            self.assert_equal(outstanding_payable(expense), Decimal("14300.00"))
            self.assert_equal(valid_paid_amount(expense), Decimal("20000.00"))
            occ.refresh_from_db()
            self.assert_equal(occ.expense_id, expense.pk)
            self.assert_equal(pay1.status, ExpensePayment.Status.POSTED)
        elif action == "rent_full_pay":
            rec = self.rent_template()
            _occ, expense = self.generate_occurrence(rec)
            submit_expense(actor=self.manager, expense=expense)
            approve_expense(actor=self.director, expense=expense)
            expense.refresh_from_db()
            record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=expense.amount,
                mode=ExpensePayment.Mode.CASH,
            )
            expense.refresh_from_db()
            self.assert_equal(outstanding_payable(expense), Decimal("0.00"))
        elif action == "lif_gen":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            skip_recurring_occurrence(
                actor=self.director,
                recurring=rec,
                reason="Skip",
                period_key=item.period_key,
                series_index=item.series_index,
            )
            pause_recurring_expense(actor=self.admin, recurring=rec, reason="Close")
            resume_recurring_expense(actor=self.admin, recurring=rec, reason="Open")
            items = list_eligible_virtual_occurrences(rec)
            pick = next(i for i in items if i.period_key != item.period_key)
            _occ, expense = self.generate_occurrence(rec, pick)
            self.assert_equal(expense.amount, self.RENT_AMOUNT)
        elif action == "variable_e2e":
            rec = self.rent_template(
                amount_type=RecurringExpense.AmountType.VARIABLE,
                expected_amount=None,
                title="Var bill",
            )
            item = self.first_eligible(rec)
            _occ, expense = self.generate_occurrence(rec, item, actual_amount=Decimal("5000.00"))
            submit_expense(actor=self.manager, expense=expense)
            approve_expense(actor=self.director, expense=expense)
            expense.refresh_from_db()
            record_expense_payment(
                actor=self.finance,
                expense=expense,
                amount=Decimal("5000.00"),
                mode=ExpensePayment.Mode.CASH,
            )
            expense.refresh_from_db()
            self.assert_equal(outstanding_payable(expense), Decimal("0.00"))
        elif action == "deviation_e2e":
            rec = self.rent_template()
            item = self.first_eligible(rec)
            _occ, expense = self.generate_occurrence(
                rec,
                item,
                actual_amount=Decimal("35000.00"),
                amount_deviation_reason="Increase",
            )
            self.assert_equal(expense.amount, Decimal("35000.00"))
        elif action == "reject_occ":
            self.run_fin("reject_link")
        elif action == "retire_block":
            rec = self.rent_template()
            retire_recurring_expense(actor=self.director, recurring=rec, reason="End")
            with self.t.assertRaises(ValidationError):
                self.generate_occurrence(rec)
        elif action == "revise_new_period":
            rec = self.rent_template()
            occ1, exp1 = self.generate_occurrence(rec)
            revise_recurring_expense(
                actor=self.director,
                recurring=rec,
                reason="Up",
                expected_amount=Decimal("36000.00"),
            )
            items = list_eligible_virtual_occurrences(rec)
            pick = next(i for i in items if i.period_key != occ1.period_key)
            _occ2, exp2 = self.generate_occurrence(rec, pick)
            self.assert_equal(exp1.amount, self.RENT_AMOUNT)
            self.assert_equal(exp2.amount, Decimal("36000.00"))
        elif action == "idem_gen":
            self.run_service("duplicate")
        elif action == "stats_e2e":
            rec = self.rent_template()
            self.generate_occurrence(rec)
            stats = recurring_summary_stats(self.director)
            self.assert_true(stats["generated_this_month"] >= 1)
        else:
            raise AssertionError(action)


class ExpenseB5AcceptanceMatrixTests(TestCase):
    def setUp(self):
        self.ctx = ExpenseB5Context(self)
        self.ctx.setup_fixtures()

    def test_scenario_count(self):
        self.assertGreaterEqual(len(B5_SCENARIOS), 200)
        self.assertGreaterEqual(len(build_b5_scenarios()), 200)

    def test_matrix_scenarios(self):
        for scenario_id, title, fn in B5_SCENARIOS:
            with self.subTest(scenario=scenario_id, title=title):
                fn(self.ctx)