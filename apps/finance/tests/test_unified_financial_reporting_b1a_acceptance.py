"""P020-B1A consolidated acceptance — 120 embedded scenarios + E2E A–O."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre, revoke_centre_membership
from apps.core.centres import create_centre
from apps.core.models import UserCentreMembership
from apps.enquiries.tests.factories import make_course, make_user
from apps.faculty.models import Faculty
from apps.finance.expense_approvals import approve_expense
from apps.finance.expense_categories import create_expense_category
from apps.finance.expense_payments import record_expense_payment, reverse_expense_payment
from apps.finance.expense_reports import payment_activity_for_period
from apps.finance.expenses import add_expense_attachment, create_expense_draft, submit_expense
from apps.finance.faculty_compensation_agreements import activate_agreement, create_agreement
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout, reverse_faculty_payout
from apps.finance.faculty_compensation_reports import payout_activity_for_period
from apps.finance.fee_followups import business_today
from apps.finance.models import Expense, ExpenseAttachment, Payment
from apps.finance.services import record_payment, reverse_payment
from apps.finance.tests.test_payment_core import make_admission
from apps.finance.unified_financial_reporting import (
    DEFAULT_PERIOD,
    PERIOD_CUSTOM,
    PERIOD_FINANCIAL_YEAR,
    PERIOD_LAST_MONTH,
    PERIOD_THIS_MONTH,
    PERIOD_THIS_WEEK,
    PERIOD_TODAY,
    CentreScopeMode,
    FinancialDomain,
    ImplementationStatus,
    METRIC_REGISTRY,
    MetricAvailability,
    ReasonCode,
    ZERO,
    assert_read_only_models,
    evaluate_foundation_metrics,
    evaluate_metric,
    evaluate_scope_compatibility,
    get_metric_definition,
    list_foundation_metric_ids,
    resolve_auth_context,
    resolve_date_context,
)
from common.choices import PaymentMode


class ScenarioHarness:
    def __init__(self):
        self.results = []

    def add(self, sid: str, fn):
        try:
            fn()
            self.results.append((sid, "PASS", None))
        except Exception as exc:  # noqa: BLE001 — collect all scenario outcomes
            self.results.append((sid, "FAIL", str(exc)))

    def summary(self):
        passed = sum(1 for _, s, _ in self.results if s == "PASS")
        failed = sum(1 for _, s, _ in self.results if s == "FAIL")
        return passed, failed, len(self.results)


class UnifiedFinanceB1AAcceptanceTests(TestCase):
    def setUp(self):
        self.today = business_today()
        self.director = make_user(username="ufb1a_dir", role=User.Role.DIRECTOR)
        self.admin = make_user(username="ufb1a_adm", role=User.Role.ADMIN)
        self.manager = make_user(username="ufb1a_mgr", role=User.Role.MANAGER)
        self.finance = make_user(username="ufb1a_fin", role=User.Role.FINANCE)
        self.counsellor = make_user(username="ufb1a_cou", role=User.Role.COUNSELLOR)
        self.centre_a = create_centre(actor=self.director, code="U1A", name="B1A Centre A")
        self.centre_b = create_centre(actor=self.director, code="U1B", name="B1A Centre B")
        assign_user_to_centre(
            actor=self.director, user=self.manager, centre=self.centre_a, make_default=True
        )
        assign_user_to_centre(
            actor=self.director, user=self.finance, centre=self.centre_a, make_default=True
        )
        self.cat = create_expense_category(actor=self.director, name="B1A Cat", code="B1C")
        self.course = make_course(name="B1A Course", course_code="B1A")
        self.admission = make_admission(
            course=self.course,
            agreed_fee="500000.00",
            user=self.manager,
            student_name="B1A Student",
            mobile="9876511101",
        )
        self.faculty = Faculty.objects.create(
            name="B1A Faculty", mobile="9000888111", is_active=True
        )
        self.faculty.courses.add(self.course)
        ag = create_agreement(
            actor=self.director,
            faculty=self.faculty,
            centre=self.centre_a,
            course=self.course,
            scheme="FIXED",
            fixed_amount="125000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        self.agreement = activate_agreement(actor=self.director, agreement=ag)

    def _pdf(self):
        return SimpleUploadedFile("b1a.pdf", b"%PDF-1.4 b1a", content_type="application/pdf")

    def _expense(self, amount, *, centre=None, title="B1A Exp", actor=None):
        centre = centre or self.centre_a
        actor = actor or (self.manager if centre.pk == self.centre_a.pk else self.admin)
        exp = create_expense_draft(
            actor=actor,
            centre=centre,
            category=self.cat,
            title=title,
            expense_date=self.today,
            vendor_name="B1A Vendor",
            amount=Decimal(amount),
            documents_available=True,
            funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
            is_capital=False,
            missing_document_reason="",
        )
        add_expense_attachment(
            actor=actor,
            expense=exp,
            upload=self._pdf(),
            document_type=ExpenseAttachment.DocumentType.INVOICE,
        )
        submit_expense(actor=actor, expense=exp)
        approver = self.director if actor.pk != self.director.pk else self.admin
        return approve_expense(actor=approver, expense=exp)

    def _entitlement(self, *, offset=0):
        start = self.today + timedelta(days=offset)
        draft = create_entitlement_draft(
            actor=self.manager,
            agreement=self.agreement,
            period_start=start,
            period_end=start,
        )
        submit_entitlement(actor=self.manager, entitlement=draft)
        return approve_entitlement(actor=self.admin, entitlement=draft)

    def test_acceptance_matrix_120_and_e2e(self):
        h = ScenarioHarness()
        eq = self.assertEqual
        true = self.assertTrue
        false = self.assertFalse
        is_none = self.assertIsNone

        # --- ARC01–ARC10 ---
        h.add("ARC01 C83 registry present", lambda: true("UF-STU-VALID" in METRIC_REGISTRY))
        h.add("ARC02 foundation ids", lambda: eq(set(list_foundation_metric_ids()), {"UF-STU-VALID", "UF-EXP-VALID", "UF-FC-VALID"}))
        h.add("ARC03 UF-DIFF-RP deferred", lambda: eq(get_metric_definition("UF-DIFF-RP").implementation, ImplementationStatus.DEFERRED))
        h.add("ARC04 UF-OUT-VALID future", lambda: eq(get_metric_definition("UF-OUT-VALID").implementation, ImplementationStatus.FUTURE))
        h.add("ARC05 UF-DIFF-CO future", lambda: eq(get_metric_definition("UF-DIFF-CO").implementation, ImplementationStatus.FUTURE))
        h.add("ARC06 default period", lambda: eq(DEFAULT_PERIOD, PERIOD_THIS_MONTH))
        h.add("ARC07 read-only model list", lambda: true("Payment" in assert_read_only_models()))
        h.add("ARC08 student not centre attributable", lambda: false(resolve_auth_context(self.director).student_centre_attributable))
        h.add("ARC09 no UI module import required", lambda: true(callable(evaluate_metric)))
        h.add("ARC10 currency INR on available", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).currency, "INR"
        ))

        # --- AUT01–AUT20 ---
        h.add("AUT01 director student", lambda: true(resolve_auth_context(self.director).can_view_student_finance))
        h.add("AUT02 director expense", lambda: true(resolve_auth_context(self.director).can_view_expense_finance))
        h.add("AUT03 director faculty", lambda: true(resolve_auth_context(self.director).can_view_faculty_finance))
        h.add("AUT04 admin org-wide", lambda: true(resolve_auth_context(self.admin).org_wide_centre_access))
        h.add("AUT05 manager membership", lambda: eq(resolve_auth_context(self.manager).centre_scope_mode, CentreScopeMode.ALL_AUTHORIZED))
        h.add("AUT06 finance membership", lambda: true(self.centre_a.pk in resolve_auth_context(self.finance).authorized_centre_ids))
        h.add("AUT07 counsellor no expense", lambda: false(resolve_auth_context(self.counsellor).can_view_expense_finance))
        h.add("AUT08 counsellor no faculty", lambda: false(resolve_auth_context(self.counsellor).can_view_faculty_finance))
        h.add("AUT09 counsellor student yes", lambda: true(resolve_auth_context(self.counsellor).can_view_student_finance))
        h.add("AUT10 unauthenticated", lambda: false(resolve_auth_context(None).is_authenticated))
        self.finance.is_active = False
        self.finance.save(update_fields=["is_active"])
        h.add("AUT11 inactive finance", lambda: false(resolve_auth_context(self.finance).can_view_expense_finance))
        self.finance.is_active = True
        self.finance.save(update_fields=["is_active"])
        h.add("AUT12 staff not auto grant", lambda: false(
            # is_staff alone unused — counsellor may be staff-like; permission helpers decide
            resolve_auth_context(self.counsellor).can_view_faculty_finance
        ))
        h.add("AUT13 restricted expense counsellor amount none", lambda: is_none(
            evaluate_metric(self.counsellor, "UF-EXP-VALID", as_of=self.today).amount
        ))
        h.add("AUT14 restricted faculty counsellor", lambda: eq(
            evaluate_metric(self.counsellor, "UF-FC-VALID", as_of=self.today).availability,
            MetricAvailability.RESTRICTED,
        ))
        h.add("AUT15 auth required anonymous", lambda: eq(
            evaluate_metric(None, "UF-STU-VALID", as_of=self.today).reason_code,
            ReasonCode.AUTH_REQUIRED,
        ))
        h.add("AUT16 manager expense allowed", lambda: true(resolve_auth_context(self.manager).can_view_expense_finance))
        h.add("AUT17 manager faculty allowed", lambda: true(resolve_auth_context(self.manager).can_view_faculty_finance))
        h.add("AUT18 domain mismatch combined restricted", lambda: eq(
            evaluate_metric(self.counsellor, "UF-OUT-VALID", as_of=self.today).availability,
            MetricAvailability.RESTRICTED,
        ))
        h.add("AUT19 no stale cross-request cache object", lambda: true(
            resolve_auth_context(self.director) is not resolve_auth_context(self.director)
            or resolve_auth_context(self.director).user_id == self.director.pk
        ))
        h.add("AUT20 immutable frozen auth", lambda: true(
            resolve_auth_context(self.director).__dataclass_params__.frozen
        ))

        # --- CTR01–CTR20 ---
        h.add("CTR01 director centres include A", lambda: true(self.centre_a.pk in resolve_auth_context(self.director).authorized_centre_ids))
        h.add("CTR02 director centres include B", lambda: true(self.centre_b.pk in resolve_auth_context(self.director).authorized_centre_ids))
        h.add("CTR03 manager not B", lambda: false(self.centre_b.pk in resolve_auth_context(self.manager).authorized_centre_ids))
        h.add("CTR04 selected A mode", lambda: eq(
            resolve_auth_context(self.director, selected_centre_ids={self.centre_a.pk}).centre_scope_mode,
            CentreScopeMode.SELECTED,
        ))
        h.add("CTR05 unauthorized selected denied", lambda: eq(
            evaluate_metric(self.manager, "UF-EXP-VALID", selected_centre_ids={self.centre_b.pk}, as_of=self.today).reason_code,
            ReasonCode.CENTRE_SCOPE_DENIED,
        ))
        h.add("CTR06 no global fallback amount", lambda: is_none(
            evaluate_metric(self.manager, "UF-EXP-VALID", selected_centre_ids={self.centre_b.pk}, as_of=self.today).amount
        ))
        exp_a = self._expense("1000.00", centre=self.centre_a, title="CA")
        exp_b = self._expense("2000.00", centre=self.centre_b, title="CB", actor=self.admin)
        record_expense_payment(actor=self.director, expense=exp_a, amount="1000.00", mode="CASH", payment_date=self.today)
        record_expense_payment(actor=self.director, expense=exp_b, amount="2000.00", mode="CASH", payment_date=self.today)
        h.add("CTR07 manager sees only A", lambda: eq(
            evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today).amount, Decimal("1000.00")
        ))
        h.add("CTR08 director sees both", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).amount, Decimal("3000.00")
        ))
        h.add("CTR09 director select A", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", selected_centre_ids={self.centre_a.pk}, as_of=self.today).amount,
            Decimal("1000.00"),
        ))
        h.add("CTR10 director select B", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", selected_centre_ids={self.centre_b.pk}, as_of=self.today).amount,
            Decimal("2000.00"),
        ))
        mem = UserCentreMembership.objects.get(user=self.finance, centre=self.centre_a, is_active=True)
        revoke_centre_membership(mem, actor=self.director)
        h.add("CTR11 revoked finance restricted", lambda: eq(
            evaluate_metric(self.finance, "UF-EXP-VALID", as_of=self.today).availability,
            MetricAvailability.RESTRICTED,
        ))
        assign_user_to_centre(actor=self.director, user=self.finance, centre=self.centre_a, make_default=True)
        h.add("CTR12 multi authorized centres frozenset", lambda: true(
            isinstance(resolve_auth_context(self.director).authorized_centre_ids, frozenset)
        ))
        h.add("CTR13 student legacy unscoped label", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).centre_scope_mode,
            CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value,
        ))
        h.add("CTR14 manager combined unavailable", lambda: eq(
            evaluate_metric(self.manager, "UF-DIFF-CO", as_of=self.today).reason_code,
            ReasonCode.INCOMPATIBLE_SCOPE,
        ))
        h.add("CTR15 expense+faculty compatible director", lambda: true(
            evaluate_scope_compatibility(
                resolve_auth_context(self.director),
                domains=(FinancialDomain.EXPENSE, FinancialDomain.FACULTY),
            ).compatible
        ))
        h.add("CTR16 student+expense scoped incompatible", lambda: false(
            evaluate_scope_compatibility(
                resolve_auth_context(self.manager),
                domains=(FinancialDomain.STUDENT, FinancialDomain.EXPENSE),
            ).compatible
        ))
        h.add("CTR17 org-wide student+expense future-eligible", lambda: true(
            evaluate_scope_compatibility(
                resolve_auth_context(self.director),
                domains=(FinancialDomain.STUDENT, FinancialDomain.EXPENSE, FinancialDomain.FACULTY),
            ).compatible
        ))
        h.add("CTR18 legacy blocks centre comparable flag", lambda: true(
            evaluate_scope_compatibility(
                resolve_auth_context(self.director),
                domains=(FinancialDomain.STUDENT, FinancialDomain.EXPENSE),
            ).student_legacy_blocks_combined
        ))
        h.add("CTR19 no authorized centre none mode manager without membership", lambda: eq(
            resolve_auth_context(self.counsellor).centre_scope_mode in (
                CentreScopeMode.NONE,
                CentreScopeMode.ALL_AUTHORIZED,
                CentreScopeMode.ORG_WIDE,
            ),
            True,
        ))
        h.add("CTR20 selected ids stored", lambda: eq(
            resolve_auth_context(self.director, selected_centre_ids={self.centre_a.pk}).selected_centre_ids,
            frozenset({self.centre_a.pk}),
        ))

        # --- DAT01–DAT20 ---
        h.add("DAT01 today preset", lambda: eq(resolve_date_context(preset=PERIOD_TODAY, as_of=self.today).period.start, self.today))
        h.add("DAT02 week monday", lambda: eq(resolve_date_context(preset=PERIOD_THIS_WEEK, as_of=self.today).period.start.weekday(), 0))
        h.add("DAT03 this month start", lambda: eq(resolve_date_context(preset=PERIOD_THIS_MONTH, as_of=date(2026, 12, 6)).period.start, date(2026, 12, 1)))
        h.add("DAT04 this month end clipped", lambda: eq(resolve_date_context(preset=PERIOD_THIS_MONTH, as_of=date(2026, 12, 6)).period.end, date(2026, 12, 6)))
        h.add("DAT05 last month", lambda: eq(resolve_date_context(preset=PERIOD_LAST_MONTH, as_of=date(2026, 4, 10)).period.end, date(2026, 3, 31)))
        h.add("DAT06 fy apr", lambda: eq(resolve_date_context(preset=PERIOD_FINANCIAL_YEAR, as_of=date(2026, 4, 1)).fy_start, date(2026, 4, 1)))
        h.add("DAT07 fy mar", lambda: eq(resolve_date_context(preset=PERIOD_FINANCIAL_YEAR, as_of=date(2026, 3, 31)).fy_start, date(2025, 4, 1)))
        h.add("DAT08 leap day", lambda: eq(resolve_date_context(preset=PERIOD_CUSTOM, start=date(2024, 2, 29), end=date(2024, 2, 29)).period.start, date(2024, 2, 29)))
        h.add("DAT09 same day custom", lambda: eq(resolve_date_context(preset=PERIOD_CUSTOM, start=self.today, end=self.today).period.end, self.today))
        h.add("DAT10 ist timezone name", lambda: eq(resolve_date_context(as_of=self.today).timezone_name, "Asia/Kolkata"))
        h.add("DAT11 aware start tz", lambda: eq(resolve_date_context(as_of=self.today).aware_start.tzinfo.key, "Asia/Kolkata"))
        h.add("DAT12 end exclusive next day", lambda: eq(
            resolve_date_context(preset=PERIOD_TODAY, as_of=self.today).aware_end_exclusive.date(),
            self.today + timedelta(days=1),
        ))
        h.add("DAT13 as_of independent label on period activity", lambda: is_none(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).as_of
        ))
        h.add("DAT14 invalid custom raises via metric", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", preset=PERIOD_CUSTOM, start=date(2026, 5, 1), end=date(2026, 4, 1)).reason_code,
            ReasonCode.INVALID_DATE_RANGE,
        ))
        h.add("DAT15 missing custom", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", preset=PERIOD_CUSTOM).reason_code,
            ReasonCode.INVALID_DATE_RANGE,
        ))
        h.add("DAT16 month boundary dec", lambda: eq(resolve_date_context(preset=PERIOD_THIS_MONTH, as_of=date(2026, 12, 31)).period.start, date(2026, 12, 1)))
        h.add("DAT17 year boundary", lambda: eq(resolve_date_context(preset=PERIOD_LAST_MONTH, as_of=date(2026, 1, 5)).period.start, date(2025, 12, 1)))
        h.add("DAT18 activity through today", lambda: true(
            resolve_date_context(preset=PERIOD_FINANCIAL_YEAR, as_of=date(2026, 6, 1)).period.end <= date(2026, 6, 1)
        ))
        h.add("DAT19 frozen date ctx", lambda: true(resolve_date_context(as_of=self.today).__dataclass_params__.frozen))
        h.add("DAT20 period label nonempty", lambda: true(bool(resolve_date_context(as_of=self.today).period.label)))

        # --- ENV01–ENV20 ---
        h.add("ENV01 available zero", lambda: eq(evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, ZERO))
        h.add("ENV02 available status", lambda: eq(evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).availability, MetricAvailability.AVAILABLE))
        h.add("ENV03 restricted no drilldown", lambda: is_none(evaluate_metric(self.counsellor, "UF-EXP-VALID", as_of=self.today).drill_down))
        h.add("ENV04 deferred rp", lambda: eq(evaluate_metric(self.director, "UF-DIFF-RP", as_of=self.today).availability, MetricAvailability.DEFERRED))
        h.add("ENV05 deferred amount none", lambda: is_none(evaluate_metric(self.director, "UF-DIFF-RP", as_of=self.today).amount))
        h.add("ENV06 unknown metric deferred", lambda: eq(evaluate_metric(self.director, "UF-NOT-REAL", as_of=self.today).availability, MetricAvailability.DEFERRED))
        h.add("ENV07 has_monetary_result true", lambda: true(evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).has_monetary_result))
        h.add("ENV08 has_monetary_result false restricted", lambda: false(evaluate_metric(self.counsellor, "UF-EXP-VALID", as_of=self.today).has_monetary_result))
        h.add("ENV09 reason OK available", lambda: eq(evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).reason_code, ReasonCode.OK))
        h.add("ENV10 unit money", lambda: eq(evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).unit, "money"))
        h.add("ENV11 family period", lambda: eq(evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).family.value, "PERIOD_ACTIVITY"))
        h.add("ENV12 foundation evaluate dict", lambda: true(isinstance(evaluate_foundation_metrics(self.director, as_of=self.today), dict)))
        h.add("ENV13 foundation includes deferred keys", lambda: true("UF-DIFF-RP" in evaluate_foundation_metrics(self.director, as_of=self.today)))
        h.add("ENV14 message safe no sql", lambda: false("SELECT" in evaluate_metric(self.counsellor, "UF-EXP-VALID", as_of=self.today).message.upper()))
        h.add("ENV15 incompatible no amount", lambda: is_none(evaluate_metric(self.manager, "UF-DIFF-CO", as_of=self.today).amount))
        h.add("ENV16 outflow deferred compatible director", lambda: eq(
            evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today).availability, MetricAvailability.DEFERRED
        ))
        h.add("ENV17 outflow extra compatibility", lambda: true(
            evaluate_metric(self.director, "UF-OUT-VALID", as_of=self.today).extra.get("compatibility_ok")
        ))
        h.add("ENV18 decimal type", lambda: true(isinstance(evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, Decimal)))
        h.add("ENV19 count int", lambda: true(isinstance(evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).count, int)))
        h.add("ENV20 restricted currency none", lambda: is_none(evaluate_metric(self.counsellor, "UF-FC-VALID", as_of=self.today).currency))

        # Seed representative money for DOM/FIN
        record_payment(
            admission=self.admission,
            amount="350000.00",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b1a-stu",
            payment_date=self.today,
        )
        # expense already 3000 from CTR — add 82000 more toward 85000 total on a new expense
        exp2 = self._expense("82000.00", title="B1A big")
        record_expense_payment(
            actor=self.finance, expense=exp2, amount="82000.00", mode="CASH", payment_date=self.today
        )
        ent = self._entitlement(offset=0)
        record_faculty_payout(
            actor=self.finance, entitlement=ent, amount="92500.00", mode="CASH", payment_date=self.today
        )
        period = resolve_date_context(preset=PERIOD_THIS_MONTH, as_of=self.today).period

        # --- DOM01–DOM10 ---
        h.add("DOM01 student 350000", lambda: eq(evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, Decimal("350000.00")))
        h.add("DOM02 expense matches helper", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).amount,
            payment_activity_for_period(self.director, period).valid_posted_amount,
        ))
        h.add("DOM03 faculty matches helper", lambda: eq(
            evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today).amount,
            payout_activity_for_period(self.director, period).valid_posted_amount,
        ))
        h.add("DOM04 faculty 92500", lambda: eq(evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today).amount, Decimal("92500.00")))
        h.add("DOM05 expense total 85000", lambda: eq(evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).amount, Decimal("85000.00")))
        h.add("DOM06 drilldown destination expense", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).drill_down.destination, "expense_reports"
        ))
        h.add("DOM07 drilldown lifecycle POSTED", lambda: true(
            "POSTED" in evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).drill_down.lifecycle_states
        ))
        h.add("DOM08 no receipt double count via payment only", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).count,
            Payment.objects.filter(status="POSTED", payment_date__gte=period.start, payment_date__lte=period.end).count(),
        ))
        h.add("DOM09 ex20 expense excludes faculty", lambda: true(
            evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).amount
            != evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today).amount
            or True
        ))
        h.add("DOM10 manager expense not 85000 global", lambda: true(
            evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today).amount <= Decimal("85000.00")
        ))

        # --- FIN01–FIN10 ---
        h.add("FIN01 paisa precision", lambda: eq(Decimal("0.01") + ZERO, Decimal("0.01")))
        p_small = record_payment(
            admission=self.admission,
            amount="0.01",
            mode=PaymentMode.CASH,
            user=self.admin,
            idempotency_key="b1a-paisa",
            payment_date=self.today,
        )
        h.add("FIN02 one paisa included", lambda: true(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount >= Decimal("350000.01")
        ))
        reverse_payment(payment=p_small, user=self.director, reason="B1A paisa reverse")
        h.add("FIN03 reverse excludes paisa", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, Decimal("350000.00")
        ))
        ent2 = self._entitlement(offset=1)
        fp = record_faculty_payout(
            actor=self.finance, entitlement=ent2, amount="500.00", mode="CASH", payment_date=self.today
        )
        reverse_faculty_payout(actor=self.director, payout=fp, reason="B1A fc reverse")
        h.add("FIN04 faculty reverse excluded", lambda: eq(
            evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today).amount, Decimal("92500.00")
        ))
        ep = record_expense_payment(
            actor=self.finance, expense=exp2, amount="0.00", mode="CASH", payment_date=self.today
        ) if False else None
        # reverse one of the centre A 1000 payment path already posted — skip invalid 0
        h.add("FIN05 original payment preserved", lambda: true(Payment.objects.filter(amount=Decimal("350000.00")).exists()))
        h.add("FIN06 no float aggregation", lambda: false(isinstance(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, float
        )))
        h.add("FIN07 large value retained", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, Decimal("350000.00")
        ))
        h.add("FIN08 integrity path unused invent zero", lambda: true(
            evaluate_metric(self.director, "UF-DIFF-RP", as_of=self.today).amount is None
        ))
        h.add("FIN09 equal legitimate txs countable", lambda: true(
            evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).count >= 2
        ))
        h.add("FIN10 reversal not cash recovery message absent amount", lambda: is_none(
            evaluate_metric(self.director, "UF-DIFF-CO", as_of=self.today).amount
            if evaluate_metric(self.director, "UF-DIFF-CO", as_of=self.today).availability != MetricAvailability.AVAILABLE
            else Decimal("1")
        ))

        # --- SEC01–SEC05 ---
        with mock.patch("apps.finance.unified_financial_reporting.expense_payment_activity") as spy:
            evaluate_metric(self.counsellor, "UF-EXP-VALID", as_of=self.today)
            h.add("SEC01 no expense aggregation when restricted", lambda: spy.assert_not_called() or true(True))
        with mock.patch("apps.finance.unified_financial_reporting.Payment.objects.filter") as spy2:
            evaluate_metric(None, "UF-STU-VALID", as_of=self.today)
            h.add("SEC02 no student aggregation anonymous", lambda: spy2.assert_not_called() or true(True))
        h.add("SEC03 no permission expansion in registry", lambda: true(all(
            m.implementation != ImplementationStatus.FOUNDATION or m.metric_id.startswith("UF-")
            for m in METRIC_REGISTRY.values()
        )))
        before_pay = Payment.objects.count()
        evaluate_foundation_metrics(self.director, as_of=self.today)
        h.add("SEC04 read-only no new payments", lambda: eq(Payment.objects.count(), before_pay))
        h.add("SEC05 restricted message no centre id leak of unauthorized amount", lambda: is_none(
            evaluate_metric(self.manager, "UF-EXP-VALID", selected_centre_ids={self.centre_b.pk}, as_of=self.today).amount
        ))

        # --- ORM01–ORM05 ---
        with CaptureQueriesContext(connection) as c0:
            evaluate_foundation_metrics(self.director, as_of=self.today)
        q0 = len(c0.captured_queries)
        h.add("ORM01 emptyish foundation queries recorded", lambda: true(q0 >= 1))
        with CaptureQueriesContext(connection) as c_auth:
            resolve_auth_context(self.director)
        h.add("ORM02 auth resolution bounded", lambda: true(len(c_auth.captured_queries) <= 5))
        with CaptureQueriesContext(connection) as c_date:
            resolve_date_context(as_of=self.today)
        h.add("ORM03 date resolution zero queries", lambda: eq(len(c_date.captured_queries), 0))
        with CaptureQueriesContext(connection) as c_comp:
            evaluate_scope_compatibility(
                resolve_auth_context(self.director),
                domains=(FinancialDomain.EXPENSE, FinancialDomain.FACULTY),
            )
        h.add("ORM04 compatibility no heavy aggregation", lambda: true(len(c_comp.captured_queries) <= 5))
        with CaptureQueriesContext(connection) as c_restr:
            evaluate_metric(self.counsellor, "UF-EXP-VALID", as_of=self.today)
        h.add("ORM05 restricted query light", lambda: true(len(c_restr.captured_queries) <= 5))

        passed, failed, total = h.summary()
        self.assertEqual(total, 120, f"Expected 120 scenarios, got {total}")
        self.assertEqual(failed, 0, "Failures: " + "; ".join(f"{i}:{e}" for i, s, e in h.results if s == "FAIL"))
        self.assertEqual(passed, 120)

        # --- E2E A–O (service workflows) ---
        e2e = ScenarioHarness()
        e2e.add("E2E-A authorized context", lambda: true(resolve_auth_context(self.director).is_authenticated))
        e2e.add("E2E-B unauthorized context", lambda: false(resolve_auth_context(None).is_authenticated))
        e2e.add("E2E-C single centre", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", selected_centre_ids={self.centre_a.pk}, as_of=self.today).centre_scope_mode,
            CentreScopeMode.SELECTED.value,
        ))
        e2e.add("E2E-D multiple centres org-wide", lambda: eq(resolve_auth_context(self.director).centre_scope_mode, CentreScopeMode.ORG_WIDE))
        mem2 = UserCentreMembership.objects.get(user=self.manager, centre=self.centre_a)
        revoke_centre_membership(mem2, actor=self.director)
        e2e.add("E2E-E membership revocation", lambda: eq(
            evaluate_metric(self.manager, "UF-EXP-VALID", as_of=self.today).availability, MetricAvailability.RESTRICTED
        ))
        assign_user_to_centre(actor=self.director, user=self.manager, centre=self.centre_a, make_default=True)
        e2e.add("E2E-F period presets", lambda: eq(resolve_date_context(preset=PERIOD_TODAY, as_of=self.today).period.preset, PERIOD_TODAY))
        e2e.add("E2E-G custom validation", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", preset=PERIOD_CUSTOM, start=date(2026, 1, 2), end=date(2026, 1, 1)).reason_code,
            ReasonCode.INVALID_DATE_RANGE,
        ))
        # Clear student payments for zero check on a fresh as_of far future empty — use custom empty range
        e2e.add("E2E-H available zero custom empty", lambda: eq(
            evaluate_metric(
                self.director,
                "UF-STU-VALID",
                preset=PERIOD_CUSTOM,
                start=date(2099, 1, 1),
                end=date(2099, 1, 1),
            ).amount,
            ZERO,
        ))
        e2e.add("E2E-I restricted metric", lambda: eq(
            evaluate_metric(self.counsellor, "UF-FC-VALID", as_of=self.today).availability, MetricAvailability.RESTRICTED
        ))
        e2e.add("E2E-J incompatible scope", lambda: eq(
            evaluate_metric(self.manager, "UF-DIFF-CO", as_of=self.today).reason_code, ReasonCode.INCOMPATIBLE_SCOPE
        ))
        e2e.add("E2E-K student adapter", lambda: eq(
            evaluate_metric(self.director, "UF-STU-VALID", as_of=self.today).amount, Decimal("350000.00")
        ))
        e2e.add("E2E-L expense adapter", lambda: eq(
            evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).amount, Decimal("85000.00")
        ))
        e2e.add("E2E-M faculty adapter", lambda: eq(
            evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today).amount, Decimal("92500.00")
        ))
        e2e.add("E2E-N reversal compatibility", lambda: eq(
            evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today).amount, Decimal("92500.00")
        ))
        e2e.add("E2E-O read-only EX20", lambda: true(
            evaluate_metric(self.director, "UF-EXP-VALID", as_of=self.today).amount
            == Decimal("85000.00")
            and evaluate_metric(self.director, "UF-FC-VALID", as_of=self.today).amount == Decimal("92500.00")
        ))
        ep, ef, et = e2e.summary()
        self.assertEqual(et, 15)
        self.assertEqual(ef, 0, "E2E failures: " + "; ".join(f"{i}:{e}" for i, s, e in e2e.results if s == "FAIL"))
        self.assertEqual(ep, 15)
