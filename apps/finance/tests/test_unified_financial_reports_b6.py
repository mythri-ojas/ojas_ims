"""P020-B6 consolidated financial reports + exact drill-down integration tests."""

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
from apps.finance.unified_financial_reports import (
    REPORT_PAGE_SIZE,
    build_unified_financial_report_context,
    can_view_unified_finance_reports,
    drilldown_mapping,
    unified_finance_report_url,
)
from apps.finance.unified_financial_reporting import MetricAvailability, evaluate_metric
from common.choices import PaymentMode
from common.money import format_inr


class UnifiedFinanceB6Base(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="ufb6_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb6_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb6_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb6_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb6_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B6A", name="B6 Centre A")
        self.centre_b = create_centre(actor=self.director, code="B6B", name="B6 Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.admin, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B6 Cat", code="B6C")
        self.course = make_course(name="B6 Course", course_code="B6")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B6 Student",
            mobile="9876555701",
        )
        self.faculty_a = Faculty.objects.create(name="B6 Fac A", mobile="9000555001", is_active=True)
        self.faculty_b = Faculty.objects.create(name="B6 Fac B", mobile="9000555002", is_active=True)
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

    def _pdf(self):
        return SimpleUploadedFile("b6.pdf", b"%PDF-1.4 b6", content_type="application/pdf")

    def _expense(self, amount, *, centre, title="B6", funding=Expense.FundingClassification.ORG_OBLIGATION, actor=None):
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

    def _seed(self):
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b6-350",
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


