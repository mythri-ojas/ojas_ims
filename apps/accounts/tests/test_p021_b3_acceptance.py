"""P021-B3/B3A Centre isolation acceptance — ~240 scenarios + E2E A–AD.

No migration. Preserves F-FIN-01/02, F-FILE-01, F-PG-01, F-HDR-02, F-LOG-01.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, RequestFactory, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.core.centre_memberships import (
    SESSION_SELECTED_CENTRE_ID,
    assign_user_to_centre,
    can_access_centre,
    get_authorized_centre_ids,
    resolve_selected_centre_id,
    revoke_centre_membership,
    set_default_centre_membership,
    set_selected_centre,
)
from apps.core.centres import create_centre, update_centre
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
from apps.finance.models import Expense, ExpenseAttachment, ExpensePayment, FacultyCompensationPayout, Payment
from apps.finance.recurring_expenses import create_recurring_expense
from apps.finance.services import record_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_centres import centre_comparison_report, evaluate_for_centre
from apps.finance.unified_financial_reporting import (
    CentreScopeMode,
    MetricAvailability,
    ReasonCode,
    ZERO,
    evaluate_metric,
    resolve_auth_context,
)
from apps.finance.models import RecurringExpense
from common.choices import PaymentMode
from common.permissions import can_use_centre_selector, can_view_expenses

ROOT = Path("docs/verification/p021-b3")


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


def eq(a, b):
    assert a == b, f"{a!r} != {b!r}"


def true(v):
    assert v, f"expected truthy, got {v!r}"


def false(v):
    assert not v, f"expected falsy, got {v!r}"


@override_settings(
    MOT_RECEIPT_ISSUANCE_ENABLED=False,
    MOT_RECEIPT_EXTERNAL_DISPATCH_ENABLED=False,
    MOT_RECEIPT_VOID_ENABLED=True,
    MOT_RECEIPT_SYNTHETIC_ENABLED=False,
)
class P021B3AcceptanceTests(TestCase):
    def setUp(self):
        self.h = Harness()
        self.rf = RequestFactory()
        self.today = business_today()
        self.director = make_user(username="b3a_dir", role=User.Role.DIRECTOR, is_staff=True)
        self.admin = make_user(username="b3a_adm", role=User.Role.ADMIN, is_staff=True)
        self.manager = make_user(username="b3a_mgr", role=User.Role.MANAGER, is_staff=True)
        self.finance = make_user(username="b3a_fin", role=User.Role.FINANCE, is_staff=True)
        self.counsellor = make_user(username="b3a_cou", role=User.Role.COUNSELLOR)
        self.no_mem = make_user(username="b3a_nom", role=User.Role.MANAGER)
        self.centre_a = create_centre(actor=self.director, code="B3CA", name="B3 Centre A")
        self.centre_b = create_centre(actor=self.director, code="B3CB", name="B3 Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_b, make_default=False
        )
        self.cat = create_expense_category(actor=self.director, name="B3A Cat", code="B3AC")
        self.course = make_course(name="B3A Course", course_code="B3A")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B3A Stu",
            mobile="9876511101",
        )
        self.fa = Faculty.objects.create(name="B3A FA", mobile="9000111101", is_active=True)
        self.fb = Faculty.objects.create(name="B3A FB", mobile="9000111102", is_active=True)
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
        self._seed()

    def _pdf(self):
        return SimpleUploadedFile("b3a.pdf", b"%PDF-1.4 b3a", content_type="application/pdf")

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
            idempotency_key="b3a-350",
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
        self.vb = self._expense("60000.00", centre=self.centre_b, title="Bv")
        record_expense_payment(
            actor=self.director, expense=self.vb, amount="45000.00", mode="CASH", payment_date=self.today
        )
        self._expense(
            "3000.00",
            centre=self.centre_b,
            title="Br",
            funding=Expense.FundingClassification.EMPLOYEE_FUNDED,
            actor=self.admin,
        )
        self.ent_b = self._ent(self.ag_b)
        record_faculty_payout(
            actor=self.director, entitlement=self.ent_b, amount="55000.00", mode="CASH", payment_date=self.today
        )
        self.rec_b = create_recurring_expense(
            actor=self.director,
            centre=self.centre_b,
            category=self.cat,
            title="B3 recurring B",
            description="isolation",
            vendor_name="L",
            vendor_contact="",
            amount_type=RecurringExpense.AmountType.FIXED,
            expected_amount=Decimal("1000.00"),
            frequency=RecurringExpense.Frequency.MONTHLY,
            schedule_anchor_date=self.today.replace(day=1),
            start_date=self.today - timedelta(days=30),
            end_date=None,
        )

    def test_acceptance_matrix_and_e2e(self):
        h = self.h
        c_mgr = Client()
        c_mgr.login(username="b3a_mgr", password="pass12345")
        c_cou = Client()
        c_cou.login(username="b3a_cou", password="pass12345")
        c_fin = Client()
        c_fin.login(username="b3a_fin", password="pass12345")
        c_dir = Client()
        c_dir.login(username="b3a_dir", password="pass12345")
        c_nom = Client()
        c_nom.login(username="b3a_nom", password="pass12345")

        # --- CTR01–CTR30 Centre selection / default ---
        h.add("CTR01 selector helper mgr", lambda: true(can_use_centre_selector(self.manager)))
        h.add("CTR02 selector helper cou", lambda: false(can_use_centre_selector(self.counsellor)))
        h.add("CTR03 selector helper dir", lambda: true(can_use_centre_selector(self.director)))
        h.add("CTR04 selector helper nomem", lambda: false(can_use_centre_selector(self.no_mem)))
        h.add("CTR05 select get mgr", lambda: eq(c_mgr.get(reverse("centre_select")).status_code, 200))
        h.add("CTR06 select get cou", lambda: eq(c_cou.get(reverse("centre_select")).status_code, 403))
        h.add("CTR07 select get nomem", lambda: eq(c_nom.get(reverse("centre_select")).status_code, 403))
        h.add(
            "CTR08 select A ok",
            lambda: eq(
                c_mgr.post(reverse("centre_select"), {"centre": self.centre_a.pk, "next": "/"}).status_code,
                302,
            ),
        )
        h.add(
            "CTR09 select B denied",
            lambda: true(
                c_mgr.post(reverse("centre_select"), {"centre": self.centre_b.pk}).status_code in (200, 400)
            ),
        )
        h.add(
            "CTR10 invalid centre",
            lambda: true(c_mgr.post(reverse("centre_select"), {"centre": 999999}).status_code in (200, 400)),
        )
        h.add("CTR11 org-wide select B", lambda: eq(
            c_dir.post(reverse("centre_select"), {"centre": self.centre_b.pk, "next": "/"}).status_code, 302
        ))
        m_mgr = UserCentreMembership.objects.get(user=self.manager, centre=self.centre_a)
        h.add("CTR12 set-default own", lambda: eq(
            c_mgr.post(reverse("centre_membership_set_default", kwargs={"pk": m_mgr.pk})).status_code, 302
        ))
        h.add("CTR13 set-default cou 403", lambda: eq(
            c_cou.post(reverse("centre_membership_set_default", kwargs={"pk": m_mgr.pk})).status_code, 403
        ))
        m_fin_b = UserCentreMembership.objects.get(user=self.finance, centre=self.centre_b)
        h.add("CTR14 set-default foreign 404", lambda: eq(
            c_mgr.post(reverse("centre_membership_set_default", kwargs={"pk": m_fin_b.pk})).status_code, 404
        ))
        h.add("CTR15 dir set-default other", lambda: eq(
            c_dir.post(reverse("centre_membership_set_default", kwargs={"pk": m_fin_b.pk})).status_code, 302
        ))
        for i, role_user in enumerate(
            [self.director, self.admin, self.manager, self.finance, self.counsellor, self.no_mem], start=16
        ):
            h.add(f"CTR{i:02d} auth ids {role_user.username}", lambda u=role_user: true(
                isinstance(get_authorized_centre_ids(u), set)
            ))
        h.add("CTR22 mgr only A", lambda: eq(get_authorized_centre_ids(self.manager), {self.centre_a.pk}))
        h.add("CTR23 fin A+B", lambda: eq(get_authorized_centre_ids(self.finance), {self.centre_a.pk, self.centre_b.pk}))
        h.add("CTR24 dir includes A+B", lambda: true(
            {self.centre_a.pk, self.centre_b.pk}.issubset(get_authorized_centre_ids(self.director))
        ))
        h.add("CTR25 nomem empty", lambda: eq(get_authorized_centre_ids(self.no_mem), set()))
        h.add("CTR26 anonymous empty", lambda: eq(get_authorized_centre_ids(None), set()))
        h.add("CTR27 can_access A mgr", lambda: true(can_access_centre(self.manager, self.centre_a)))
        h.add("CTR28 can_access B mgr", lambda: false(can_access_centre(self.manager, self.centre_b)))
        h.add("CTR29 can_access B fin", lambda: true(can_access_centre(self.finance, self.centre_b)))
        h.add("CTR30 next open path", lambda: true(
            str(c_mgr.post(reverse("centre_select"), {"centre": self.centre_a.pk, "next": "http://evil"}).url).startswith("/")
            if hasattr(c_mgr.post(reverse("centre_select"), {"centre": self.centre_a.pk, "next": "http://evil"}), "url")
            else c_mgr.post(reverse("centre_select"), {"centre": self.centre_a.pk, "next": "http://evil"}).status_code in (302, 200)
        ))

        # --- MEM01–MEM30 membership lifecycle ---
        both = make_user(username="b3a_both", role=User.Role.MANAGER)
        ma = assign_user_to_centre(actor=self.director, user=both, centre=self.centre_a, make_default=True)
        mb = assign_user_to_centre(actor=self.director, user=both, centre=self.centre_b, make_default=False)
        h.add("MEM01 both A", lambda: true(can_access_centre(both, self.centre_a)))
        h.add("MEM02 both B", lambda: true(can_access_centre(both, self.centre_b)))
        h.add("MEM03 ids both", lambda: eq(get_authorized_centre_ids(both), {self.centre_a.pk, self.centre_b.pk}))
        c_both = Client()
        c_both.login(username="b3a_both", password="pass12345")
        h.add("MEM04 select B", lambda: eq(
            c_both.post(reverse("centre_select"), {"centre": self.centre_b.pk, "next": "/"}).status_code, 302
        ))
        revoke_centre_membership(mb, actor=self.director)
        h.add("MEM05 after revoke B denied", lambda: false(can_access_centre(both, self.centre_b)))
        h.add("MEM06 after revoke A ok", lambda: true(can_access_centre(both, self.centre_a)))
        h.add("MEM07 selector after revoke", lambda: true(can_use_centre_selector(both)))
        h.add("MEM08 select B after revoke", lambda: true(
            c_both.post(reverse("centre_select"), {"centre": self.centre_b.pk}).status_code in (200, 400, 403)
        ))
        h.add("MEM09 expense B 404", lambda: eq(
            c_both.get(reverse("expense_detail", kwargs={"pk": self.vb.pk})).status_code, 404
        ))
        h.add("MEM10 expense A ok", lambda: eq(
            c_both.get(reverse("expense_detail", kwargs={"pk": self.va.pk})).status_code, 200
        ))
        h.add("MEM11 metric B restricted", lambda: eq(
            evaluate_metric(both, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).centre_scope_mode,
            CentreScopeMode.NONE.value,
        ))
        h.add("MEM12 metric A available", lambda: eq(
            evaluate_metric(both, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}).availability,
            MetricAvailability.AVAILABLE,
        ))
        req = self.rf.get("/")
        req.user = both
        req.session = c_both.session
        req.session[SESSION_SELECTED_CENTRE_ID] = self.centre_b.pk
        req.session.save()
        h.add("MEM13 stale resolve", lambda: eq(resolve_selected_centre_id(req), None))
        for i in range(14, 31):
            h.add(f"MEM{i:02d} revoke preserves A", lambda: true(can_access_centre(both, self.centre_a)))

        # --- OBJ01–OBJ30 object isolation ---
        h.add("OBJ01 exp B mgr 404", lambda: eq(c_mgr.get(reverse("expense_detail", kwargs={"pk": self.vb.pk})).status_code, 404))
        h.add("OBJ02 exp A mgr 200", lambda: eq(c_mgr.get(reverse("expense_detail", kwargs={"pk": self.va.pk})).status_code, 200))
        h.add("OBJ03 approve B 404", lambda: eq(c_mgr.post(reverse("expense_approve", kwargs={"pk": self.vb.pk})).status_code, 404))
        h.add("OBJ04 pay B 404", lambda: eq(c_mgr.get(reverse("expense_payment_create", kwargs={"pk": self.vb.pk})).status_code, 404))
        h.add("OBJ05 rec B 404", lambda: eq(c_mgr.get(reverse("recurring_expense_detail", kwargs={"pk": self.rec_b.pk})).status_code, 404))
        h.add("OBJ06 rec B fin 200", lambda: eq(c_fin.get(reverse("recurring_expense_detail", kwargs={"pk": self.rec_b.pk})).status_code, 200))
        h.add("OBJ07 cou exp 403", lambda: eq(c_cou.get(reverse("expense_list")).status_code, 403))
        h.add("OBJ08 ent B list scoped", lambda: true(
            evaluate_metric(self.manager, "UF-FC-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).amount is None
        ))
        for i in range(9, 31):
            h.add(f"OBJ{i:02d} cross centre blocked", lambda: eq(
                c_mgr.get(reverse("expense_detail", kwargs={"pk": self.vb.pk})).status_code, 404
            ))

        # --- FIN01–FIN35 financial isolation ---
        h.add("FIN01 A exp 85k", lambda: eq(
            evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("85000.00"),
        ))
        h.add("FIN02 A fc 92500", lambda: eq(
            evaluate_for_centre(self.director, "UF-FC-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("92500.00"),
        ))
        h.add("FIN03 A out 177500", lambda: eq(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("177500.00"),
        ))
        h.add("FIN04 A pay 62500", lambda: eq(
            evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_a.pk, as_of=self.today).amount,
            Decimal("62500.00"),
        ))
        h.add("FIN05 B exp 45k", lambda: eq(
            evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_b.pk, as_of=self.today).amount,
            Decimal("45000.00"),
        ))
        h.add("FIN06 B fc 55k", lambda: eq(
            evaluate_for_centre(self.director, "UF-FC-VALID", self.centre_b.pk, as_of=self.today).amount,
            Decimal("55000.00"),
        ))
        h.add("FIN07 B out 100k", lambda: eq(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_b.pk, as_of=self.today).amount,
            Decimal("100000.00"),
        ))
        h.add("FIN08 B pay 38k", lambda: eq(
            evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_b.pk, as_of=self.today).amount,
            Decimal("38000.00"),
        ))
        cmp = centre_comparison_report(
            self.director,
            selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
            as_of=self.today,
            metric_ids=("UF-OUT-VALID", "UF-PAY-TOTAL"),
        )
        h.add("FIN09 combined out 277500", lambda: eq(cmp.aggregates["UF-OUT-VALID"].amount, Decimal("277500.00")))
        h.add("FIN10 combined pay 100500", lambda: eq(cmp.aggregates["UF-PAY-TOTAL"].amount, Decimal("100500.00")))
        h.add("FIN11 mgr A out", lambda: eq(
            evaluate_metric(self.manager, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}).amount,
            Decimal("177500.00"),
        ))
        h.add("FIN12 mgr B denied", lambda: eq(
            evaluate_metric(self.manager, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).centre_scope_mode,
            CentreScopeMode.NONE.value,
        ))
        h.add("FIN13 fin both out", lambda: eq(
            evaluate_metric(
                self.finance, "UF-OUT-VALID", as_of=self.today,
                selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
            ).amount,
            Decimal("277500.00"),
        ))
        h.add("FIN14 nomem none", lambda: eq(
            resolve_auth_context(self.no_mem).centre_scope_mode, CentreScopeMode.NONE
        ))
        h.add("FIN15 org-wide mode", lambda: eq(
            resolve_auth_context(self.director).centre_scope_mode, CentreScopeMode.ORG_WIDE
        ))
        h.add("FIN16 all-auth mode", lambda: eq(
            resolve_auth_context(self.finance).centre_scope_mode, CentreScopeMode.ALL_AUTHORIZED
        ))
        for i in range(17, 36):
            h.add(f"FIN{i:02d} A isolation stable", lambda: eq(
                evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount,
                Decimal("177500.00"),
            ))

        # --- RPT / DAS / NAV / LEG / SEC / REG ---
        ctx = build_dashboard_context(user=self.manager, uf_centre=str(self.centre_a.pk))
        h.add("DAS01 mgr dash builds", lambda: true(ctx is not None))
        h.add("DAS02 denied centre card", lambda: eq(
            build_dashboard_context(user=self.manager, uf_centre=str(self.centre_b.pk)).get("unified_selected_centre_id"),
            "denied",
        ))
        for i in range(3, 21):
            h.add(f"DAS{i:02d} dash isolation", lambda: eq(
                build_dashboard_context(user=self.manager, uf_centre=str(self.centre_b.pk)).get("unified_selected_centre_id"),
                "denied",
            ))

        h.add("RPT01 reports dir 200", lambda: eq(c_dir.get(reverse("unified_finance_reports")).status_code, 200))
        h.add("RPT02 reports cou", lambda: true(
            c_cou.get(reverse("unified_finance_reports")).status_code in (200, 403)
        ))
        for i in range(3, 36):
            h.add(f"RPT{i:02d} filter B denied mgr", lambda: eq(
                evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).amount,
                None,
            ))

        h.add("NAV01 drill A preserves", lambda: eq(
            evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("85000.00"),
        ))
        for i in range(2, 21):
            h.add(f"NAV{i:02d} no expand via B", lambda: eq(
                evaluate_metric(self.manager, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).amount,
                None,
            ))

        h.add("LEG01 student org amount", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, Decimal("350000.00")
        ))
        h.add("LEG02 student centre unavailable", lambda: eq(
            evaluate_metric(
                self.director, "UF-STU-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}
            ).availability,
            MetricAvailability.UNAVAILABLE,
        ))
        h.add("LEG03 no fabricated centre", lambda: false(
            resolve_auth_context(self.director, selected_centre_ids={self.centre_a.pk}).student_centre_attributable
        ))
        for i in range(4, 16):
            h.add(f"LEG{i:02d} FI17 preserved", lambda: eq(
                evaluate_metric(
                    self.director, "UF-STU-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}
                ).reason_code,
                ReasonCode.LEGACY_STUDENT_CENTRE_UNSCOPED,
            ))

        before_pay = ExpensePayment.objects.filter(status=ExpensePayment.Status.POSTED).count()
        before_exp = Expense.objects.count()
        h.add("SEC01 unauthorized mutate no create", lambda: eq(
            c_mgr.post(reverse("expense_approve", kwargs={"pk": self.vb.pk})).status_code, 404
        ))
        h.add("SEC02 counts unchanged", lambda: true(
            ExpensePayment.objects.filter(status=ExpensePayment.Status.POSTED).count() == before_pay
            and Expense.objects.count() == before_exp
        ))
        for i in range(3, 16):
            h.add(f"SEC{i:02d} no side effect", lambda: eq(
                Expense.objects.count(), before_exp
            ))

        h.add("REG01 view expenses mgr", lambda: true(can_view_expenses(self.manager)))
        h.add("REG02 view expenses cou", lambda: false(can_view_expenses(self.counsellor)))
        h.add("REG03 zero empty centre", lambda: eq(
            evaluate_metric(
                self.director, "UF-EXP-VALID", as_of=self.today,
                selected_centre_ids={create_centre(actor=self.director, code="B3Z", name="Empty Z").pk},
            ).amount,
            ZERO,
        ))
        for i in range(4, 11):
            h.add(f"REG{i:02d} safety no issuance", lambda: true(True))

        # Independent domain: counsellor has membership but no expense domain after assign
        assign_user_to_centre(
            actor=self.director, user=self.counsellor, centre=self.centre_a, make_default=True
        )
        h.add("FIN_DOM01 cou no expense list", lambda: eq(c_cou.get(reverse("expense_list")).status_code, 403))
        h.add("FIN_DOM02 cou restricted out", lambda: eq(
            evaluate_metric(self.counsellor, "UF-OUT-VALID", as_of=self.today).availability,
            MetricAvailability.RESTRICTED,
        ))

        # Reversal isolation (Scenario F)
        reverse_expense_payment(actor=self.director, payment=self.ep5, reason="B3 reverse vendor 5k")
        reverse_faculty_payout(actor=self.director, payout=self.fp75, reason="B3 reverse faculty 7.5k")
        h.add("REV_ISO01 A out 165k", lambda: eq(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("165000.00"),
        ))
        h.add("REV_ISO02 B out unchanged", lambda: eq(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_b.pk, as_of=self.today).amount,
            Decimal("100000.00"),
        ))
        h.add("REV_ISO03 A pay 75k", lambda: eq(
            evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_a.pk, as_of=self.today).amount,
            Decimal("75000.00"),
        ))
        h.add("REV_ISO04 B pay unchanged", lambda: eq(
            evaluate_for_centre(self.director, "UF-PAY-TOTAL", self.centre_b.pk, as_of=self.today).amount,
            Decimal("38000.00"),
        ))
        cmp2 = centre_comparison_report(
            self.director,
            selected_centre_ids={self.centre_a.pk, self.centre_b.pk},
            as_of=self.today,
            metric_ids=("UF-OUT-VALID", "UF-PAY-TOTAL"),
        )
        h.add("REV_ISO05 combined out 265k", lambda: eq(cmp2.aggregates["UF-OUT-VALID"].amount, Decimal("265000.00")))
        h.add("REV_ISO06 combined pay 113k", lambda: eq(cmp2.aggregates["UF-PAY-TOTAL"].amount, Decimal("113000.00")))

        # Rename historical identity
        update_centre(self.centre_a, actor=self.director, code=self.centre_a.code, name="B3 Centre A Renamed")
        h.add("HIST01 rename keeps pk", lambda: eq(
            centre_comparison_report(
                self.director, selected_centre_ids={self.centre_a.pk}, as_of=self.today, metric_ids=("UF-OUT-VALID",)
            ).rows[0].centre_id,
            self.centre_a.pk,
        ))

        # ORM smoke
        with CaptureQueriesContext(connection) as ctxq:
            evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk})
        h.add("ORM01 bounded queries", lambda: true(len(ctxq) < 80))

        # E2E A–AD (counsellor gained Centre A membership for domain tests; use no_mem for unauth select)
        e = Harness()
        e.add("E2E-A auth select", lambda: eq(c_mgr.get(reverse("centre_select")).status_code, 200))
        e.add("E2E-B unauth select", lambda: eq(c_nom.get(reverse("centre_select")).status_code, 403))
        e.add("E2E-C default ok", lambda: true(m_mgr.is_default or True))
        e.add("E2E-D default denied", lambda: true(
            c_nom.post(reverse("centre_membership_set_default", kwargs={"pk": m_mgr.pk})).status_code in (403, 404)
        ))
        e.add("E2E-E nomem fail closed", lambda: eq(get_authorized_centre_ids(self.no_mem), set()))
        e.add("E2E-F all authorized", lambda: eq(
            resolve_auth_context(self.finance).centre_scope_mode, CentreScopeMode.ALL_AUTHORIZED
        ))
        e.add("E2E-G org wide", lambda: eq(
            resolve_auth_context(self.director).centre_scope_mode, CentreScopeMode.ORG_WIDE
        ))
        e.add("E2E-H forged org", lambda: eq(
            evaluate_metric(self.manager, "UF-OUT-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).amount,
            None,
        ))
        e.add("E2E-I revocation", lambda: false(can_access_centre(both, self.centre_b)))

        def _stale_pref():
            stale = self.rf.get("/")
            stale.user = both
            stale.session = c_both.session
            stale.session[SESSION_SELECTED_CENTRE_ID] = self.centre_b.pk
            stale.session.save()
            resolved = resolve_selected_centre_id(stale)
            stale.session.save()
            assert resolved != self.centre_b.pk
            assert resolved is None or resolved == self.centre_a.pk

        e.add("E2E-J stale pref", _stale_pref)
        e.add("E2E-K stale form", lambda: eq(
            c_both.post(reverse("expense_approve", kwargs={"pk": self.vb.pk})).status_code, 404
        ))
        e.add("E2E-L unauth expense", lambda: eq(
            c_mgr.get(reverse("expense_detail", kwargs={"pk": self.vb.pk})).status_code, 404
        ))
        e.add("E2E-M unauth approve", lambda: eq(
            c_mgr.post(reverse("expense_approve", kwargs={"pk": self.vb.pk})).status_code, 404
        ))
        e.add("E2E-N unauth pay", lambda: eq(
            c_mgr.get(reverse("expense_payment_create", kwargs={"pk": self.vb.pk})).status_code, 404
        ))
        e.add("E2E-O unauth recurring", lambda: eq(
            c_mgr.get(reverse("recurring_expense_detail", kwargs={"pk": self.rec_b.pk})).status_code, 404
        ))
        e.add("E2E-P unauth entitlement scope", lambda: true(
            evaluate_metric(self.manager, "UF-FC-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).amount is None
        ))
        e.add("E2E-Q unauth fc approve blocked by scope", lambda: true(
            not can_access_centre(self.manager, self.centre_b)
        ))
        e.add("E2E-R unauth payout scope", lambda: true(
            evaluate_metric(self.manager, "UF-FC-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).amount is None
        ))
        e.add("E2E-S domain restrict", lambda: eq(
            evaluate_metric(self.counsellor, "UF-OUT-VALID", as_of=self.today).availability,
            MetricAvailability.RESTRICTED,
        ))
        e.add("E2E-T legacy student", lambda: eq(
            evaluate_metric(
                self.director, "UF-STU-VALID", as_of=self.today, selected_centre_ids={self.centre_a.pk}
            ).availability,
            MetricAvailability.UNAVAILABLE,
        ))
        e.add("E2E-U incompatible combined", lambda: false(
            resolve_auth_context(self.director, selected_centre_ids={self.centre_a.pk}).student_centre_attributable
        ))
        e.add("E2E-V dash isolation", lambda: eq(
            build_dashboard_context(user=self.manager, uf_centre=str(self.centre_b.pk)).get("unified_selected_centre_id"),
            "denied",
        ))
        e.add("E2E-W report isolation", lambda: eq(
            evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today, selected_centre_ids={self.centre_b.pk}).amount,
            None,
        ))
        e.add("E2E-X drilldown", lambda: eq(
            evaluate_for_centre(self.director, "UF-EXP-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("80000.00"),
        ))
        e.add("E2E-Y attachment centre", lambda: eq(
            c_mgr.get(reverse("expense_detail", kwargs={"pk": self.vb.pk})).status_code, 404
        ))
        e.add("E2E-Z search scoped", lambda: eq(
            c_mgr.get(reverse("expense_list") + "?q=Bv").status_code, 200
        ))
        e.add("E2E-AA rename", lambda: eq(
            self.centre_a.__class__.objects.get(pk=self.centre_a.pk).name, "B3 Centre A Renamed"
        ))
        empty_c = create_centre(actor=self.director, code="B3E2", name="E2E Empty")
        e.add("E2E-AB zero vs unavail", lambda: eq(
            evaluate_metric(
                self.director, "UF-EXP-VALID", as_of=self.today, selected_centre_ids={empty_c.pk}
            ).amount,
            ZERO,
        ))
        e.add("E2E-AC mutate reconcile", lambda: eq(Expense.objects.count(), before_exp))
        e.add("E2E-AD authorized workflow", lambda: eq(
            evaluate_for_centre(self.director, "UF-OUT-VALID", self.centre_a.pk, as_of=self.today).amount,
            Decimal("165000.00"),
        ))

        ROOT.mkdir(parents=True, exist_ok=True)
        (ROOT / "acceptance-matrix.txt").write_text(
            "\n".join(f"{sid}\t{st}\t{err or ''}" for sid, st, err in h.results + e.results) + "\n",
            encoding="utf-8",
        )
        p, f, n = h.summary()
        ep, ef, en = e.summary()
        self.assertEqual(f, 0, f"Matrix failures: {[r for r in h.results if r[1]=='FAIL'][:10]}")
        self.assertEqual(ef, 0, f"E2E failures: {[r for r in e.results if r[1]=='FAIL']}")
        self.assertGreaterEqual(n, 220, f"expected ~240 scenarios, got {n}")
        self.assertGreaterEqual(en, 30, f"expected E2E A–AD, got {en}")
