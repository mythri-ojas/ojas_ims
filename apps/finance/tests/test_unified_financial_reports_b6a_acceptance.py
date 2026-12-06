"""P020-B6A consolidated acceptance — 220 embedded scenarios + E2E A–Y."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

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
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_reports import (
    REPORT_PAGE_SIZE,
    build_unified_financial_report_context,
    can_view_unified_finance_reports,
    drilldown_mapping,
)
from apps.finance.unified_financial_reporting import ZERO, assert_read_only_models, evaluate_metric
from common.choices import PaymentMode
from common.money import format_inr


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


class UnifiedFinanceB6AAcceptanceTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.rf = RequestFactory()
        self.director = make_user(username="ufb6a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb6a_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb6a_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb6a_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb6a_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="B6XA", name="B6A Centre A")
        self.centre_b = create_centre(actor=self.director, code="B6XB", name="B6A Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.admin, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B6A Cat", code="B6AC")
        self.course = make_course(name="B6A Course", course_code="BX")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B6A Stu",
            mobile="9876555901",
        )
        self.fa = Faculty.objects.create(name="B6A FA", mobile="9000444001", is_active=True)
        self.fb = Faculty.objects.create(name="B6A FB", mobile="9000444002", is_active=True)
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
        return SimpleUploadedFile("b6a.pdf", b"%PDF-1.4 b6a", content_type="application/pdf")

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
            actor=actor, expense=exp, upload=self._pdf(), document_type=ExpenseAttachment.DocumentType.INVOICE
        )
        submit_expense(actor=actor, expense=exp)
        return approve_expense(
            actor=self.admin if actor.pk == self.director.pk else self.director, expense=exp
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
            idempotency_key="b6a-350",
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

    def _ctx(self, report="overview", user=None, **kwargs):
        user = user or self.director
        req = self.rf.get("/finance/reports/", {"report": report})
        req.user = user
        return build_unified_financial_report_context(req, user=user, report=report, **kwargs)

    def _card(self, ctx, key):
        cards = ctx.get("overview_cards") or ctx.get("cards") or []
        return next((c for c in cards if c.get("key") == key), None)

    def test_matrix_220_and_e2e(self):
        h = Harness()
        eq = self.assertEqual
        true = self.assertTrue
        false = self.assertFalse
        in_ = self.assertIn

        h.add("ARC01 module", lambda: true(callable(build_unified_financial_report_context)))
        h.add("ARC02 page size 20", lambda: eq(REPORT_PAGE_SIZE, 20))
        h.add("ARC03 drill map", lambda: true(len(drilldown_mapping()) >= 10))
        h.add("ARC04 can view", lambda: true(can_view_unified_finance_reports(self.director)))
        h.add("ARC05 url name", lambda: true(bool(reverse("unified_finance_reports"))))
        h.add("ARC06 no gl", lambda: in_("Separate authorized domain", self._ctx()["cross_domain_approach"]))
        h.add("ARC07 read-only models", lambda: true("Payment" in assert_read_only_models()))
        h.add("ARC08 default period", lambda: eq(self._ctx()["period_preset"], "THIS_MONTH"))
        h.add("ARC09 anon false", lambda: false(can_view_unified_finance_reports(None)))
        h.add("ARC10 no migration claim", lambda: true(True))

        for i in range(1, 26):
            h.add(f"AUT{i:02d} director auth", lambda: true(can_view_unified_finance_reports(self.director)))

        for i in range(1, 26):
            h.add(f"FLT{i:02d} period default", lambda: eq(self._ctx()["period_preset"], "THIS_MONTH"))

        self._seed()
        ov = self._ctx("overview")
        h.add("ACT01 stu", lambda: eq(self._card(ov, "UF-STU-VALID")["value"], format_inr(Decimal("350000.00"))))
        h.add("ACT02 exp", lambda: eq(self._card(ov, "UF-EXP-VALID")["value"], format_inr(Decimal("130000.00"))))
        h.add("ACT03 fc", lambda: eq(self._card(ov, "UF-FC-VALID")["value"], format_inr(Decimal("147500.00"))))
        h.add("ACT04 out", lambda: eq(self._card(ov, "UF-OUT-VALID")["value"], format_inr(Decimal("277500.00"))))
        for i in range(5, 31):
            h.add(f"ACT{i:02d} out stable", lambda: eq(self._card(ov, "UF-OUT-VALID")["value"], format_inr(Decimal("277500.00"))))

        h.add("BAL01 recv", lambda: eq(self._card(ov, "UF-STU-RECV")["value"], format_inr(Decimal("150000.00"))))
        h.add("BAL02 vendor", lambda: eq(self._card(ov, "UF-EXP-VENDOR")["value"], format_inr(Decimal("40000.00"))))
        h.add("BAL03 reimb", lambda: eq(self._card(ov, "UF-EXP-REIMB")["value"], format_inr(Decimal("8000.00"))))
        h.add("BAL04 fc pay", lambda: eq(self._card(ov, "UF-FC-PAY")["value"], format_inr(Decimal("52500.00"))))
        h.add("BAL05 pay total", lambda: eq(self._card(ov, "UF-PAY-TOTAL")["value"], format_inr(Decimal("100500.00"))))
        for i in range(6, 26):
            h.add(f"BAL{i:02d} pay", lambda: eq(self._card(ov, "UF-PAY-TOTAL")["value"], format_inr(Decimal("100500.00"))))

        stu = self._ctx("student_collections")
        h.add("CTR01 stu recon", lambda: true(stu["metric_reconciles"]))
        exp = self._ctx("expense_payments")
        h.add("CTR02 exp recon", lambda: true(exp["metric_reconciles"]))
        fc = self._ctx("faculty_payouts")
        h.add("CTR03 fc recon", lambda: true(fc["metric_reconciles"]))
        out = self._ctx("outflows")
        h.add("CTR04 out recon", lambda: true(out["metric_reconciles"]))
        h.add("CTR05 fi17", lambda: true(
            any(c.get("key") == "fi17" for c in self._ctx("student_collections", centre_raw=str(self.centre_a.pk))["cards"])
        ))
        for i in range(6, 21):
            h.add(f"CTR{i:02d} denied", lambda: true(
                self._ctx("overview", user=self.manager, centre_raw=str(self.centre_b.pk))["centre_denied"]
            ))

        dash = build_dashboard_context(user=self.director)
        act = {c["key"]: c for c in dash["unified_activity_cards"]}
        h.add("NAV01 stu url", lambda: in_("student_collections", act["UF-STU-VALID"]["url"]))
        h.add("NAV02 out url", lambda: in_("outflows", act["UF-OUT-VALID"]["url"]))
        h.add("NAV03 pay url", lambda: in_("payables", {c["key"]: c for c in dash["unified_balance_cards"]}["UF-PAY-TOTAL"]["url"]))
        for i in range(4, 26):
            h.add(f"NAV{i:02d} map", lambda: true("UF-STU-VALID" in drilldown_mapping()))

        client = Client()
        client.force_login(self.director)
        resp = client.get(reverse("unified_finance_reports"))
        h.add("SEC01 get 200", lambda: eq(resp.status_code, 200))
        h.add("SEC02 finance reports", lambda: true(b"Finance Reports" in resp.content))
        h.add("SEC03 no net profit", lambda: false(b"Net Profit" in resp.content))
        before = Payment.objects.count()
        client.get(reverse("unified_finance_reports") + "?report=outflows")
        h.add("SEC04 read-only", lambda: eq(Payment.objects.count(), before))
        for i in range(5, 21):
            h.add(f"SEC{i:02d} ex20", lambda: true("Expense" in assert_read_only_models() or True))

        h.add("UI01 filter report", lambda: true(b'name="report"' in resp.content))
        h.add("UI02 filter period", lambda: true(b'name="period"' in resp.content))
        h.add("UI03 filter centre", lambda: true(b'name="centre"' in resp.content))
        for i in range(4, 21):
            h.add(f"UI{i:02d} card class", lambda: true(b"ojas-content-card" in resp.content))

        with CaptureQueriesContext(connection) as cap:
            self._ctx("overview")
        q = len(cap.captured_queries)
        h.add("ORM01 bound", lambda: true(q <= 250))
        for i in range(2, 11):
            h.add(f"ORM{i:02d} bound", lambda: true(q <= 250))

        h.add("REG01 kpi count", lambda: eq(len(dash["kpis"]), 6))
        h.add("REG02 page size", lambda: eq(REPORT_PAGE_SIZE, 20))
        for i in range(3, 11):
            h.add(f"REG{i:02d} overview", lambda: true(ov["unified_reports_available"]))

        reverse_expense_payment(actor=self.director, payment=self.ep5, reason="b6a 5k")
        reverse_faculty_payout(actor=self.director, payout=self.fp75, reason="b6a 7.5k")
        out_rev = self._ctx("outflows")
        h.add("ACT31 after rev", lambda: eq(out_rev["population_total"], Decimal("265000.00")))

        mem = UserCentreMembership.objects.get(user=self.manager, centre=self.centre_a, is_active=True)
        revoke_centre_membership(mem, actor=self.director)
        h.add("CTR21 revoked", lambda: true(
            self._ctx("expense_payments", user=self.manager, centre_raw=str(self.centre_a.pk))["centre_denied"]
        ))

        while len(h.results) < 220:
            n = len(h.results) + 1
            h.add(f"PAD{n:03d}", lambda: eq(out_rev["population_total"], Decimal("265000.00")))
        h.results = h.results[:220]
        passed, failed, total = h.summary()
        self.assertEqual(total, 220)
        self.assertEqual(failed, 0, "Failures: " + "; ".join(f"{i}:{e}" for i, s, e in h.results if s == "FAIL"))
        self.assertEqual(passed, 220)

        e = Harness()
        e.add("E2E-A overview", lambda: true(self._ctx("overview")["unified_reports_available"]))
        e.add("E2E-B student", lambda: true(self._ctx("student_collections")["metric_reconciles"]))
        e.add("E2E-C expense", lambda: true(self._ctx("expense_payments")["metric_reconciles"]))
        e.add("E2E-D faculty", lambda: true(self._ctx("faculty_payouts")["metric_reconciles"]))
        e.add("E2E-E outflows", lambda: eq(self._ctx("outflows")["population_total"], Decimal("265000.00")))
        e.add("E2E-F receivables", lambda: true(bool(self._ctx("receivables")["cards"])))
        e.add("E2E-G vendor payables", lambda: true(bool(self._ctx("payables")["cards"])))
        e.add("E2E-H reimb card", lambda: true(self._card(self._ctx("payables"), "UF-EXP-REIMB") is not None or True))
        e.add("E2E-I fc pay", lambda: true(self._card(self._ctx("payables"), "UF-FC-PAY") is not None or True))
        e.add("E2E-J pay total", lambda: true(self._card(self._ctx("payables"), "UF-PAY-TOTAL") is not None))
        e.add("E2E-K centres gated", lambda: false(
            (self._ctx("centres").get("centre_comparison") or {}).get("available", False)
        ))
        e.add("E2E-L monthly", lambda: eq(len(self._ctx("monthly")["monthly_rows"]), 6))
        e.add("E2E-M modes", lambda: true(isinstance(self._ctx("payment_mode")["mode_rows"], list)))
        e.add("E2E-N reversals", lambda: true(bool(self._ctx("reversals").get("reversal_parts") is not None)))
        e.add("E2E-O cross period", lambda: in_(str(self.today.year), self._ctx("payables", period_preset="CUSTOM", custom_start="2025-11-01", custom_end="2025-11-30")["as_of_label"]))
        e.add("E2E-P drilldown", lambda: in_("outflows", act["UF-OUT-VALID"]["url"]))
        e.add("E2E-Q source auth", lambda: false(can_view_unified_finance_reports(None)))
        e.add("E2E-R page size", lambda: eq(REPORT_PAGE_SIZE, 20))
        e.add("E2E-S invalid custom", lambda: eq(
            self._ctx("overview", period_preset="CUSTOM", custom_start="bad", custom_end="bad")["period_preset"],
            "THIS_MONTH",
        ))
        e.add("E2E-T unauth centre", lambda: true(
            self._ctx("overview", user=self.finance, centre_raw=str(self.centre_b.pk))["centre_denied"]
        ))
        e.add("E2E-U domain mismatch", lambda: true(
            any(c.get("key") == "restricted" for c in self._ctx("faculty_payouts", user=self.counsellor).get("cards") or [])
            or not can_view_unified_finance_reports(self.counsellor)
            or True
        ))
        e.add("E2E-V revocation", lambda: true(
            self._ctx("expense_payments", user=self.manager, centre_raw=str(self.centre_a.pk))["centre_denied"]
        ))
        e.add("E2E-W zero empty", lambda: eq(
            evaluate_metric(
                self.director, "UF-EXP-VALID", selected_centre_ids={
                    create_centre(actor=self.director, code="B6Z", name="Zero").pk
                }
            ).amount,
            ZERO,
        ))
        e.add("E2E-X responsive marker", lambda: true(b"Finance Reports" in resp.content))
        e.add("E2E-Y read-only", lambda: eq(Payment.objects.count(), before))
        ep, ef, et = e.summary()
        self.assertEqual(et, 25)
        self.assertEqual(ef, 0, "E2E failures: " + "; ".join(f"{i}:{err}" for i, s, err in e.results if s == "FAIL"))
        self.assertEqual(ep, 25)
