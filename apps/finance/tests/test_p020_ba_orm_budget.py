"""P020-BA ORM budget spot checks (isolated).

Accepted B5 bound for complete Operations Dashboard CaptureQueriesContext is ≤400
(see B5A ORM01). UNIFIED_DASHBOARD_QUERY_BUDGET=220 remains the documented presentation
budget constant (not a hard cap on the full dashboard including operational KPIs).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import RequestFactory, TestCase
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_dashboard import (
    UNIFIED_DASHBOARD_QUERY_BUDGET,
    build_unified_financial_dashboard_context,
)
from apps.finance.unified_financial_reports import build_unified_financial_report_context
from common.choices import PaymentMode

OUT = Path("docs/verification/p020-ba/orm-measurements.txt")
COMPLETE_DASHBOARD_BOUND = 400  # Accepted B5A ORM bound for build_dashboard_context


class P020BAORMBudgetTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.rf = RequestFactory()
        self.director = make_user(username="p020ba_orm_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="p020ba_orm_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="p020ba_orm_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="p020ba_orm_fin", role=User.Role.FINANCE)
        self.centre_a = create_centre(actor=self.director, code="ORBA", name="ORM BA A")
        self.centre_b = create_centre(actor=self.director, code="ORBB", name="ORM BA B")
        for u in (self.admin, self.manager, self.finance):
            assign_user_to_centre(
                actor=self.director, user=u, centre=self.centre_a, make_default=True
            )
        self.cat = create_expense_category(actor=self.director, name="ORM BA Cat", code="ORBC")
        self.course = make_course(name="ORM BA Course", course_code="OB")

    def _pdf(self):
        return SimpleUploadedFile("orm.pdf", b"%PDF-1.4 orm", content_type="application/pdf")

    def _expense(self, amount, centre, title):
        exp = create_expense_draft(
            actor=self.director,
            centre=centre,
            category=self.cat,
            title=title,
            expense_date=self.today,
            vendor_name="V",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        add_expense_attachment(
            actor=self.director,
            expense=exp,
            upload=self._pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=self.director, expense=exp)
        return approve_expense(actor=self.admin, expense=exp)

    def _measure(self, label, fn, rows):
        with CaptureQueriesContext(connection) as cap:
            fn()
        n = len(cap.captured_queries)
        rows.append(f"{label}: {n}")
        return n

    def _rpt(self, report="overview"):
        req = self.rf.get("/finance/reports/", {"report": report})
        req.user = self.director
        return build_unified_financial_report_context(req, user=self.director, report=report)

    def test_orm_budgets_and_write_evidence(self):
        self.assertEqual(UNIFIED_DASHBOARD_QUERY_BUDGET, 220)
        rows = [
            f"UNIFIED_DASHBOARD_QUERY_BUDGET={UNIFIED_DASHBOARD_QUERY_BUDGET}",
            f"COMPLETE_DASHBOARD_BOUND={COMPLETE_DASHBOARD_BOUND}",
        ]
        q0 = self._measure(
            "complete_dashboard_pop_0",
            lambda: build_dashboard_context(user=self.director),
            rows,
        )
        uf0 = self._measure(
            "unified_finance_only_pop_0",
            lambda: build_unified_financial_dashboard_context(self.director),
            rows,
        )
        r0 = self._measure("report_overview_pop_0", lambda: self._rpt("overview"), rows)
        self.assertLessEqual(q0, COMPLETE_DASHBOARD_BOUND)

        adm = make_admission(
            course=self.course,
            agreed_fee="100000.00",
            user=self.manager,
            student_name="ORM BA Stu",
            mobile="9876501301",
        )
        record_payment(
            admission=adm,
            amount="10000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="ormba-10",
            payment_date=self.today,
        )
        for i in range(5):
            exp = self._expense("1000.00", self.centre_a, f"orm-{i}")
            record_expense_payment(
                actor=self.director, expense=exp, amount="500.00", mode="CASH", payment_date=self.today
            )
        fa = Faculty.objects.create(name="ORM BA F", mobile="9000222001", is_active=True)
        fa.courses.add(self.course)
        ag = activate_agreement(
            actor=self.director,
            agreement=create_agreement(
                actor=self.director,
                faculty=fa,
                centre=self.centre_a,
                course=self.course,
                scheme="FIXED",
                fixed_amount="20000.00",
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
            ),
        )
        d = create_entitlement_draft(
            actor=self.director, agreement=ag, period_start=self.today, period_end=self.today
        )
        submit_entitlement(actor=self.director, entitlement=d)
        ent = approve_entitlement(actor=self.admin, entitlement=d)
        record_faculty_payout(
            actor=self.finance, entitlement=ent, amount="1000.00", mode="CASH", payment_date=self.today
        )

        q10 = self._measure(
            "complete_dashboard_pop_~10",
            lambda: build_dashboard_context(user=self.director),
            rows,
        )
        uf10 = self._measure(
            "unified_finance_only_pop_~10",
            lambda: build_unified_financial_dashboard_context(self.director),
            rows,
        )
        self._measure("report_overview_pop_~10", lambda: self._rpt("overview"), rows)
        self._measure("report_outflows_pop_~10", lambda: self._rpt("outflows"), rows)
        self._measure("report_payables_pop_~10", lambda: self._rpt("payables"), rows)
        self._measure("report_monthly_pop_~10", lambda: self._rpt("monthly"), rows)
        self.assertLessEqual(q10, COMPLETE_DASHBOARD_BOUND)

        for i in range(90):
            a = make_admission(
                course=self.course,
                agreed_fee="5000.00",
                user=self.manager,
                student_name=f"ORM S{i}",
                mobile=f"9876501{i:03d}",
            )
            record_payment(
                admission=a,
                amount="1000.00",
                mode=PaymentMode.CASH,
                user=self.admin,
                idempotency_key=f"ormba-s{i}",
                payment_date=self.today,
            )
        q100 = self._measure(
            "complete_dashboard_pop_~100stu",
            lambda: build_dashboard_context(user=self.director),
            rows,
        )
        uf100 = self._measure(
            "unified_finance_only_pop_~100stu",
            lambda: build_unified_financial_dashboard_context(self.director),
            rows,
        )
        self.assertLessEqual(q100, COMPLETE_DASHBOARD_BOUND)
        # Bounded growth: population size must not introduce N+1 blow-up.
        self.assertLessEqual(abs(q100 - q10), 50)
        self.assertLessEqual(abs(uf100 - uf10), 40)
        rows.append(f"delta_complete_100_vs_10={q100 - q10}")
        rows.append(f"delta_unified_100_vs_10={uf100 - uf10}")
        rows.append(f"baseline_complete_0={q0}")
        rows.append(f"baseline_unified_0={uf0}")
        rows.append(f"baseline_report_0={r0}")

        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text("\n".join(rows) + "\n", encoding="utf-8")
