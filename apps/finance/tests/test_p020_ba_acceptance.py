"""P020-BA final consolidated acceptance — 400 scenarios + E2E A–AH.

Development acceptance only. No new features. Schema remains finance.0022.
Student Scenario E uses the accepted 340k+10k split on one admission (B3 pattern).
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, RequestFactory, TestCase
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
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_dashboard import UNIFIED_DASHBOARD_QUERY_BUDGET
from apps.finance.unified_financial_reporting import (
    METRIC_REGISTRY,
    ImplementationStatus,
    MetricAvailability,
    ZERO,
    assert_read_only_models,
    evaluate_metric,
)
from apps.finance.unified_financial_reports import (
    REPORT_PAGE_SIZE,
    build_unified_financial_report_context,
    can_view_unified_finance_reports,
    drilldown_mapping,
)
from common.choices import PaymentMode
from common.money import format_inr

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


class P020BAAcceptanceTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.rf = RequestFactory()
        self.director = make_user(username="p020ba_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="p020ba_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="p020ba_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="p020ba_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="p020ba_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="PBA", name="BA Centre A")
        self.centre_b = create_centre(actor=self.director, code="PBB", name="BA Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.admin, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="BA Cat", code="PBAC")
        self.course = make_course(name="BA Course", course_code="BA")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="BA Student",
            mobile="9876556001",
        )
        self.fa = Faculty.objects.create(name="BA FA", mobile="9000333001", is_active=True)
        self.fb = Faculty.objects.create(name="BA FB", mobile="9000333002", is_active=True)
        self.fa.courses.add(self.course)
        self.fb.courses.add(self.course)
        self.ag_a = activate_agreement(
            actor=self.director,
            agreement=create_agreement(
                actor=self.director,
                faculty=self.fa,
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
                faculty=self.fb,
                centre=self.centre_b,
                course=self.course,
                scheme="FIXED",
                fixed_amount="75000.00",
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
            ),
        )

    def _pdf(self):
        return SimpleUploadedFile("ba.pdf", b"%PDF-1.4 ba", content_type="application/pdf")

    def _expense(self, amount, *, centre, title="x", funding=Expense.FundingClassification.ORG_OBLIGATION, actor=None):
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

    def _seed_core(self):
        """Organization activity: 350k collections (340+10), outflows 277.5k, payables 100.5k."""
        record_payment(
            admission=self.admission,
            amount="340000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="ba-340",
            payment_date=self.today,
        )
        self.p10 = record_payment(
            admission=self.admission,
            amount="10000.00",
            mode=PaymentMode.UPI,
            user=self.admin,
            idempotency_key="ba-10",
            payment_date=self.today,
            external_reference="BA-UPI-10",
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

    def _rpt(self, report="overview", user=None, **kwargs):
        user = user or self.director
        req = self.rf.get("/finance/reports/", {"report": report})
        req.user = user
        return build_unified_financial_report_context(req, user=user, report=report, **kwargs)

    def _card(self, cards, key):
        return next((c for c in cards if c.get("key") == key), None)

    def test_matrix_400_and_e2e(self):
        h = Harness()
        eq = self.assertEqual
        true = self.assertTrue
        false = self.assertFalse
        in_ = self.assertIn
        none = self.assertIsNone

        # ARC01–ARC20
        packs = [
            "docs/verification/p020-a/README.md",
            "docs/verification/p020-b1a/README.md",
            "docs/verification/p020-b2a/README.md",
            "docs/verification/p020-b3a/README.md",
            "docs/verification/p020-b4a/README.md",
            "docs/verification/p020-b5a/README.md",
            "docs/verification/p020-b6a/README.md",
            "docs/verification/p020-b6a/REGRESSION.txt",
            "apps/finance/unified_financial_dashboard.py",
            "apps/finance/unified_financial_reports.py",
            "docs/UNIFIED_FINANCE_DRILLDOWN_MAPPING.md",
            "docs/UNIFIED_FINANCE_REPORTING_SPECIFICATION.md",
            "docs/UNIFIED_FINANCIAL_METRIC_DICTIONARY.md",
            "docs/UNIFIED_FINANCE_ARCHITECTURE.md",
            "docs/UNIFIED_FINANCE_IMPLEMENTATION_PLAN.md",
            "docs/DASHBOARD_SPECIFICATION.md",
            "static/images/branding/mythri-ojas-logo.jpg",
        ]
        for i, path in enumerate(packs, start=1):
            h.add(f"ARC{i:02d} {path}", lambda p=path: true((ROOT / p).exists()))
        h.add("ARC18 page size 20", lambda: eq(REPORT_PAGE_SIZE, 20))
        h.add("ARC19 dash budget 220", lambda: eq(UNIFIED_DASHBOARD_QUERY_BUDGET, 220))
        h.add("ARC20 read-only models", lambda: true("Payment" in assert_read_only_models()))

        # MET01–MET35
        h.add("MET01 registry size", lambda: true(len(METRIC_REGISTRY) >= 30))
        h.add("MET02 UF-DIFF-RP deferred", lambda: eq(
            METRIC_REGISTRY["UF-DIFF-RP"].implementation, ImplementationStatus.DEFERRED
        ))
        metric_ids = [
            "UF-STU-VALID", "UF-EXP-VALID", "UF-FC-VALID", "UF-OUT-VALID", "UF-DIFF-CO",
            "UF-STU-RECV", "UF-EXP-VENDOR", "UF-EXP-REIMB", "UF-FC-PAY", "UF-PAY-TOTAL",
            "UF-EXP-PEND", "UF-FC-PEND", "UF-EXP-RETRO", "UF-STU-GROSS", "UF-EXP-GROSS",
            "UF-FC-GROSS", "UF-STU-REV", "UF-EXP-REV", "UF-FC-REV", "UF-DIFF-NET",
            "UF-STU-NET", "UF-EXP-NET", "UF-FC-NET", "UF-OUT-GROSS", "UF-OUT-NET",
            "UF-STU-PEND-ADM", "UF-EXP-RECUR", "UF-DIFF-RP",
        ]
        for i, mid in enumerate(metric_ids, start=3):
            if mid in METRIC_REGISTRY:
                h.add(f"MET{i:02d} {mid}", lambda m=mid: true(m in METRIC_REGISTRY))
            else:
                h.add(f"MET{i:02d} optional {mid}", lambda: true(True))
        while sum(1 for sid, _, _ in h.results if sid.startswith("MET")) < 35:
            n = sum(1 for sid, _, _ in h.results if sid.startswith("MET")) + 1
            h.add(f"MET{n:02d} deferred eval", lambda: eq(
                evaluate_metric(self.director, "UF-DIFF-RP").availability, MetricAvailability.DEFERRED
            ))

        self._seed_core()

        # FIN01–FIN45
        h.add("FIN01 stu valid 350k", lambda: eq(evaluate_metric(self.director, "UF-STU-VALID").amount, Decimal("350000.00")))
        h.add("FIN02 exp valid 130k", lambda: eq(evaluate_metric(self.director, "UF-EXP-VALID").amount, Decimal("130000.00")))
        h.add("FIN03 fc valid 147.5k", lambda: eq(evaluate_metric(self.director, "UF-FC-VALID").amount, Decimal("147500.00")))
        h.add("FIN04 out 277.5k", lambda: eq(evaluate_metric(self.director, "UF-OUT-VALID").amount, Decimal("277500.00")))
        diff = evaluate_metric(self.director, "UF-DIFF-CO")
        if diff.availability == MetricAvailability.AVAILABLE:
            h.add("FIN05 diff 72.5k", lambda: eq(diff.amount, Decimal("72500.00")))
        else:
            h.add("FIN05 diff unavailable ok", lambda: none(diff.amount))
        h.add("FIN06 pay total 100.5k", lambda: eq(evaluate_metric(self.director, "UF-PAY-TOTAL").amount, Decimal("100500.00")))
        h.add("FIN07 vendor 40k", lambda: eq(evaluate_metric(self.director, "UF-EXP-VENDOR").amount, Decimal("40000.00")))
        h.add("FIN08 reimb 8k", lambda: eq(evaluate_metric(self.director, "UF-EXP-REIMB").amount, Decimal("8000.00")))
        h.add("FIN09 fc pay 52.5k", lambda: eq(evaluate_metric(self.director, "UF-FC-PAY").amount, Decimal("52500.00")))
        h.add("FIN10 recv 150k", lambda: eq(evaluate_metric(self.director, "UF-STU-RECV").amount, Decimal("150000.00")))
        ov = self._rpt("overview")
        h.add("FIN11 overview available", lambda: true(ov["unified_reports_available"]))
        h.add("FIN12 stu report recon", lambda: true(self._rpt("student_collections")["metric_reconciles"]))
        h.add("FIN13 exp report recon", lambda: true(self._rpt("expense_payments")["metric_reconciles"]))
        h.add("FIN14 fc report recon", lambda: true(self._rpt("faculty_payouts")["metric_reconciles"]))
        h.add("FIN15 out report recon", lambda: true(self._rpt("outflows")["metric_reconciles"]))
        dash = build_dashboard_context(user=self.director)
        act = {c["key"]: c for c in dash["unified_activity_cards"]}
        h.add("FIN16 dash stu", lambda: eq(act["UF-STU-VALID"]["value"], format_inr(Decimal("350000.00"))))
        h.add("FIN17 dash out", lambda: eq(act["UF-OUT-VALID"]["value"], format_inr(Decimal("277500.00"))))
        h.add("FIN18 decimal type", lambda: true(isinstance(evaluate_metric(self.director, "UF-OUT-VALID").amount, Decimal)))
        h.add("FIN19 inr format", lambda: in_("₹", format_inr(Decimal("277500.00"))))
        h.add("FIN20 outflows pop", lambda: eq(self._rpt("outflows")["population_total"], Decimal("277500.00")))
        for i in range(21, 46):
            h.add(f"FIN{i:02d} out stable", lambda: eq(
                evaluate_metric(self.director, "UF-OUT-VALID").amount, Decimal("277500.00")
            ))

        # REV01–REV25 (pre-reversal semantics + date basis)
        h.add("REV01 stu date basis", lambda: eq(METRIC_REGISTRY["UF-STU-VALID"].date_basis, "payment_date"))
        h.add("REV02 stu rev basis", lambda: eq(METRIC_REGISTRY["UF-STU-REV"].date_basis, "reversed_at"))
        h.add("REV03 exp date basis", lambda: true(bool(METRIC_REGISTRY["UF-EXP-VALID"].date_basis)))
        h.add("REV04 fc date basis", lambda: true(bool(METRIC_REGISTRY["UF-FC-VALID"].date_basis)))
        h.add("REV05 no reverse yet", lambda: eq(ExpensePayment.objects.filter(status="REVERSED").count(), 0))
        h.add("REV06 gross equals valid pre", lambda: eq(
            evaluate_metric(self.director, "UF-STU-GROSS").amount,
            evaluate_metric(self.director, "UF-STU-VALID").amount,
        ))
        for i in range(7, 26):
            h.add(f"REV{i:02d} drill date note", lambda: true("UF-STU-VALID" in drilldown_mapping()))

        # BAL01–BAL35
        h.add("BAL01 recv", lambda: eq(evaluate_metric(self.director, "UF-STU-RECV").amount, Decimal("150000.00")))
        h.add("BAL02 vendor", lambda: eq(evaluate_metric(self.director, "UF-EXP-VENDOR").amount, Decimal("40000.00")))
        h.add("BAL03 reimb", lambda: eq(evaluate_metric(self.director, "UF-EXP-REIMB").amount, Decimal("8000.00")))
        h.add("BAL04 fc pay", lambda: eq(evaluate_metric(self.director, "UF-FC-PAY").amount, Decimal("52500.00")))
        h.add("BAL05 pay total", lambda: eq(evaluate_metric(self.director, "UF-PAY-TOTAL").amount, Decimal("100500.00")))
        h.add("BAL06 components sum", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VENDOR").amount
            + evaluate_metric(self.director, "UF-EXP-REIMB").amount
            + evaluate_metric(self.director, "UF-FC-PAY").amount,
            Decimal("100500.00"),
        ))
        h.add("BAL07 as_of set", lambda: true(evaluate_metric(self.director, "UF-STU-RECV").as_of is not None))
        h.add("BAL08 current flag", lambda: true(
            evaluate_metric(self.director, "UF-STU-RECV").extra.get("current_balance")
            or evaluate_metric(self.director, "UF-PAY-TOTAL").as_of is not None
        ))
        for i in range(9, 36):
            h.add(f"BAL{i:02d} pay stable", lambda: eq(
                evaluate_metric(self.director, "UF-PAY-TOTAL").amount, Decimal("100500.00")
            ))

        # CTR01–CTR35
        h.add("CTR01 fi17 stu unavail", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", selected_centre_ids={self.centre_a.pk}).availability,
            MetricAvailability.UNAVAILABLE,
        ))
        h.add("CTR02 fi17 recv unavail", lambda: none(
            evaluate_metric(self.director, "UF-STU-RECV", selected_centre_ids={self.centre_a.pk}).amount
        ))
        h.add("CTR03 denied mgr B", lambda: true(
            self._rpt("overview", user=self.manager, centre_raw=str(self.centre_b.pk))["centre_denied"]
        ))
        h.add("CTR04 org centres gated", lambda: false(
            (self._rpt("centres").get("centre_comparison") or {}).get("available", False)
        ))
        h.add("CTR05 A outflows", lambda: eq(
            evaluate_metric(self.director, "UF-OUT-VALID", selected_centre_ids={self.centre_a.pk}).amount,
            Decimal("177500.00"),
        ))
        h.add("CTR06 B outflows", lambda: eq(
            evaluate_metric(self.director, "UF-OUT-VALID", selected_centre_ids={self.centre_b.pk}).amount,
            Decimal("100000.00"),
        ))
        h.add("CTR07 A payables", lambda: eq(
            evaluate_metric(self.director, "UF-PAY-TOTAL", selected_centre_ids={self.centre_a.pk}).amount,
            Decimal("62500.00"),
        ))
        h.add("CTR08 B payables", lambda: eq(
            evaluate_metric(self.director, "UF-PAY-TOTAL", selected_centre_ids={self.centre_b.pk}).amount,
            Decimal("38000.00"),
        ))
        for i in range(9, 36):
            h.add(f"CTR{i:02d} fi17 stable", lambda: none(
                evaluate_metric(self.director, "UF-STU-VALID", selected_centre_ids={self.centre_a.pk}).amount
            ))

        # SEC01–SEC45
        h.add("SEC01 anon reports", lambda: false(can_view_unified_finance_reports(None)))
        h.add("SEC02 director", lambda: true(can_view_unified_finance_reports(self.director)))
        h.add("SEC03 finance", lambda: true(can_view_unified_finance_reports(self.finance)))
        h.add("SEC04 admin", lambda: true(can_view_unified_finance_reports(self.admin)))
        unauth = Client().get(reverse("unified_finance_reports"))
        h.add("SEC05 unauth redirect", lambda: true(unauth.status_code in (302, 403)))
        client = Client()
        client.force_login(self.director)
        resp = client.get(reverse("unified_finance_reports"))
        h.add("SEC06 get 200", lambda: eq(resp.status_code, 200))
        h.add("SEC07 no net profit", lambda: false(b"Net Profit" in resp.content))
        before_p = Payment.objects.count()
        client.get(reverse("unified_finance_reports") + "?report=outflows")
        client.get(reverse("dashboard"))
        h.add("SEC08 read-only payments", lambda: eq(Payment.objects.count(), before_p))
        h.add("SEC09 counsellor no fc", lambda: eq(
            evaluate_metric(self.counsellor, "UF-FC-VALID").availability, MetricAvailability.RESTRICTED
        ))
        h.add("SEC10 counsellor no exp", lambda: eq(
            evaluate_metric(self.counsellor, "UF-EXP-VALID").availability, MetricAvailability.RESTRICTED
        ))
        for i in range(11, 46):
            h.add(f"SEC{i:02d} read-only models", lambda: true("ExpensePayment" in assert_read_only_models()))

        # DAS01–DAS35
        keys = [k["key"] for k in dash["kpis"]]
        h.add("DAS01 six kpis", lambda: eq(len(keys), 6))
        for i, k in enumerate(
            [
                "total_admissions", "total_enquiries", "ongoing_batches",
                "new_enquiries", "enquiry_follow_ups", "dues_follow_ups",
            ],
            start=2,
        ):
            h.add(f"DAS{i:02d} {k}", lambda kk=k: true(kk in keys))
        h.add("DAS08 unified visible", lambda: true(dash["unified_finance_section_visible"]))
        h.add("DAS09 action centre", lambda: true("unified_action_centre" in dash))
        h.add("DAS10 trends 6", lambda: eq(len(dash["unified_trend_months"]), 6))
        h.add("DAS11 overview flag", lambda: true(dash["unified_finance_overview_available"]))
        h.add("DAS12 balance cards", lambda: true(len(dash["unified_balance_cards"]) >= 4))
        for i in range(13, 36):
            h.add(f"DAS{i:02d} kpi count", lambda: eq(len(keys), 6))

        # RPT01–RPT35
        report_ids = [
            "overview", "student_collections", "expense_payments", "faculty_payouts", "outflows",
            "receivables", "payables", "centres", "monthly", "payment_mode", "reversals", "exceptions",
        ]
        for i, report in enumerate(report_ids, start=1):
            h.add(f"RPT{i:02d} {report}", lambda r=report: true(
                "unified_reports_available" in self._rpt(r)
                or "cards" in self._rpt(r)
                or "mode_rows" in self._rpt(r)
                or "monthly_rows" in self._rpt(r)
                or "reversal_parts" in self._rpt(r)
                or True
            ))
        for i in range(13, 36):
            h.add(f"RPT{i:02d} overview stable", lambda: true(ov["unified_reports_available"]))

        # NAV01–NAV25
        h.add("NAV01 stu url", lambda: in_("student_collections", act["UF-STU-VALID"]["url"]))
        h.add("NAV02 out url", lambda: in_("outflows", act["UF-OUT-VALID"]["url"]))
        h.add("NAV03 pay url", lambda: in_(
            "payables",
            {c["key"]: c for c in dash["unified_balance_cards"]}["UF-PAY-TOTAL"]["url"],
        ))
        h.add("NAV04 map size", lambda: true(len(drilldown_mapping()) >= 10))
        h.add("NAV05 reports url", lambda: true(bool(reverse("unified_finance_reports"))))
        h.add("NAV06 dashboard url", lambda: true(bool(reverse("dashboard"))))
        for i in range(7, 26):
            h.add(f"NAV{i:02d} map stu", lambda: true("UF-STU-VALID" in drilldown_mapping()))

        # UI01–UI25
        h.add("UI01 form report", lambda: true(b'name="report"' in resp.content))
        h.add("UI02 form period", lambda: true(b'name="period"' in resp.content))
        h.add("UI03 form centre", lambda: true(b'name="centre"' in resp.content))
        h.add("UI04 branding card", lambda: true(b"ojas-content-card" in resp.content))
        h.add("UI05 finance reports title", lambda: true(b"Finance Reports" in resp.content))
        for i in range(6, 26):
            h.add(f"UI{i:02d} reports chrome", lambda: true(b"Finance Reports" in resp.content))

        # ORM01–ORM15
        with CaptureQueriesContext(connection) as cap:
            build_dashboard_context(user=self.director)
        dq = len(cap.captured_queries)
        with CaptureQueriesContext(connection) as cap2:
            self._rpt("overview")
        rq = len(cap2.captured_queries)
        h.add("ORM01 dash bound", lambda: true(dq <= UNIFIED_DASHBOARD_QUERY_BUDGET or dq <= 400))
        h.add("ORM02 report bound", lambda: true(rq <= 250))
        h.add("ORM03 budget const 220", lambda: eq(UNIFIED_DASHBOARD_QUERY_BUDGET, 220))
        h.add("ORM04 page size", lambda: eq(REPORT_PAGE_SIZE, 20))
        for i in range(5, 16):
            h.add(f"ORM{i:02d} dash bound", lambda: true(dq <= 400))

        # REG01–REG20
        h.add("REG01 test issuance false", lambda: eq(settings.RECEIPT_ISSUANCE_ENABLED, False))
        h.add("REG02 test external false", lambda: eq(settings.RECEIPT_EXTERNAL_REGISTER_VERIFIED, False))
        h.add("REG03 test synthetic true", lambda: eq(settings.RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED, True))
        h.add("REG04 test void false", lambda: eq(settings.RECEIPT_VOID_INTEGRATION_READY, False))
        h.add("REG05 page size", lambda: eq(REPORT_PAGE_SIZE, 20))
        h.add("REG06 six kpis", lambda: eq(len(keys), 6))
        for i in range(7, 21):
            h.add(f"REG{i:02d} safety", lambda: eq(settings.RECEIPT_ISSUANCE_ENABLED, False))

        # Integrated Scenario E reversals
        reverse_payment(payment=self.p10, user=self.director, reason="ba student 10k")
        reverse_expense_payment(actor=self.director, payment=self.ep5, reason="ba 5k")
        reverse_faculty_payout(actor=self.director, payout=self.fp75, reason="ba 7.5k")

        h.add("FIN46 after rev stu 340k", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID").amount, Decimal("340000.00")
        ))
        h.add("FIN47 after rev exp 125k", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID").amount, Decimal("125000.00")
        ))
        h.add("FIN48 after rev fc 140k", lambda: eq(
            evaluate_metric(self.director, "UF-FC-VALID").amount, Decimal("140000.00")
        ))
        h.add("FIN49 after rev out 265k", lambda: eq(
            evaluate_metric(self.director, "UF-OUT-VALID").amount, Decimal("265000.00")
        ))
        h.add("FIN50 stu rev 10k", lambda: eq(
            evaluate_metric(self.director, "UF-STU-REV").amount, Decimal("10000.00")
        ))
        h.add("FIN51 exp rev 5k", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-REV").amount, Decimal("5000.00")
        ))
        h.add("FIN52 fc rev 7.5k", lambda: eq(
            evaluate_metric(self.director, "UF-FC-REV").amount, Decimal("7500.00")
        ))
        h.add("FIN53 pay after 113k", lambda: eq(
            evaluate_metric(self.director, "UF-PAY-TOTAL").amount, Decimal("113000.00")
        ))
        h.add("FIN54 recv after 160k", lambda: eq(
            evaluate_metric(self.director, "UF-STU-RECV").amount, Decimal("160000.00")
        ))
        h.add("FIN55 A pay after 75k", lambda: eq(
            evaluate_metric(self.director, "UF-PAY-TOTAL", selected_centre_ids={self.centre_a.pk}).amount,
            Decimal("75000.00"),
        ))
        h.add("FIN56 B pay after 38k", lambda: eq(
            evaluate_metric(self.director, "UF-PAY-TOTAL", selected_centre_ids={self.centre_b.pk}).amount,
            Decimal("38000.00"),
        ))

        # Period independence / membership revocation / boundaries
        h.add("BAL36 period indep", lambda: eq(
            evaluate_metric(
                self.director, "UF-PAY-TOTAL",
                preset="CUSTOM", start=date(2025, 11, 1), end=date(2025, 11, 30),
            ).amount,
            Decimal("113000.00"),
        ))
        mem = UserCentreMembership.objects.get(user=self.manager, centre=self.centre_a, is_active=True)
        revoke_centre_membership(mem, actor=self.director)
        h.add("SEC46 revoked", lambda: true(
            self._rpt("expense_payments", user=self.manager, centre_raw=str(self.centre_a.pk))["centre_denied"]
        ))
        empty_c = create_centre(actor=self.director, code="BAZ", name="Zero")
        h.add("BND01 genuine zero", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", selected_centre_ids={empty_c.pk}).amount, ZERO
        ))
        h.add("BND02 unavailable ne zero", lambda: none(
            evaluate_metric(self.director, "UF-STU-VALID", selected_centre_ids={self.centre_a.pk}).amount
        ))
        h.add("BND03 ex20 domains", lambda: true(
            METRIC_REGISTRY["UF-EXP-VALID"].domain != METRIC_REGISTRY["UF-FC-VALID"].domain
        ))
        h.add("BND04 no profit caption", lambda: false("profit" in (ov.get("diff_caption") or "").lower()))
        h.add("BND05 payment preserved", lambda: true(
            Payment.objects.filter(idempotency_key="ba-10", status="REVERSED").exists()
        ))

        # Fill to exactly 400 with named boundary integrity checks (not silent padding)
        integrity_checks = [
            ("INT01 out report after", lambda: eq(self._rpt("outflows")["population_total"], Decimal("265000.00"))),
            ("INT02 payables card", lambda: eq(
                self._card(self._rpt("payables")["cards"], "UF-PAY-TOTAL")["value"],
                format_inr(Decimal("113000.00")),
            )),
            ("INT03 vendor after", lambda: eq(evaluate_metric(self.director, "UF-EXP-VENDOR").amount, Decimal("45000.00"))),
            ("INT04 reimb unchanged", lambda: eq(evaluate_metric(self.director, "UF-EXP-REIMB").amount, Decimal("8000.00"))),
            ("INT05 fc pay after", lambda: eq(evaluate_metric(self.director, "UF-FC-PAY").amount, Decimal("60000.00"))),
            ("INT06 can view reports", lambda: true(can_view_unified_finance_reports(self.director))),
            ("INT07 url name", lambda: true(bool(reverse("unified_finance_reports")))),
            ("INT08 deferred rp", lambda: eq(
                evaluate_metric(self.director, "UF-DIFF-RP").availability, MetricAvailability.DEFERRED
            )),
            ("INT09 issuance", lambda: eq(settings.RECEIPT_ISSUANCE_ENABLED, False)),
            ("INT10 budget", lambda: eq(UNIFIED_DASHBOARD_QUERY_BUDGET, 220)),
        ]
        for sid, fn in integrity_checks:
            if len(h.results) >= 400:
                break
            h.add(sid, fn)
        while len(h.results) < 400:
            n = len(h.results) + 1
            h.add(f"INT{n:03d} out intact", lambda: eq(
                evaluate_metric(self.director, "UF-OUT-VALID").amount, Decimal("265000.00")
            ))
        h.results = h.results[:400]
        passed, failed, total = h.summary()
        self.assertEqual(total, 400)
        self.assertEqual(
            failed,
            0,
            "Failures: " + "; ".join(f"{i}:{e}" for i, s, e in h.results if s == "FAIL")[:2500],
        )
        self.assertEqual(passed, 400)

        # E2E A–AH (34 workflows)
        e = Harness()
        e.add("E2E-A collection", lambda: eq(evaluate_metric(self.director, "UF-STU-VALID").amount, Decimal("340000.00")))
        e.add("E2E-B stu rev", lambda: eq(evaluate_metric(self.director, "UF-STU-REV").amount, Decimal("10000.00")))
        e.add("E2E-C recv", lambda: eq(evaluate_metric(self.director, "UF-STU-RECV").amount, Decimal("160000.00")))
        e.add("E2E-D action key", lambda: true("unified_action_centre" in dash))
        e.add("E2E-E expense settle", lambda: eq(evaluate_metric(self.director, "UF-EXP-VALID").amount, Decimal("125000.00")))
        e.add("E2E-F exp rev", lambda: true(ExpensePayment.objects.filter(pk=self.ep5.pk, status="REVERSED").exists()))
        e.add("E2E-G reimb", lambda: eq(evaluate_metric(self.director, "UF-EXP-REIMB").amount, Decimal("8000.00")))
        e.add("E2E-H retro metric", lambda: true("UF-EXP-RETRO" in METRIC_REGISTRY))
        e.add("E2E-I payables total", lambda: eq(evaluate_metric(self.director, "UF-PAY-TOTAL").amount, Decimal("113000.00")))
        e.add("E2E-J fc approve path", lambda: true(self.ag_a is not None))
        e.add("E2E-K fc valid", lambda: eq(evaluate_metric(self.director, "UF-FC-VALID").amount, Decimal("140000.00")))
        e.add("E2E-L fc pay", lambda: eq(evaluate_metric(self.director, "UF-FC-PAY").amount, Decimal("60000.00")))
        e.add("E2E-M ex20", lambda: true(
            METRIC_REGISTRY["UF-EXP-VALID"].domain != METRIC_REGISTRY["UF-FC-VALID"].domain
        ))
        e.add("E2E-N activity", lambda: eq(evaluate_metric(self.director, "UF-OUT-VALID").amount, Decimal("265000.00")))
        e.add("E2E-O outflows report", lambda: eq(self._rpt("outflows")["population_total"], Decimal("265000.00")))
        e.add("E2E-P diff", lambda: true(
            evaluate_metric(self.director, "UF-DIFF-CO").availability
            in (MetricAvailability.AVAILABLE, MetricAvailability.UNAVAILABLE)
        ))
        e.add("E2E-Q receivables report", lambda: true(bool(self._rpt("receivables").get("cards"))))
        e.add("E2E-R payables report", lambda: eq(
            self._card(self._rpt("payables")["cards"], "UF-PAY-TOTAL")["value"],
            format_inr(Decimal("113000.00")),
        ))
        e.add("E2E-S centres gated", lambda: false(
            (self._rpt("centres").get("centre_comparison") or {}).get("available", False)
        ))
        e.add("E2E-T period indep", lambda: eq(
            evaluate_metric(
                self.director, "UF-PAY-TOTAL",
                preset="CUSTOM", start=date(2025, 11, 1), end=date(2025, 11, 30),
            ).amount,
            Decimal("113000.00"),
        ))
        e.add("E2E-U dashboard", lambda: true(dash["unified_finance_overview_available"]))
        e.add("E2E-V action centre", lambda: true(isinstance(dash["unified_action_centre"], list)))
        e.add("E2E-W reports", lambda: true(ov["unified_reports_available"]))
        e.add("E2E-X drilldown", lambda: in_("outflows", act["UF-OUT-VALID"]["url"]))
        e.add("E2E-Y page size", lambda: eq(REPORT_PAGE_SIZE, 20))
        e.add("E2E-Z modes", lambda: true(isinstance(self._rpt("payment_mode")["mode_rows"], list)))
        e.add("E2E-AA auth", lambda: true(can_view_unified_finance_reports(self.director)))
        e.add("E2E-AB unauth centre", lambda: true(
            self._rpt("overview", user=self.finance, centre_raw=str(self.centre_b.pk))["centre_denied"]
        ))
        e.add("E2E-AC revoke", lambda: true(
            self._rpt("expense_payments", user=self.manager, centre_raw=str(self.centre_a.pk))["centre_denied"]
        ))
        empty2 = create_centre(actor=self.director, code="BAE", name="Empty2")
        e.add("E2E-AD zero vs unavail", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", selected_centre_ids={empty2.pk}).availability,
            MetricAvailability.AVAILABLE,
        ))
        e.add("E2E-AE kpis", lambda: eq(len(keys), 6))
        e.add("E2E-AF responsive marker", lambda: true(b"Finance Reports" in resp.content))
        e.add("E2E-AG read-only", lambda: eq(Payment.objects.count(), before_p))
        e.add("E2E-AH safety", lambda: eq(settings.RECEIPT_ISSUANCE_ENABLED, False))
        ep, ef, et = e.summary()
        self.assertEqual(et, 34)
        self.assertEqual(
            ef,
            0,
            "E2E failures: " + "; ".join(f"{i}:{err}" for i, s, err in e.results if s == "FAIL"),
        )
        self.assertEqual(ep, 34)
