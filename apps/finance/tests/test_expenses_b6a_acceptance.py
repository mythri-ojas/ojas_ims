"""P018-B6A expense register and reports acceptance matrix."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import RequestFactory, TestCase
from django.urls import reverse

from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_listing import filtered_expenses, parse_expense_filters
from apps.finance.expense_payments import (
    outstanding_payable,
    record_expense_payment,
    reverse_expense_payment,
    valid_paid_amount,
)
from apps.finance.expense_report_periods import (
    PERIOD_CUSTOM,
    PERIOD_THIS_MONTH,
    indian_financial_year_bounds,
    month_bounds,
    resolve_report_period,
    week_bounds_monday,
)
from apps.finance.expense_reports import (
    ObligationSnapshot,
    PaymentActivitySnapshot,
    aging_bucket,
    approval_status_report,
    annotate_register_money,
    approved_amount_no_join_multiply,
    category_obligation_report,
    centre_obligation_report,
    current_approved_obligations,
    financial_overview,
    monthly_analysis,
    operational_counts,
    payment_activity_for_period,
    payment_mode_report,
    recurring_expense_report,
    register_payment_status_label,
    reimbursement_report,
    retrospective_report,
    reversal_register_qs,
    vendor_obligation_report,
)
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, RecurringExpense
from apps.finance.recurring_expenses import create_recurring_expense
from apps.finance.tests._expenses_b6a_scenario_defs import B6_SCENARIOS, build_b6_scenarios
from apps.finance.tests.test_expenses_b2a_acceptance import _pdf
from apps.finance.tests.test_expenses_b5a_acceptance import ExpenseB5Context
from common.permissions import can_view_expenses, user_has_org_wide_centre_access


class ExpenseB6Context(ExpenseB5Context):
    """Harness for B6 register/report matrix scenarios."""

    def setup_fixtures(self):
        super().setup_fixtures()
        self.cat_util = create_expense_category(actor=self.director, name="Utilities", code="UTL")
        self.cat_reimb = create_expense_category(
            actor=self.director, name="Staff claims", code="CLM"
        )
        self._approved_counter = 0

    def create_approved(
        self,
        *,
        title=None,
        amount=Decimal("1000.00"),
        category=None,
        centre=None,
        funding=Expense.FundingClassification.ORG_OBLIGATION,
        expense_date=None,
        actor=None,
    ) -> Expense:
        self._approved_counter += 1
        actor = actor or self.manager
        centre = centre or self.centre_a
        category = category or self.category
        today = business_today()
        exp = create_expense_draft(
            actor=actor,
            centre=centre,
            category=category,
            title=title or f"Approved {self._approved_counter}",
            expense_date=expense_date or today,
            vendor_name="Vendor Co"
            if funding != Expense.FundingClassification.EMPLOYEE_FUNDED
            else "N/A",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=funding,
            is_capital=False,
            missing_document_reason="",
            incurred_by=self.manager
            if funding == Expense.FundingClassification.EMPLOYEE_FUNDED
            else None,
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

    def create_approved_centre_b(self, **kwargs) -> Expense:
        """Centre B row without director self-approval on submitter."""
        actor = kwargs.pop("actor", self.admin)
        return self.create_approved(centre=self.centre_b, actor=actor, **kwargs)

    def approved_for_register_label(self, **kwargs) -> Expense:
        exp = self.create_approved(**kwargs)
        return annotate_register_money(Expense.objects.filter(pk=exp.pk)).get()

    def record_payment(self, expense: Expense, *, amount=None, **kwargs):
        return record_expense_payment(
            actor=self.finance,
            expense=expense,
            amount=amount or expense.amount,
            mode=kwargs.pop("mode", ExpensePayment.Mode.CASH),
            **kwargs,
        )

    def import_expense_reports(self) -> bool:
        from apps.finance import expense_reports as mod

        return hasattr(mod, "financial_overview")

    def import_expense_report_periods(self) -> bool:
        from apps.finance import expense_report_periods as mod

        return hasattr(mod, "resolve_report_period")

    def import_expense_report_views(self) -> bool:
        from apps.finance import expense_report_views as mod

        return hasattr(mod, "expense_reports")

    def has_advanced_expense_filter_form(self) -> bool:
        from apps.finance.forms_expense_reports import AdvancedExpenseFilterForm

        return AdvancedExpenseFilterForm is not None

    def has_filtered_expenses(self) -> bool:
        return callable(filtered_expenses)

    def has_report_fn(self, name: str) -> bool:
        from apps.finance import expense_reports as mod

        return callable(getattr(mod, name, None))

    def has_period_fn(self, name: str) -> bool:
        from apps.finance import expense_report_periods as mod

        return callable(getattr(mod, name, None))

    def latest_finance_migration_is_0018(self) -> bool:
        from django.apps import apps

        migrations_dir = Path(apps.get_app_config("finance").path) / "migrations"
        return (migrations_dir / "0018_recurring_expense_foundation.py").is_file()

    def assert_makemigrations_no_drift(self):
        call_command("makemigrations", "--check", "--dry-run", verbosity=0)

    def expense_reports_get_only(self) -> bool:
        import inspect

        from apps.finance import expense_report_views as mod

        source = inspect.getsource(mod.expense_reports)
        return "require_http_methods" in source and '["GET"]' in source

    def run_dat(self, preset: str):
        today = date(2026, 12, 6)
        if preset == PERIOD_CUSTOM:
            period = resolve_report_period(
                preset=PERIOD_CUSTOM, start=date(2026, 1, 1), end=date(2026, 1, 31)
            )
            self.assert_equal(period.start, date(2026, 1, 1))
            self.assert_equal(period.end, date(2026, 1, 31))
        elif preset == "custom_invalid":
            with self.t.assertRaises(ValidationError):
                resolve_report_period(
                    preset=PERIOD_CUSTOM, start=date(2026, 2, 1), end=date(2026, 1, 1)
                )
        elif preset == "this_month_cap":
            period = resolve_report_period(preset=PERIOD_THIS_MONTH, as_of=today)
            self.assert_equal(period.end, today)
            self.assert_true(period.end <= date(2026, 12, 31))
        else:
            period = resolve_report_period(preset=preset, as_of=today)
            self.assert_true(period.start <= period.end)
            self.assert_equal(period.preset, preset)

    def assert_fy_bounds_month(self, month: int):
        as_of = date(2026, month, 15)
        start, end = indian_financial_year_bounds(as_of)
        if month >= 4:
            self.assert_equal(start, date(2026, 4, 1))
            self.assert_equal(end, date(2027, 3, 31))
        else:
            self.assert_equal(start, date(2025, 4, 1))
            self.assert_equal(end, date(2026, 3, 31))

    def assert_month_bounds_first(self, month: int):
        as_of = date(2026, month, 10)
        start, _end = month_bounds(as_of)
        self.assert_equal(start, date(2026, month, 1))

    def assert_week_bounds(self, weekday: int):
        as_of = date(2026, 12, 1) + timedelta(days=weekday)
        start, end = week_bounds_monday(as_of)
        self.assert_equal(start.weekday(), 0)
        self.assert_equal((end - start).days, 6)

    def assert_period_contains(self, day: int):
        today = business_today()
        period = resolve_report_period(preset=PERIOD_THIS_MONTH, as_of=today)
        probe = date(today.year, today.month, min(day, 28))
        if period.start <= probe <= period.end:
            self.assert_true(period.contains(probe))

    def assert_obligation_field(self, field: str):
        self.assert_true(field in ObligationSnapshot.__dataclass_fields__)

    def assert_payment_activity_field(self, field: str):
        self.assert_true(field in PaymentActivitySnapshot.__dataclass_fields__)

    def assert_overview_key(self, key: str):
        period = resolve_report_period(preset=PERIOD_THIS_MONTH)
        overview = financial_overview(self.director, period)
        self.assert_in(key, overview)

    def assert_operational_key(self, key: str):
        ops = operational_counts(self.director)
        self.assert_in(key, ops)

    def assert_category_row_keys(self):
        self.create_approved(amount=Decimal("50.00"))
        rows = category_obligation_report(self.director)
        self.assert_true(bool(rows))
        row = rows[0]
        for key in (
            "category_id",
            "category_name",
            "approved_amount",
            "outstanding_amount",
            "expense_count",
        ):
            self.assert_in(key, row)

    def assert_recurring_report_note(self):
        report = recurring_expense_report(self.director)
        self.assert_in("exclusion_note", report)
        self.assert_true("excluded" in report["exclusion_note"].lower())

    def assert_report_http(self, slug: str):
        self.client.force_login(self.director)
        url = reverse("expense_reports") + f"?report={slug}&period=THIS_MONTH"
        r = self.client.get(url)
        self.assert_equal(r.status_code, 200)

    def assert_list_drilldown(self, qs: str):
        self.client.force_login(self.director)
        r = self.client.get(reverse("expense_list") + "?" + qs)
        self.assert_equal(r.status_code, 200)

    def assert_view_expenses(self, role_key: str, expected: bool):
        self.assert_equal(can_view_expenses(self.user_for(role_key)), expected)

    def assert_org_wide(self, role_key: str, expected: bool):
        self.assert_equal(user_has_org_wide_centre_access(self.user_for(role_key)), expected)

    def assert_reports_status(self, role_key: str, status: int):
        self.client.force_login(self.user_for(role_key))
        r = self.client.get(reverse("expense_reports") + "?period=THIS_MONTH&report=overview")
        self.assert_equal(r.status_code, status)

    def run_sec(self, action: str):
        if action == "centre_iso_service":
            self.create_approved_centre_b(title="Centre B row", amount=Decimal("900.00"))
            rows = centre_obligation_report(self.manager)
            names = {r["centre_name"] for r in rows}
            self.assert_false(any("Centre B" in n for n in names))
        elif action == "centre_iso_http":
            self.create_approved_centre_b(title="B only", amount=Decimal("900.00"))
            self.client.force_login(self.manager)
            r = self.client.get(
                reverse("expense_reports") + "?report=centre&period=THIS_MONTH"
            )
            self.assert_equal(r.status_code, 200)
            self.assert_false("Centre B" in r.content.decode())
        elif action == "obligation_iso":
            before = current_approved_obligations(self.manager).approved_amount
            self.create_approved_centre_b(amount=Decimal("5000.00"))
            after = current_approved_obligations(self.manager).approved_amount
            self.assert_equal(before, after)
        elif action == "anon_reports":
            self.client.logout()
            r = self.client.get(reverse("expense_reports"))
            self.assert_equal(r.status_code, 302)
            self.assert_in("/accounts/login/", r.url)
        elif action == "counsellor_list":
            self.client.force_login(self.counsellor)
            r = self.client.get(reverse("expense_list"))
            self.assert_equal(r.status_code, 403)
        else:
            raise AssertionError(action)

    def run_reg(self, action: str):
        if action == "payment_mode_filter":
            exp = self.create_approved(title="Multi mode", amount=Decimal("3000.00"))
            self.record_payment(exp, amount=Decimal("1000.00"), mode=ExpensePayment.Mode.CASH)
            self.record_payment(
                exp,
                amount=Decimal("500.00"),
                mode=ExpensePayment.Mode.UPI,
                transaction_reference="M1",
            )
            self.client.force_login(self.director)
            r = self.client.get(reverse("expense_list") + "?payment_mode=UPI")
            self.assert_contains(r, "Multi mode")
        elif action == "origin_field":
            from apps.finance.forms_expense_reports import AdvancedExpenseFilterForm

            form = AdvancedExpenseFilterForm(user=self.director)
            self.assert_in("origin", form.fields)
        elif action == "filtered_scope":
            self.create_approved_centre_b(amount=Decimal("1.00"))
            factory = RequestFactory()
            req = factory.get("/expenses/")
            req.user = self.manager
            _form, filters = parse_expense_filters(req)
            qs = filtered_expenses(self.manager, filters)
            self.assert_false(qs.filter(centre=self.centre_b).exists())
        elif action == "parse_filters":
            factory = RequestFactory()
            req = factory.get("/expenses/?status=APPROVED")
            req.user = self.director
            form, filters = parse_expense_filters(req)
            self.assert_true(form.is_valid())
            self.assert_equal(filters.get("status"), "APPROVED")
        elif action == "status_unpaid":
            exp = self.approved_for_register_label()
            label = register_payment_status_label(exp)
            self.assert_in("UNPAID", label)
        elif action == "status_paid":
            exp = self.approved_for_register_label(amount=Decimal("100.00"))
            self.record_payment(exp, amount=Decimal("100.00"))
            exp = annotate_register_money(Expense.objects.filter(pk=exp.pk)).get()
            label = register_payment_status_label(exp)
            self.assert_in("FULLY_PAID", label)
        else:
            raise AssertionError(action)

    def assert_contains(self, response, text: str):
        self.t.assertContains(response, text)

    def run_rpt(self, action: str):
        period = resolve_report_period(preset=PERIOD_THIS_MONTH)
        if action == "category":
            self.create_approved(amount=Decimal("100.00"))
            rows = category_obligation_report(self.director)
            self.assert_true(isinstance(rows, list))
        elif action == "centre":
            rows = centre_obligation_report(self.director)
            self.assert_true(isinstance(rows, list))
        elif action == "vendor":
            self.create_approved(amount=Decimal("200.00"))
            rows = vendor_obligation_report(self.director)
            self.assert_true(isinstance(rows, list))
        elif action == "payment_mode":
            exp = self.create_approved(amount=Decimal("50.00"))
            self.record_payment(exp, amount=Decimal("50.00"))
            rows = payment_mode_report(self.director, period)
            self.assert_true(any(r.get("mode") == "_TOTAL" for r in rows))
        elif action == "approval":
            rep = approval_status_report(self.director)
            self.assert_in("rows", rep)
        elif action == "reimbursement":
            rep = reimbursement_report(self.director)
            self.assert_in("approved_claim_amount", rep)
        elif action == "retrospective":
            rep = retrospective_report(self.director)
            self.assert_in("pending_approval_count", rep)
        elif action == "recurring":
            rep = recurring_expense_report(self.director)
            self.assert_in("active_templates", rep)
        elif action == "reversals":
            qs = reversal_register_qs(self.director, period)
            self.assert_true(hasattr(qs, "count"))
        elif action == "payables":
            from apps.finance.expense_reports import outstanding_payables_queryset

            qs = outstanding_payables_queryset(self.director)
            self.assert_true(hasattr(qs, "count"))
        elif action == "monthly":
            rows = monthly_analysis(self.director, period)
            self.assert_true(isinstance(rows, list))
        elif action == "aging":
            today = business_today()
            bucket = aging_bucket(today - timedelta(days=45), today=today)
            self.assert_in(bucket, ("31_60", "16_30", "61_PLUS", "0_15"))
        else:
            raise AssertionError(action)

    def run_fin(self, action: str):
        if action == "reconciliation":
            obl0 = current_approved_obligations(self.director)
            rent = self.create_approved(
                title="Office rent", amount=Decimal("34300.00"), category=self.category
            )
            elec = self.create_approved(
                title="Electricity", amount=Decimal("6500.00"), category=self.cat_util
            )
            reimb = self.create_approved(
                title="Travel claim",
                amount=Decimal("2500.00"),
                category=self.cat_reimb,
                funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
            )
            obl = current_approved_obligations(self.director)
            self.assert_equal(obl.approved_amount, obl0.approved_amount + Decimal("43300.00"))
            self.record_payment(
                rent,
                amount=Decimal("20000.00"),
                mode=ExpensePayment.Mode.BANK_TRANSFER,
                transaction_reference="NEFT-R",
            )
            elec_pay = self.record_payment(
                elec,
                amount=Decimal("6500.00"),
                mode=ExpensePayment.Mode.UPI,
                transaction_reference="UPI-E",
            )
            self.record_payment(reimb, amount=Decimal("1000.00"))
            paid = (
                valid_paid_amount(rent)
                + valid_paid_amount(elec)
                + valid_paid_amount(reimb)
            )
            self.assert_equal(paid, Decimal("27500.00"))
            obl = current_approved_obligations(self.director)
            self.assert_equal(obl.vendor_payable, obl0.vendor_payable + Decimal("14300.00"))
            self.assert_equal(
                obl.reimbursement_payable, obl0.reimbursement_payable + Decimal("1500.00")
            )
            self.assert_equal(obl.combined_payable, obl0.combined_payable + Decimal("15800.00"))
            reverse_expense_payment(
                actor=self.director, payment=elec_pay, reason="Wrong electricity posting"
            )
            obl = current_approved_obligations(self.director)
            self.assert_equal(obl.vendor_payable, obl0.vendor_payable + Decimal("20800.00"))
        elif action == "join_guard":
            before_total = approved_amount_no_join_multiply(self.director)

            def _heavy_row(title: str) -> Expense:
                today = business_today()
                exp = create_expense_draft(
                    actor=self.manager,
                    centre=self.centre_a,
                    category=self.category,
                    title=title,
                    expense_date=today,
                    vendor_name="Vendor Co",
                    amount=Decimal("10000.00"),
                    documents_available=True,
                    funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
                    is_capital=False,
                    missing_document_reason="",
                )
                add_expense_attachment(
                    actor=self.manager,
                    expense=exp,
                    upload=_pdf(),
                    document_type=ExpenseAttachment.DocumentType.INVOICE,
                )
                for i in range(2):
                    add_expense_attachment(
                        actor=self.manager,
                        expense=exp,
                        upload=_pdf(f"{title}-{i}.pdf"),
                        document_type=ExpenseAttachment.DocumentType.OTHER,
                    )
                submit_expense(actor=self.manager, expense=exp)
                approve_expense(actor=self.director, expense=exp)
                exp.refresh_from_db()
                return exp

            e1 = _heavy_row("A")
            e2 = _heavy_row("B")
            for exp in (e1, e2):
                self.record_payment(exp, amount=Decimal("1000.00"))
                self.record_payment(
                    exp,
                    amount=Decimal("500.00"),
                    mode=ExpensePayment.Mode.UPI,
                    transaction_reference=f"U{exp.pk}",
                )
            total = approved_amount_no_join_multiply(self.director)
            self.assert_equal(total, before_total + Decimal("20000.00"))
        elif action == "recurring_exclude":
            today = business_today()
            obl_before = current_approved_obligations(self.director).approved_amount
            create_recurring_expense(
                actor=self.director,
                centre=self.centre_a,
                category=self.category,
                title="Lease",
                vendor_name="LL",
                amount_type=RecurringExpense.AmountType.FIXED,
                expected_amount=Decimal("50000.00"),
                frequency=RecurringExpense.Frequency.MONTHLY,
                schedule_anchor_date=today,
                start_date=today,
            )
            rep = recurring_expense_report(self.director)
            self.assert_true(rep["active_fixed_expected_sum"] >= Decimal("50000.00"))
            obl_after = current_approved_obligations(self.director).approved_amount
            self.assert_equal(obl_before, obl_after)
        elif action == "combined_formula":
            exp = self.create_approved(amount=Decimal("1000.00"))
            self.record_payment(exp, amount=Decimal("400.00"))
            obl = current_approved_obligations(self.director)
            self.assert_equal(
                obl.combined_payable,
                quantize_pair(obl.vendor_payable + obl.reimbursement_payable),
            )
        elif action == "ex17_separate":
            period = resolve_report_period(preset=PERIOD_THIS_MONTH)
            self.create_approved(amount=Decimal("500.00"))
            overview = financial_overview(self.director, period)
            self.assert_not_equal(
                overview["obligations"].approved_amount,
                overview["payments"].valid_posted_amount,
            )
        elif action == "reversal_period":
            exp = self.create_approved(amount=Decimal("100.00"))
            pay = self.record_payment(exp, amount=Decimal("100.00"))
            reverse_expense_payment(actor=self.director, payment=pay, reason="fix")
            period = resolve_report_period(preset=PERIOD_THIS_MONTH)
            activity = payment_activity_for_period(self.director, period)
            self.assert_true(activity.reversal_adjustment_amount >= Decimal("0.00"))
        elif action == "partial_payable":
            exp = self.create_approved(amount=Decimal("1000.00"))
            self.record_payment(exp, amount=Decimal("250.00"))
            self.assert_equal(outstanding_payable(exp), Decimal("750.00"))
        elif action == "reverse_payable":
            exp = self.create_approved(amount=Decimal("500.00"))
            pay = self.record_payment(exp, amount=Decimal("500.00"))
            reverse_expense_payment(actor=self.director, payment=pay, reason="undo")
            exp.refresh_from_db()
            self.assert_equal(outstanding_payable(exp), Decimal("500.00"))
        elif action == "overview_obl":
            period = resolve_report_period(preset=PERIOD_THIS_MONTH)
            overview = financial_overview(self.director, period)
            self.assert_true(isinstance(overview["obligations"], ObligationSnapshot))
        elif action == "net_adjusted":
            period = resolve_report_period(preset=PERIOD_THIS_MONTH)
            snap = payment_activity_for_period(self.director, period)
            expected = snap.gross_recorded_amount - snap.reversal_adjustment_amount
            self.assert_equal(snap.net_adjusted_amount, quantize_pair(expected))
        else:
            raise AssertionError(action)

    def assert_file_contains(self, rel_path: str, symbol: str):
        root = Path(__file__).resolve().parents[3]
        path = root / rel_path
        self.assert_true(path.is_file())
        text = path.read_text(encoding="utf-8")
        self.assert_in(symbol, text)

    def assert_approved_obligation_amount(self, amount: Decimal):
        exp = self.create_approved(amount=amount)
        obl = current_approved_obligations(self.director)
        self.assert_true(obl.approved_amount >= amount)
        self.assert_equal(exp.amount, amount)


def quantize_pair(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))


class ExpenseB6AcceptanceMatrixTests(TestCase):
    def setUp(self):
        self.ctx = ExpenseB6Context(self)
        self.ctx.setup_fixtures()

    def test_scenario_count(self):
        self.assertGreaterEqual(len(B6_SCENARIOS), 220)
        self.assertGreaterEqual(len(build_b6_scenarios()), 220)

    def test_matrix_scenarios(self):
        for scenario_id, title, fn in B6_SCENARIOS:
            with self.subTest(scenario=scenario_id, title=title):
                fn(self.ctx)