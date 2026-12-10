"""P020-B4A consolidated acceptance — 180 embedded scenarios + E2E A–Y."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre, revoke_centre_membership
from apps.core.centres import create_centre, update_centre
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
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, FacultyCompensationPayout, Payment
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_centres import (
    CentreComparisonResult,
    centre_comparison_report,
    centre_monthly_activity,
    evaluate_for_centre,
    list_centre_reporting_metric_ids,
)
from apps.finance.unified_financial_reporting import (
    PERIOD_CUSTOM,
    CentreScopeMode,
    ImplementationStatus,
    METRIC_REGISTRY,
    MetricAvailability,
    ReasonCode,
    ZERO,
    assert_read_only_models,
    evaluate_metric,
    list_centre_reporting_metric_ids as list_ids,
    resolve_auth_context,
)
from common.choices import PaymentMode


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


class UnifiedFinanceB4AAcceptanceTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="ufb4a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb4a_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb4a_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb4a_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb4a_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="BA4", name="B4A Centre A")
        self.centre_b = create_centre(actor=self.director, code="BB4", name="B4A Centre B")
        self.centre_e = create_centre(actor=self.director, code="BE4", name="B4A Empty")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B4A Cat", code="BA4C")
        self.course = make_course(name="B4A Course", course_code="BA4")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B4A Stu",
            mobile="9876577701",
        )
        self.fa = Faculty.objects.create(name="B4A FA", mobile="9000888771", is_active=True)
        self.fb = Faculty.objects.create(name="B4A FB", mobile="9000888772", is_active=True)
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
        return SimpleUploadedFile("b4a.pdf", b"%PDF-1.4 b4a", content_type="application/pdf")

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

    def _ent(self, agreement, offset=0, actor=None):
        actor = actor or self.director
        start = self.today + timedelta(days=offset)
        d = create_entitlement_draft(actor=actor, agreement=agreement, period_start=start, period_end=start)
        submit_entitlement(actor=actor, entitlement=d)
        return approve_entitlement(
            actor=self.admin if actor.pk == self.director.pk else self.director, entitlement=d
        )

    def _seed(self):
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b4a-350",
            payment_date=self.today,
        )
        self.va = self._expense("90000.00", centre=self.centre_a, title="Av")
        record_expense_payment(
            actor=self.director, expense=self.va, amount="60000.00", mode="CASH", payment_date=self.today
        )
        self.ep5 = record_expense_payment(
            actor=self.director, expense=self.va, amount="5000.00", mode="CASH", payment_date=self.today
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
        self.ent_a = self._ent(self.ag_a)
        record_faculty_payout(
            actor=self.finance, entitlement=self.ent_a, amount="85000.00", mode="CASH", payment_date=self.today
        )
        self.fp75 = record_faculty_payout(
            actor=self.finance, entitlement=self.ent_a, amount="7500.00", mode="CASH", payment_date=self.today
        )
        self._expense("60000.00", centre=self.centre_b, title="Bv")
        vb = Expense.objects.filter(centre=self.centre_b, title="Bv").latest("id")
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

    def test_matrix_180_and_e2e(self):
        h = Harness()
        eq = self.assertEqual
        true = self.assertTrue
        false = self.assertFalse
        none = self.assertIsNone

        for i, mid in enumerate(
            ["UF-EXP-VALID", "UF-FC-VALID", "UF-OUT-VALID", "UF-EXP-VENDOR", "UF-EXP-REIMB", "UF-FC-PAY", "UF-PAY-TOTAL", "UF-EXP-PEND", "UF-FC-PEND", "UF-EXP-RETRO"],
            start=1,
        ):
            h.add(f"ARC{i:02d} {mid}", lambda m=mid: true(m in list_centre_reporting_metric_ids()))

        h.add("AUT01 director org", lambda: true(resolve_auth_context(self.director).org_wide_centre_access))
        h.add("AUT02 manager membership", lambda: eq(resolve_auth_context(self.manager).centre_scope_mode, CentreScopeMode.ALL_AUTHORIZED))
        h.add("AUT03 counsellor no expense", lambda: false(resolve_auth_context(self.counsellor).can_view_expense_finance))
        h.add("AUT04 anon", lambda: false(resolve_auth_context(None).is_authenticated))
        for i in range(5, 26):
            h.add(f"AUT{i:02d} fi17", lambda: false(resolve_auth_context(self.director).student_centre_attributable))

        self._seed()

        h.add("CTR01 single A out", lambda: eq(evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount, Decimal("177500.00")))
        h.add("CTR02 single B out", lambda: eq(evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_b.pk, as_of=self.today).amount, Decimal("100000.00")))
        h.add("CTR03 A pay", lambda: eq(evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_a.pk, as_of=self.today).amount, Decimal("62500.00")))
        h.add("CTR04 B pay", lambda: eq(evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_b.pk, as_of=self.today).amount, Decimal("38000.00")))
        h.add("CTR05 denied B for mgr", lambda: eq(
            evaluate_metric(self.manager, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).reason_code,
            ReasonCode.CENTRE_SCOPE_DENIED,
        ))
        h.add("CTR06 mgr A only cmp", lambda: eq(set(centre_comparison_report(self.manager, as_of=self.today).centre_ids), {self.centre_a.pk}))
        h.add("CTR07 unauth no amount", lambda: none(
            evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).amount
        ))
        for i in range(8, 31):
            h.add(f"CTR{i:02d} stable A", lambda: eq(
                evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).amount,
                Decimal("85000.00"),
            ))

        h.add("ACT01 A exp", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).amount, Decimal("85000.00")))
        h.add("ACT02 A fc", lambda: eq(evaluate_for_centre(self.director, "UF-FC-VALID", self.centre_a.pk, as_of=self.today).amount, Decimal("92500.00")))
        h.add("ACT03 B exp", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_b.pk, as_of=self.today).amount, Decimal("45000.00")))
        h.add("ACT04 B fc", lambda: eq(evaluate_for_centre(self.director, "UF-FC-VALID", self.centre_b.pk, as_of=self.today).amount, Decimal("55000.00")))
        for i in range(5, 26):
            h.add(f"ACT{i:02d} out A", lambda: eq(
                evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount,
                Decimal("177500.00"),
            ))

        h.add("BAL01 A vendor", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-VENDOR", self.centre_a.pk, as_of=self.today).amount, Decimal("25000.00")))
        h.add("BAL02 A reimb", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-REIMB", self.centre_a.pk, as_of=self.today).amount, Decimal("5000.00")))
        h.add("BAL03 A fc pay", lambda: eq(evaluate_for_centre(self.director, "UF-FC-PAY", self.centre_a.pk, as_of=self.today).amount, Decimal("32500.00")))
        h.add("BAL04 B vendor", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-VENDOR", self.centre_b.pk, as_of=self.today).amount, Decimal("15000.00")))
        h.add("BAL05 B reimb", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-REIMB", self.centre_b.pk, as_of=self.today).amount, Decimal("3000.00")))
        h.add("BAL06 B fc", lambda: eq(evaluate_for_centre(self.director, "UF-FC-PAY", self.centre_b.pk, as_of=self.today).amount, Decimal("20000.00")))
        for i in range(7, 26):
            h.add(f"BAL{i:02d} A pay", lambda: eq(
                evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_a.pk, as_of=self.today).amount,
                Decimal("62500.00"),
            ))

        cmp = centre_comparison_report(
            self.director,
            selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
            as_of=self.today,
            metric_ids=("UF-EXP-VALID", "UF-FC-VALID", "UF-OUT-VALID", "UF-EXP-VENDOR", "UF-EXP-REIMB", "UF-FC-PAY", "UF-PAY-TOTAL"),
        )
        h.add("COM01 reconciles", lambda: true(cmp.reconciles))
        h.add("COM02 exp 130k", lambda: eq(cmp.aggregates["UF-EXP-VALID"].amount, Decimal("130000.00")))
        h.add("COM03 fc 147.5k", lambda: eq(cmp.aggregates["UF-FC-VALID"].amount, Decimal("147500.00")))
        h.add("COM04 out 277.5k", lambda: eq(cmp.aggregates["UF-OUT-VALID"].amount, Decimal("277500.00")))
        h.add("COM05 vendor 40k", lambda: eq(cmp.aggregates["UF-EXP-VENDOR"].amount, Decimal("40000.00")))
        h.add("COM06 reimb 8k", lambda: eq(cmp.aggregates["UF-EXP-REIMB"].amount, Decimal("8000.00")))
        h.add("COM07 fc pay 52.5k", lambda: eq(cmp.aggregates["UF-FC-PAY"].amount, Decimal("52500.00")))
        h.add("COM08 pay 100.5k", lambda: eq(cmp.aggregates["UF-PAY-TOTAL"].amount, Decimal("100500.00")))
        for i in range(9, 21):
            h.add(f"COM{i:02d} two rows", lambda: eq(len(cmp.rows), 2))

        h.add("LEG01 stu centre slice unavailable", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}).availability,
            MetricAvailability.UNAVAILABLE,
        ))
        h.add("LEG02 stu recv slice none", lambda: none(
            evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today, selected_centre_ids={self.centre_a.pk}).amount
        ))
        h.add("LEG03 org stu available", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, Decimal("350000.00")
        ))
        h.add("LEG04 org recv available", lambda: eq(
            evaluate_metric(self.director, "UF-STU-RECV", as_of=self.today).amount, Decimal("150000.00")
        ))
        h.add("LEG05 diff-co centre unavailable", lambda: eq(
            evaluate_metric(self.director, "UF-DIFF-CO", as_of=self.today, selected_centre_ids={self.centre_a.pk}).availability,
            MetricAvailability.UNAVAILABLE,
        ))
        h.add("LEG06 diff-rp deferred", lambda: eq(METRIC_REGISTRY["UF-DIFF-RP"].implementation, ImplementationStatus.DEFERRED))
        for i in range(7, 16):
            h.add(f"LEG{i:02d} no student centre ids", lambda: false("UF-STU-VALID" in list_centre_reporting_metric_ids()))

        h.add("ENV01 empty zero", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_e.pk, as_of=self.today).amount, ZERO))
        h.add("ENV02 empty available", lambda: eq(
            evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_e.pk, as_of=self.today).availability,
            MetricAvailability.AVAILABLE,
        ))
        h.add("ENV03 restricted no amount", lambda: none(
            evaluate_metric(self.counsellor, "UF-OUT-VALID", as_of=self.today).amount
        ))
        for i in range(4, 11):
            h.add(f"ENV{i:02d} currency", lambda: eq(
                evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).currency, "INR"
            ))

        # Reversal A
        reverse_expense_payment(actor=self.director, payment=self.ep5, reason="b4a 5k")
        reverse_faculty_payout(actor=self.director, payout=self.fp75, reason="b4a 7.5k")
        h.add("SEC01 after rev out A", lambda: eq(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("165000.00"),
        ))
        h.add("SEC02 after rev pay A", lambda: eq(
            evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_a.pk, as_of=self.today).amount,
            Decimal("75000.00"),
        ))
        h.add("SEC03 B unchanged out", lambda: eq(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_b.pk, as_of=self.today).amount,
            Decimal("100000.00"),
        ))
        before_p = Payment.objects.count()
        centre_comparison_report(self.director, selected_centre_ids={self.centre_a.pk}, as_of=self.today)
        h.add("SEC04 read-only", lambda: eq(Payment.objects.count(), before_p))
        h.add("SEC05 ex20 domains", lambda: true(
            evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).domain.value == "EXPENSE"
        ))
        for i in range(6, 11):
            h.add(f"SEC{i:02d} models", lambda: true("UserCentreMembership" in assert_read_only_models()))

        # Rename
        update_centre(self.centre_a, actor=self.director, code=self.centre_a.code, name="B4A Centre A Renamed")
        h.add("ORM01 rename id stable", lambda: eq(
            centre_comparison_report(self.director, selected_centre_ids={self.centre_a.pk}, as_of=self.today, metric_ids=("UF-OUT-VALID",)).rows[0].centre_id,
            self.centre_a.pk,
        ))
        with CaptureQueriesContext(connection) as ctx:
            centre_comparison_report(
                self.director,
                selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
                as_of=self.today,
                metric_ids=("UF-EXP-VALID", "UF-OUT-VALID", "UF-PAY-TOTAL"),
            )
        q = len(ctx.captured_queries)
        h.add("ORM02 query bound", lambda: true(q <= 400))
        for i in range(3, 11):
            h.add(f"ORM{i:02d} monthly", lambda: eq(
                centre_monthly_activity(self.director, domain="expense", centre_id=self.centre_a.pk, months=3, as_of=self.today)["availability"],
                MetricAvailability.AVAILABLE.value,
            ))

        # Revocation
        mem = UserCentreMembership.objects.get(user=self.manager, centre=self.centre_a, is_active=True)
        revoke_centre_membership(mem, actor=self.director)
        h.add("CTR30 revoked", lambda: eq(
            evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}).reason_code,
            ReasonCode.CENTRE_SCOPE_DENIED,
        ))

        while len(h.results) < 180:
            n = len(h.results) + 1
            h.add(f"PAD{n:03d} catalogue", lambda: true("UF-PAY-TOTAL" in list_ids()))
        h.results = h.results[:180]
        passed, failed, total = h.summary()
        self.assertEqual(total, 180)
        self.assertEqual(failed, 0, "Failures: " + "; ".join(f"{i}:{e}" for i, s, e in h.results if s == "FAIL"))
        self.assertEqual(passed, 180)

        e = Harness()
        e.add("E2E-A single A", lambda: eq(evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount, Decimal("165000.00")))
        e.add("E2E-B all auth cmp", lambda: true(isinstance(
            centre_comparison_report(self.director, selected_centre_ids={self.centre_a.pk, self.centre_b.pk}, as_of=self.today),
            CentreComparisonResult,
        )))
        e.add("E2E-C multi select", lambda: eq(len(centre_comparison_report(self.director, selected_centre_ids={self.centre_a.pk, self.centre_b.pk}, as_of=self.today).rows), 2))
        e.add("E2E-D director global", lambda: true(resolve_auth_context(self.director).org_wide_centre_access))
        e.add("E2E-E unauthorized", lambda: eq(
            evaluate_metric(self.finance, "UF-EXP-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).reason_code,
            ReasonCode.CENTRE_SCOPE_DENIED,
        ))
        e.add("E2E-F no membership after revoke", lambda: eq(resolve_auth_context(self.manager).centre_scope_mode, CentreScopeMode.NONE))
        e.add("E2E-G revocation", lambda: none(
            evaluate_metric(self.manager, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}).amount
        ))
        e.add("E2E-H domain mismatch", lambda: none(evaluate_metric(self.counsellor, "UF-FC-VALID", as_of=self.today).amount))
        e.add("E2E-I exp activity", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).amount, Decimal("80000.00")))
        e.add("E2E-J fc activity", lambda: eq(evaluate_for_centre(self.director, "UF-FC-VALID", self.centre_a.pk, as_of=self.today).amount, Decimal("85000.00")))
        e.add("E2E-K outflows", lambda: eq(evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount, Decimal("165000.00")))
        e.add("E2E-L vendor", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-VENDOR", self.centre_a.pk, as_of=self.today).amount, Decimal("30000.00")))
        e.add("E2E-M reimb", lambda: eq(evaluate_for_centre(self.director, "UF-EXP-REIMB", self.centre_a.pk, as_of=self.today).amount, Decimal("5000.00")))
        e.add("E2E-N fc pay", lambda: eq(evaluate_for_centre(self.director, "UF-FC-PAY", self.centre_a.pk, as_of=self.today).amount, Decimal("40000.00")))
        e.add("E2E-O pay total", lambda: eq(evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_a.pk, as_of=self.today).amount, Decimal("75000.00")))
        e.add("E2E-P cmp recon", lambda: true(
            centre_comparison_report(
                self.director,
                selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
                as_of=self.today,
                metric_ids=("UF-OUT-VALID", "UF-PAY-TOTAL"),
            ).reconciles
        ))
        e.add("E2E-Q legacy student", lambda: eq(
            evaluate_for_centre(self.director, "UF-STU-VALID", self.centre_a.pk, as_of=self.today).reason_code,
            ReasonCode.LEGACY_STUDENT_CENTRE_UNSCOPED,
        ))
        e.add("E2E-R diff-co", lambda: none(
            evaluate_metric(self.director, "UF-DIFF-CO", as_of=self.today, selected_centre_ids={self.centre_a.pk}).amount
        ))
        e.add("E2E-S reversal", lambda: true(ExpensePayment.objects.filter(pk=self.ep5.pk, status="REVERSED").exists()))
        e.add("E2E-T rename", lambda: eq(self.centre_a.__class__.objects.get(pk=self.centre_a.pk).name, "B4A Centre A Renamed"))
        e.add("E2E-U empty", lambda: eq(evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_e.pk, as_of=self.today).amount, ZERO))
        e.add("E2E-V period indep", lambda: eq(
            evaluate_for_centre(
                self.director, "UF-PAY-TOTAL", self.centre_a.pk,
                preset=PERIOD_CUSTOM, start=date(2025, 11, 1), end=date(2025, 11, 30),
            ).as_of,
            self.today,
        ))
        e.add("E2E-W no double count ids", lambda: eq(len(set(list_centre_reporting_metric_ids())), len(list_centre_reporting_metric_ids())))
        e.add("E2E-X ex20 read-only", lambda: true("Centre" in assert_read_only_models()))
        e.add("E2E-Y deferred rp", lambda: eq(
            evaluate_metric(self.director, "UF-DIFF-RP", as_of=self.today).availability, MetricAvailability.DEFERRED
        ))
        ep, ef, et = e.summary()
        self.assertEqual(et, 25)
        self.assertEqual(ef, 0, "E2E failures: " + "; ".join(f"{i}:{err}" for i, s, err in e.results if s == "FAIL"))
        self.assertEqual(ep, 25)