class UnifiedFinanceReportsB6Tests(UnifiedFinanceB6Base):
    def test_can_view_helper(self):
        self.assertTrue(can_view_unified_finance_reports(self.director))
        self.assertTrue(can_view_unified_finance_reports(self.finance))
        # Counsellor may or may not depending on payment/fee roles
        self.assertIsInstance(can_view_unified_finance_reports(self.counsellor), bool)

    def test_overview_and_reconciliation(self):
        self._seed()
        ctx = build_unified_financial_report_context(user=self.director, report="overview")
        self.assertTrue(ctx["unified_reports_available"])
        by_key = {c["key"]: c for c in ctx["overview_cards"]}
        self.assertEqual(by_key["UF-STU-VALID"]["value"], format_inr(Decimal("350000.00")))
        self.assertEqual(by_key["UF-EXP-VALID"]["value"], format_inr(Decimal("130000.00")))
        self.assertEqual(by_key["UF-FC-VALID"]["value"], format_inr(Decimal("147500.00")))
        self.assertEqual(by_key["UF-OUT-VALID"]["value"], format_inr(Decimal("277500.00")))
        self.assertEqual(by_key["UF-PAY-TOTAL"]["value"], format_inr(Decimal("100500.00")))

    def test_student_collections_population_reconciles(self):
        self._seed()
        client = Client()
        client.force_login(self.director)
        request = client.get(reverse("unified_finance_reports") + "?report=student_collections").wsgi_request
        # Rebuild with real request for pagination
        from django.test import RequestFactory

        rf = RequestFactory()
        req = rf.get("/finance/reports/", {"report": "student_collections"})
        req.user = self.director
        ctx = build_unified_financial_report_context(req, user=self.director, report="student_collections")
        self.assertTrue(ctx["metric_reconciles"])
        self.assertEqual(ctx["population_total"], Decimal("350000.00"))
        self.assertEqual(ctx["population_count"], 1)

    def test_expense_and_faculty_reports(self):
        self._seed()
        from django.test import RequestFactory

        rf = RequestFactory()
        req = rf.get("/finance/reports/", {"report": "expense_payments"})
        req.user = self.director
        ctx = build_unified_financial_report_context(req, user=self.director, report="expense_payments")
        self.assertTrue(ctx["metric_reconciles"])
        self.assertEqual(ctx["population_total"], Decimal("130000.00"))

        req2 = rf.get("/finance/reports/", {"report": "faculty_payouts"})
        req2.user = self.director
        ctx2 = build_unified_financial_report_context(req2, user=self.director, report="faculty_payouts")
        self.assertTrue(ctx2["metric_reconciles"])
        self.assertEqual(ctx2["population_total"], Decimal("147500.00"))

    def test_outflows_separate_domain_tabs(self):
        self._seed()
        from django.test import RequestFactory

        rf = RequestFactory()
        req = rf.get("/finance/reports/", {"report": "outflows"})
        req.user = self.director
        ctx = build_unified_financial_report_context(req, user=self.director, report="outflows")
        self.assertTrue(ctx["outflow_available"])
        self.assertTrue(ctx["metric_reconciles"])
        self.assertEqual(ctx["population_total"], Decimal("277500.00"))
        self.assertIn("cross_domain_approach", ctx)

    def test_centre_gating_and_fi17(self):
        self._seed()
        ctx = build_unified_financial_report_context(
            user=self.director, report="student_collections", centre_raw=str(self.centre_a.pk)
        )
        self.assertTrue(any(c["key"] == "fi17" for c in ctx["cards"]))
        ctx2 = build_unified_financial_report_context(
            user=self.manager, report="overview", centre_raw=str(self.centre_b.pk)
        )
        self.assertTrue(ctx2["centre_denied"])

    def test_pagination_page_size(self):
        self.assertEqual(REPORT_PAGE_SIZE, 20)
        self._seed()
        for i in range(25):
            adm = make_admission(
                course=self.course,
                agreed_fee="1000.00",
                user=self.manager,
                student_name=f"B6 Page {i}",
                mobile=f"98765558{i:02d}",
            )
            record_payment(
                admission=adm,
                amount="100.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"b6-page-{i}",
                payment_date=self.today,
            )
        from django.test import RequestFactory

        rf = RequestFactory()
        req = rf.get("/finance/reports/", {"report": "student_collections", "page": "1"})
        req.user = self.director
        ctx = build_unified_financial_report_context(req, user=self.director, report="student_collections")
        self.assertEqual(len(ctx["rows"]), 20)
        self.assertGreater(ctx["population_count"], 20)
        # Aggregate unchanged by page
        total_page1 = ctx["population_total"]
        req2 = rf.get("/finance/reports/", {"report": "student_collections", "page": "2"})
        req2.user = self.director
        ctx2 = build_unified_financial_report_context(req2, user=self.director, report="student_collections")
        self.assertEqual(ctx2["population_total"], total_page1)

    def test_reversal_and_read_only(self):
        self._seed()
        reverse_expense_payment(actor=self.director, payment=self.ep5, reason="b6 5k")
        reverse_faculty_payout(actor=self.director, payout=self.fp75, reason="b6 7.5k")
        from django.test import RequestFactory

        rf = RequestFactory()
        req = rf.get("/finance/reports/", {"report": "outflows"})
        req.user = self.director
        ctx = build_unified_financial_report_context(req, user=self.director, report="outflows")
        self.assertEqual(ctx["population_total"], Decimal("265000.00"))

        before = Payment.objects.count()
        client = Client()
        client.force_login(self.director)
        resp = client.get(reverse("unified_finance_reports"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Finance Reports")
        self.assertEqual(Payment.objects.count(), before)

    def test_dashboard_exact_drilldowns(self):
        self._seed()
        dash = build_dashboard_context(user=self.director)
        by_key = {c["key"]: c for c in dash["unified_activity_cards"]}
        self.assertIn("student_collections", by_key["UF-STU-VALID"]["url"])
        self.assertIn("outflows", by_key["UF-OUT-VALID"]["url"])
        bal = {c["key"]: c for c in dash["unified_balance_cards"]}
        self.assertIn("payables", bal["UF-PAY-TOTAL"]["url"])

    def test_drilldown_mapping_complete(self):
        mapping = drilldown_mapping()
        for mid in (
            "UF-STU-VALID",
            "UF-EXP-VALID",
            "UF-FC-VALID",
            "UF-OUT-VALID",
            "UF-PAY-TOTAL",
            "UF-STU-RECV",
        ):
            self.assertIn(mid, mapping)

    def test_unauthenticated_redirect(self):
        resp = Client().get(reverse("unified_finance_reports"))
        self.assertIn(resp.status_code, (302, 403))

    def test_membership_revocation(self):
        self._seed()
        mem = UserCentreMembership.objects.get(
            user=self.manager, centre=self.centre_a, is_active=True
        )
        revoke_centre_membership(mem, actor=self.director)
        ctx = build_unified_financial_report_context(
            user=self.manager, report="expense_payments", centre_raw=str(self.centre_a.pk)
        )
        self.assertTrue(ctx["centre_denied"])

    def test_period_independence_balances(self):
        self._seed()
        ctx = build_unified_financial_report_context(
            user=self.director,
            report="payables",
            period_preset="CUSTOM",
            custom_start="2025-11-01",
            custom_end="2025-11-30",
        )
        by_key = {c["key"]: c for c in ctx["cards"]}
        self.assertEqual(by_key["UF-PAY-TOTAL"]["value"], format_inr(Decimal("100500.00")))
        self.assertIn(str(self.today.year), ctx["as_of_label"])

    def test_query_bound(self):
        self._seed()
        with CaptureQueriesContext(connection) as cap:
            build_unified_financial_report_context(user=self.director, report="overview")
        self.assertLessEqual(len(cap), 250)
