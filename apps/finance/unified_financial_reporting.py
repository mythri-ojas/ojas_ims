"""Unified financial reporting foundation (P020-B1 / C84).

Read-only orchestration over student, ordinary expense, and faculty compensation
domain helpers. Does not create transactions, views, URLs, or permission grants.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum
from typing import Any
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db.models import Sum

from common.choices import PaymentStatus
from common.permissions import (
    can_view_expenses,
    can_view_faculty_compensation_reports,
    can_view_payment_details,
    get_user_role,
    user_has_org_wide_centre_access,
)
from apps.core.centre_memberships import get_authorized_centre_ids
from apps.core.models import Centre

from .expense_report_periods import (
    DEFAULT_PERIOD,
    PERIOD_CUSTOM,
    PERIOD_FINANCIAL_YEAR,
    PERIOD_LAST_MONTH,
    PERIOD_THIS_MONTH,
    PERIOD_THIS_WEEK,
    PERIOD_TODAY,
    ReportPeriod,
    indian_financial_year_bounds,
    resolve_report_period,
)
from .expense_reports import (
    payment_activity_for_period as expense_payment_activity,
    scoped_payments_qs as expense_scoped_payments_qs,
)
from .faculty_compensation_reports import (
    payout_activity_for_period as faculty_payout_activity,
)
from .fee_followups import business_today
from .models import ExpensePayment, FacultyCompensationPayout, Payment
from .services import quantize_money

ZERO = Decimal("0.00")
IST = ZoneInfo("Asia/Kolkata")
CURRENCY_INR = "INR"


class MetricAvailability(str, Enum):
    AVAILABLE = "AVAILABLE"
    RESTRICTED = "RESTRICTED"
    UNAVAILABLE = "UNAVAILABLE"
    INTEGRITY_ERROR = "INTEGRITY_ERROR"
    DEFERRED = "DEFERRED"


class MetricFamily(str, Enum):
    PERIOD_ACTIVITY = "PERIOD_ACTIVITY"
    CURRENT_BALANCE = "CURRENT_BALANCE"
    APPROVAL_WORKFLOW = "APPROVAL_WORKFLOW"
    REVERSAL_ADJUSTMENT = "REVERSAL_ADJUSTMENT"
    PLANNING_ESTIMATE = "PLANNING_ESTIMATE"
    ACTION_COUNT = "ACTION_COUNT"
    AVAILABILITY = "AVAILABILITY"


class FinancialDomain(str, Enum):
    STUDENT = "STUDENT"
    EXPENSE = "EXPENSE"
    FACULTY = "FACULTY"
    UNIFIED = "UNIFIED"


class ReasonCode(str, Enum):
    OK = "OK"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    DOMAIN_PERMISSION_DENIED = "DOMAIN_PERMISSION_DENIED"
    CENTRE_SCOPE_DENIED = "CENTRE_SCOPE_DENIED"
    NO_AUTHORIZED_CENTRE = "NO_AUTHORIZED_CENTRE"
    INCOMPATIBLE_SCOPE = "INCOMPATIBLE_SCOPE"
    MISSING_HISTORICAL_ATTRIBUTION = "MISSING_HISTORICAL_ATTRIBUTION"
    INVALID_DATE_RANGE = "INVALID_DATE_RANGE"
    METRIC_DEFERRED = "METRIC_DEFERRED"
    METRIC_NOT_IMPLEMENTED = "METRIC_NOT_IMPLEMENTED"
    FINANCIAL_INTEGRITY_ERROR = "FINANCIAL_INTEGRITY_ERROR"
    LEGACY_STUDENT_CENTRE_UNSCOPED = "LEGACY_STUDENT_CENTRE_UNSCOPED"


class ImplementationStatus(str, Enum):
    FOUNDATION = "FOUNDATION"
    FUTURE = "FUTURE"
    DEFERRED = "DEFERRED"


class CentreScopeMode(str, Enum):
    ORG_WIDE = "ORG_WIDE"
    MEMBERSHIP = "MEMBERSHIP"
    SELECTED = "SELECTED"
    ALL_AUTHORIZED = "ALL_AUTHORIZED"
    NONE = "NONE"
    LEGACY_STUDENT_UNSCOPED = "LEGACY_STUDENT_UNSCOPED"


# ---------------------------------------------------------------------------
# Authorization / date contexts
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class UnifiedFinanceAuthContext:
    """Immutable per-request authorization snapshot. Do not cache across requests."""

    user_id: int | None
    is_authenticated: bool
    is_active: bool
    role: str | None
    org_wide_centre_access: bool
    can_view_student_finance: bool
    can_view_expense_finance: bool
    can_view_faculty_finance: bool
    authorized_centre_ids: frozenset[int]
    selected_centre_ids: frozenset[int]
    centre_scope_mode: CentreScopeMode
    legacy_student_finance_visible: bool
    student_centre_attributable: bool = False  # FI17 — never inferred in B1


@dataclass(frozen=True)
class UnifiedFinanceDateContext:
    """Validated reporting date context (Asia/Kolkata)."""

    business_date: date
    timezone_name: str
    period: ReportPeriod
    as_of: date
    fy_start: date
    fy_end: date
    aware_start: datetime
    aware_end_exclusive: datetime


@dataclass(frozen=True)
class DrillDownMetadata:
    metric_id: str
    domain: FinancialDomain
    date_basis: str
    period_start: date | None
    period_end: date | None
    as_of: date | None
    centre_scope_mode: str
    centre_ids: tuple[int, ...]
    lifecycle_states: tuple[str, ...]
    destination: str
    population_count: int | None = None


@dataclass(frozen=True)
class MetricEnvelope:
    metric_id: str
    availability: MetricAvailability
    amount: Decimal | None
    count: int | None
    currency: str | None
    unit: str
    family: MetricFamily
    domain: FinancialDomain
    date_basis: str
    period_start: date | None
    period_end: date | None
    as_of: date | None
    centre_scope_mode: str
    reason_code: ReasonCode
    message: str
    drill_down: DrillDownMetadata | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def has_monetary_result(self) -> bool:
        return self.availability == MetricAvailability.AVAILABLE and self.amount is not None


@dataclass(frozen=True)
class ScopeCompatibilityResult:
    compatible: bool
    reason_code: ReasonCode
    message: str
    domains: tuple[FinancialDomain, ...]
    centre_comparable: bool
    student_legacy_blocks_combined: bool


@dataclass(frozen=True)
class MetricDefinition:
    metric_id: str
    display_name: str
    domain: FinancialDomain
    family: MetricFamily
    date_basis: str
    unit: str  # "money" | "count"
    implementation: ImplementationStatus
    requires_student: bool = False
    requires_expense: bool = False
    requires_faculty: bool = False
    destination: str = ""


# ---------------------------------------------------------------------------
# Registry (authoritative UF IDs from P020-A dictionary; B1 implements subset)
# ---------------------------------------------------------------------------

def _def_money(
    metric_id: str,
    display_name: str,
    domain: FinancialDomain,
    family: MetricFamily,
    date_basis: str,
    *,
    requires_student=False,
    requires_expense=False,
    requires_faculty=False,
    destination: str,
    implementation: ImplementationStatus = ImplementationStatus.FOUNDATION,
) -> MetricDefinition:
    return MetricDefinition(
        metric_id=metric_id,
        display_name=display_name,
        domain=domain,
        family=family,
        date_basis=date_basis,
        unit="money",
        implementation=implementation,
        requires_student=requires_student,
        requires_expense=requires_expense,
        requires_faculty=requires_faculty,
        destination=destination,
    )


METRIC_REGISTRY: dict[str, MetricDefinition] = {
    "UF-STU-GROSS": _def_money(
        "UF-STU-GROSS",
        "Gross Original Recorded Student Collections",
        FinancialDomain.STUDENT,
        MetricFamily.PERIOD_ACTIVITY,
        "payment_date",
        requires_student=True,
        destination="student_payment_register",
    ),
    "UF-STU-VALID": _def_money(
        "UF-STU-VALID",
        "Valid POSTED Student Collections",
        FinancialDomain.STUDENT,
        MetricFamily.PERIOD_ACTIVITY,
        "payment_date",
        requires_student=True,
        destination="student_payment_register",
    ),
    "UF-STU-REV": _def_money(
        "UF-STU-REV",
        "Student Payment Reversal Adjustments",
        FinancialDomain.STUDENT,
        MetricFamily.REVERSAL_ADJUSTMENT,
        "reversed_at",
        requires_student=True,
        destination="student_payment_register",
    ),
    "UF-STU-NET": _def_money(
        "UF-STU-NET",
        "Net Adjusted Recorded Student Collection Movement",
        FinancialDomain.STUDENT,
        MetricFamily.PERIOD_ACTIVITY,
        "mixed",
        requires_student=True,
        destination="student_payment_register",
    ),
    "UF-EXP-GROSS": _def_money(
        "UF-EXP-GROSS",
        "Gross Original Recorded Expense Payments",
        FinancialDomain.EXPENSE,
        MetricFamily.PERIOD_ACTIVITY,
        "payment_date",
        requires_expense=True,
        destination="expense_reports",
    ),
    "UF-EXP-VALID": _def_money(
        "UF-EXP-VALID",
        "Valid Recorded Expense Payments",
        FinancialDomain.EXPENSE,
        MetricFamily.PERIOD_ACTIVITY,
        "payment_date",
        requires_expense=True,
        destination="expense_reports",
    ),
    "UF-EXP-REV": _def_money(
        "UF-EXP-REV",
        "Expense Payment Reversal Adjustments",
        FinancialDomain.EXPENSE,
        MetricFamily.REVERSAL_ADJUSTMENT,
        "reversed_at",
        requires_expense=True,
        destination="expense_reports",
    ),
    "UF-EXP-NET": _def_money(
        "UF-EXP-NET",
        "Net Adjusted Recorded Expense Movement",
        FinancialDomain.EXPENSE,
        MetricFamily.PERIOD_ACTIVITY,
        "mixed",
        requires_expense=True,
        destination="expense_reports",
    ),
    "UF-FC-GROSS": _def_money(
        "UF-FC-GROSS",
        "Gross Original Recorded Faculty Payouts",
        FinancialDomain.FACULTY,
        MetricFamily.PERIOD_ACTIVITY,
        "payment_date",
        requires_faculty=True,
        destination="faculty_compensation_reports",
    ),
    "UF-FC-VALID": _def_money(
        "UF-FC-VALID",
        "Valid Faculty Payouts",
        FinancialDomain.FACULTY,
        MetricFamily.PERIOD_ACTIVITY,
        "payment_date",
        requires_faculty=True,
        destination="faculty_compensation_reports",
    ),
    "UF-FC-REV": _def_money(
        "UF-FC-REV",
        "Faculty Payout Reversal Adjustments",
        FinancialDomain.FACULTY,
        MetricFamily.REVERSAL_ADJUSTMENT,
        "reversed_at",
        requires_faculty=True,
        destination="faculty_compensation_reports",
    ),
    "UF-FC-NET": _def_money(
        "UF-FC-NET",
        "Net Adjusted Recorded Faculty Payout Movement",
        FinancialDomain.FACULTY,
        MetricFamily.PERIOD_ACTIVITY,
        "mixed",
        requires_faculty=True,
        destination="faculty_compensation_reports",
    ),
    "UF-OUT-VALID": _def_money(
        "UF-OUT-VALID",
        "Total Valid Recorded Outflows",
        FinancialDomain.UNIFIED,
        MetricFamily.PERIOD_ACTIVITY,
        "payment_date",
        requires_expense=True,
        requires_faculty=True,
        destination="unified_finance_overview",
    ),
    "UF-DIFF-CO": _def_money(
        "UF-DIFF-CO",
        "Recorded Collection–Outflow Difference",
        FinancialDomain.UNIFIED,
        MetricFamily.PERIOD_ACTIVITY,
        "payment_date",
        requires_student=True,
        requires_expense=True,
        requires_faculty=True,
        destination="unified_finance_overview",
    ),
    "UF-DIFF-NET": _def_money(
        "UF-DIFF-NET",
        "Unified Net Adjusted Collection–Outflow Difference",
        FinancialDomain.UNIFIED,
        MetricFamily.PERIOD_ACTIVITY,
        "mixed",
        requires_student=True,
        requires_expense=True,
        requires_faculty=True,
        destination="unified_finance_overview",
    ),
    "UF-DIFF-RP": _def_money(
        "UF-DIFF-RP",
        "Recorded Receivable–Payable Difference",
        FinancialDomain.UNIFIED,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_student=True,
        requires_expense=True,
        requires_faculty=True,
        destination="unified_finance_overview",
        implementation=ImplementationStatus.DEFERRED,
    ),
    # P020-B3 current balances
    "UF-STU-RECV": _def_money(
        "UF-STU-RECV",
        "Current Student Fee Receivables",
        FinancialDomain.STUDENT,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_student=True,
        destination="fee_dues_list",
    ),
    "UF-STU-PEND-ADM": _def_money(
        "UF-STU-PEND-ADM",
        "Pending Fee Admission Count",
        FinancialDomain.STUDENT,
        MetricFamily.ACTION_COUNT,
        "current_as_of",
        requires_student=True,
        destination="fee_dues_list",
    ),
    "UF-STU-OD": _def_money(
        "UF-STU-OD",
        "Confirmed Overdue Fees",
        FinancialDomain.STUDENT,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_student=True,
        destination="fee_dues_list",
    ),
    "UF-STU-DUE-TODAY": _def_money(
        "UF-STU-DUE-TODAY",
        "Confirmed Due Today Fees",
        FinancialDomain.STUDENT,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_student=True,
        destination="fee_dues_list",
    ),
    "UF-STU-UPCOMING": _def_money(
        "UF-STU-UPCOMING",
        "Upcoming Scheduled Dues",
        FinancialDomain.STUDENT,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_student=True,
        destination="fee_dues_list",
    ),
    "UF-STU-UNSCHED": _def_money(
        "UF-STU-UNSCHED",
        "Unscheduled Outstanding",
        FinancialDomain.STUDENT,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_student=True,
        destination="fee_dues_list",
    ),
    "UF-STU-REVIEW": _def_money(
        "UF-STU-REVIEW",
        "Schedule Review Required Outstanding",
        FinancialDomain.STUDENT,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_student=True,
        destination="fee_dues_list",
    ),
    "UF-EXP-VENDOR": _def_money(
        "UF-EXP-VENDOR",
        "Current Vendor Payables",
        FinancialDomain.EXPENSE,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_expense=True,
        destination="expense_reports",
    ),
    "UF-EXP-REIMB": _def_money(
        "UF-EXP-REIMB",
        "Current Employee Reimbursement Payables",
        FinancialDomain.EXPENSE,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_expense=True,
        destination="expense_reports",
    ),
    "UF-EXP-PEND": _def_money(
        "UF-EXP-PEND",
        "Pending Expense Approval Amount",
        FinancialDomain.EXPENSE,
        MetricFamily.APPROVAL_WORKFLOW,
        "current_as_of",
        requires_expense=True,
        destination="expense_reports",
    ),
    "UF-EXP-RETRO": _def_money(
        "UF-EXP-RETRO",
        "Retrospective Recognition Pending",
        FinancialDomain.EXPENSE,
        MetricFamily.AVAILABILITY,
        "current_as_of",
        requires_expense=True,
        destination="expense_reports",
    ),
    "UF-FC-PAY": _def_money(
        "UF-FC-PAY",
        "Current Faculty Compensation Payables",
        FinancialDomain.FACULTY,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_faculty=True,
        destination="faculty_compensation_outstanding_list",
    ),
    "UF-FC-PEND": _def_money(
        "UF-FC-PEND",
        "Pending Entitlement Approval Amount",
        FinancialDomain.FACULTY,
        MetricFamily.APPROVAL_WORKFLOW,
        "current_as_of",
        requires_faculty=True,
        destination="faculty_compensation_reports",
    ),
    "UF-FC-UNPAID": _def_money(
        "UF-FC-UNPAID",
        "Unpaid Entitlement Count",
        FinancialDomain.FACULTY,
        MetricFamily.ACTION_COUNT,
        "current_as_of",
        requires_faculty=True,
        destination="faculty_compensation_outstanding_list",
    ),
    "UF-FC-PARTIAL": _def_money(
        "UF-FC-PARTIAL",
        "Partially Paid Entitlement Count",
        FinancialDomain.FACULTY,
        MetricFamily.ACTION_COUNT,
        "current_as_of",
        requires_faculty=True,
        destination="faculty_compensation_outstanding_list",
    ),
    "UF-PAY-TOTAL": _def_money(
        "UF-PAY-TOTAL",
        "Total Current Payables",
        FinancialDomain.UNIFIED,
        MetricFamily.CURRENT_BALANCE,
        "current_as_of",
        requires_expense=True,
        requires_faculty=True,
        destination="unified_finance_overview",
    ),
}


def get_metric_definition(metric_id: str) -> MetricDefinition | None:
    return METRIC_REGISTRY.get(metric_id)


def list_foundation_metric_ids() -> tuple[str, ...]:
    """B1 core trio retained for compatibility naming."""
    return ("UF-STU-VALID", "UF-EXP-VALID", "UF-FC-VALID")


def list_activity_metric_ids() -> tuple[str, ...]:
    """P020-B2 activity catalogue identifiers."""
    from .unified_financial_activity import ACTIVITY_METRIC_IDS

    return tuple(sorted(ACTIVITY_METRIC_IDS))


def list_balance_metric_ids() -> tuple[str, ...]:
    """P020-B3 current balance catalogue identifiers."""
    from .unified_financial_balances import BALANCE_METRIC_IDS

    return tuple(sorted(BALANCE_METRIC_IDS))


def list_centre_reporting_metric_ids() -> tuple[str, ...]:
    """P020-B4 Centre-attributable activity/balance identifiers."""
    from .unified_financial_centres import list_centre_reporting_metric_ids as _ids

    return _ids()


# ---------------------------------------------------------------------------
# Context builders
# ---------------------------------------------------------------------------


def _empty_auth(*, reason_mode: CentreScopeMode = CentreScopeMode.NONE) -> UnifiedFinanceAuthContext:
    return UnifiedFinanceAuthContext(
        user_id=None,
        is_authenticated=False,
        is_active=False,
        role=None,
        org_wide_centre_access=False,
        can_view_student_finance=False,
        can_view_expense_finance=False,
        can_view_faculty_finance=False,
        authorized_centre_ids=frozenset(),
        selected_centre_ids=frozenset(),
        centre_scope_mode=reason_mode,
        legacy_student_finance_visible=False,
        student_centre_attributable=False,
    )


def resolve_auth_context(
    user,
    *,
    selected_centre_ids: set[int] | frozenset[int] | list[int] | None = None,
) -> UnifiedFinanceAuthContext:
    """Build authorization context from live permission helpers (never trust client roles)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return _empty_auth()
    if not getattr(user, "is_active", False):
        return _empty_auth()

    role = get_user_role(user)
    org_wide = user_has_org_wide_centre_access(user)
    auth_ids = frozenset(get_authorized_centre_ids(user))
    can_student = can_view_payment_details(user)
    can_expense = can_view_expenses(user)
    can_faculty = can_view_faculty_compensation_reports(user)

    requested = frozenset(int(x) for x in (selected_centre_ids or ()))
    if requested:
        # Reject unauthorized centre selection — no silent global fallback.
        if not requested.issubset(auth_ids):
            return UnifiedFinanceAuthContext(
                user_id=getattr(user, "pk", None),
                is_authenticated=True,
                is_active=True,
                role=role,
                org_wide_centre_access=org_wide,
                can_view_student_finance=can_student,
                can_view_expense_finance=can_expense,
                can_view_faculty_finance=can_faculty,
                authorized_centre_ids=auth_ids,
                selected_centre_ids=frozenset(),
                centre_scope_mode=CentreScopeMode.NONE,
                legacy_student_finance_visible=can_student,
                student_centre_attributable=False,
            )
        mode = CentreScopeMode.SELECTED
        selected = requested
    elif org_wide:
        mode = CentreScopeMode.ORG_WIDE
        selected = auth_ids
    elif auth_ids:
        mode = CentreScopeMode.ALL_AUTHORIZED
        selected = auth_ids
    else:
        mode = CentreScopeMode.NONE
        selected = frozenset()

    return UnifiedFinanceAuthContext(
        user_id=getattr(user, "pk", None),
        is_authenticated=True,
        is_active=True,
        role=role,
        org_wide_centre_access=org_wide,
        can_view_student_finance=can_student,
        can_view_expense_finance=can_expense,
        can_view_faculty_finance=can_faculty,
        authorized_centre_ids=auth_ids,
        selected_centre_ids=selected,
        centre_scope_mode=mode,
        legacy_student_finance_visible=can_student,
        student_centre_attributable=False,
    )


def resolve_date_context(
    *,
    preset: str | None = None,
    start: date | None = None,
    end: date | None = None,
    as_of: date | None = None,
    activity_through_today: bool = True,
) -> UnifiedFinanceDateContext:
    """Resolve reporting period; supports deterministic as_of injection for tests."""
    business = as_of or business_today()
    try:
        period = resolve_report_period(
            preset=preset,
            start=start,
            end=end,
            as_of=business,
            activity_through_today=activity_through_today,
        )
    except ValidationError as exc:
        raise ValidationError({"period": exc.messages if hasattr(exc, "messages") else str(exc)}) from exc

    fy_start, fy_end = indian_financial_year_bounds(business)
    aware_start = datetime.combine(period.start, time.min, tzinfo=IST)
    aware_end_exclusive = datetime.combine(period.end + timedelta(days=1), time.min, tzinfo=IST)
    return UnifiedFinanceDateContext(
        business_date=business,
        timezone_name="Asia/Kolkata",
        period=period,
        as_of=business,
        fy_start=fy_start,
        fy_end=fy_end,
        aware_start=aware_start,
        aware_end_exclusive=aware_end_exclusive,
    )


# ---------------------------------------------------------------------------
# Envelopes / helpers
# ---------------------------------------------------------------------------


def _restricted(
    definition: MetricDefinition,
    *,
    reason: ReasonCode,
    message: str,
    date_ctx: UnifiedFinanceDateContext | None = None,
    auth: UnifiedFinanceAuthContext | None = None,
) -> MetricEnvelope:
    return MetricEnvelope(
        metric_id=definition.metric_id,
        availability=MetricAvailability.RESTRICTED,
        amount=None,
        count=None,
        currency=None,
        unit=definition.unit,
        family=definition.family,
        domain=definition.domain,
        date_basis=definition.date_basis,
        period_start=date_ctx.period.start if date_ctx else None,
        period_end=date_ctx.period.end if date_ctx else None,
        as_of=date_ctx.as_of if date_ctx else None,
        centre_scope_mode=auth.centre_scope_mode.value if auth else CentreScopeMode.NONE.value,
        reason_code=reason,
        message=message,
        drill_down=None,
    )


def _unavailable(
    definition: MetricDefinition,
    *,
    reason: ReasonCode,
    message: str,
    availability: MetricAvailability = MetricAvailability.UNAVAILABLE,
    date_ctx: UnifiedFinanceDateContext | None = None,
    auth: UnifiedFinanceAuthContext | None = None,
    extra: dict | None = None,
) -> MetricEnvelope:
    return MetricEnvelope(
        metric_id=definition.metric_id,
        availability=availability,
        amount=None,
        count=None,
        currency=None,
        unit=definition.unit,
        family=definition.family,
        domain=definition.domain,
        date_basis=definition.date_basis,
        period_start=date_ctx.period.start if date_ctx else None,
        period_end=date_ctx.period.end if date_ctx else None,
        as_of=date_ctx.as_of if date_ctx else None,
        centre_scope_mode=auth.centre_scope_mode.value if auth else CentreScopeMode.NONE.value,
        reason_code=reason,
        message=message,
        drill_down=None,
        extra=extra or {},
    )


def _available_money(
    definition: MetricDefinition,
    *,
    amount: Decimal,
    count: int | None,
    date_ctx: UnifiedFinanceDateContext,
    auth: UnifiedFinanceAuthContext,
    centre_scope_mode: str,
    centre_ids: tuple[int, ...],
    lifecycle_states: tuple[str, ...],
) -> MetricEnvelope:
    money = quantize_money(amount)
    drill = DrillDownMetadata(
        metric_id=definition.metric_id,
        domain=definition.domain,
        date_basis=definition.date_basis,
        period_start=date_ctx.period.start,
        period_end=date_ctx.period.end,
        as_of=None
        if definition.family
        in (MetricFamily.PERIOD_ACTIVITY, MetricFamily.REVERSAL_ADJUSTMENT)
        else date_ctx.as_of,
        centre_scope_mode=centre_scope_mode,
        centre_ids=centre_ids,
        lifecycle_states=lifecycle_states,
        destination=definition.destination,
        population_count=count,
    )
    return MetricEnvelope(
        metric_id=definition.metric_id,
        availability=MetricAvailability.AVAILABLE,
        amount=money,
        count=count,
        currency=CURRENCY_INR,
        unit=definition.unit,
        family=definition.family,
        domain=definition.domain,
        date_basis=definition.date_basis,
        period_start=date_ctx.period.start,
        period_end=date_ctx.period.end,
        as_of=date_ctx.as_of if definition.family == MetricFamily.CURRENT_BALANCE else None,
        centre_scope_mode=centre_scope_mode,
        reason_code=ReasonCode.OK,
        message="Authorized result.",
        drill_down=drill,
    )


# ---------------------------------------------------------------------------
# Scope compatibility
# ---------------------------------------------------------------------------


def evaluate_scope_compatibility(
    auth: UnifiedFinanceAuthContext,
    *,
    domains: tuple[FinancialDomain, ...] | list[FinancialDomain],
) -> ScopeCompatibilityResult:
    """Combined metrics require comparable populations under C83 / FI16–FI18."""
    domains_t = tuple(domains)
    needs_student = FinancialDomain.STUDENT in domains_t
    needs_expense = FinancialDomain.EXPENSE in domains_t
    needs_faculty = FinancialDomain.FACULTY in domains_t

    if not auth.is_authenticated:
        return ScopeCompatibilityResult(
            compatible=False,
            reason_code=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            domains=domains_t,
            centre_comparable=False,
            student_legacy_blocks_combined=needs_student,
        )

    if needs_student and not auth.can_view_student_finance:
        return ScopeCompatibilityResult(
            compatible=False,
            reason_code=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Student finance permission required.",
            domains=domains_t,
            centre_comparable=False,
            student_legacy_blocks_combined=True,
        )
    if needs_expense and not auth.can_view_expense_finance:
        return ScopeCompatibilityResult(
            compatible=False,
            reason_code=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Expense finance permission required.",
            domains=domains_t,
            centre_comparable=False,
            student_legacy_blocks_combined=needs_student,
        )
    if needs_faculty and not auth.can_view_faculty_finance:
        return ScopeCompatibilityResult(
            compatible=False,
            reason_code=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Faculty compensation permission required.",
            domains=domains_t,
            centre_comparable=False,
            student_legacy_blocks_combined=needs_student,
        )

    centre_domains = [d for d in domains_t if d in (FinancialDomain.EXPENSE, FinancialDomain.FACULTY)]
    if centre_domains and auth.centre_scope_mode == CentreScopeMode.NONE:
        return ScopeCompatibilityResult(
            compatible=False,
            reason_code=ReasonCode.NO_AUTHORIZED_CENTRE,
            message="No authorized Centre scope for Centre-attributed finance.",
            domains=domains_t,
            centre_comparable=False,
            student_legacy_blocks_combined=needs_student,
        )

    # Student finance lacks reliable Centre attribution — blocks combined Centre metrics.
    if needs_student and (needs_expense or needs_faculty):
        if not auth.student_centre_attributable:
            # Org-wide institute-level comparison may be eligible later (B2) only when
            # student totals are explicitly institute-scoped and expense/FC are org-wide.
            if auth.org_wide_centre_access and auth.centre_scope_mode == CentreScopeMode.ORG_WIDE:
                return ScopeCompatibilityResult(
                    compatible=True,
                    reason_code=ReasonCode.OK,
                    message=(
                        "Institute-level comparison eligible for future phases; "
                        "student finance remains Centre-unscoped (FI17)."
                    ),
                    domains=domains_t,
                    centre_comparable=False,
                    student_legacy_blocks_combined=True,
                )
            return ScopeCompatibilityResult(
                compatible=False,
                reason_code=ReasonCode.INCOMPATIBLE_SCOPE,
                message=(
                    "Student finance Centre ownership is not attributable; "
                    "combined Centre-scoped totals are unavailable (FI17)."
                ),
                domains=domains_t,
                centre_comparable=False,
                student_legacy_blocks_combined=True,
            )

    if needs_expense and needs_faculty and not needs_student:
        # Expense + faculty share Centre model — comparable when scopes align.
        return ScopeCompatibilityResult(
            compatible=True,
            reason_code=ReasonCode.OK,
            message="Expense and faculty Centre scopes are comparable.",
            domains=domains_t,
            centre_comparable=True,
            student_legacy_blocks_combined=False,
        )

    return ScopeCompatibilityResult(
        compatible=True,
        reason_code=ReasonCode.OK,
        message="Domain populations compatible under current authorization.",
        domains=domains_t,
        centre_comparable=bool(centre_domains),
        student_legacy_blocks_combined=needs_student and not auth.student_centre_attributable,
    )


# ---------------------------------------------------------------------------
# Domain adapters (auth before aggregation)
# ---------------------------------------------------------------------------


def _student_valid_collections(
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    definition = METRIC_REGISTRY["UF-STU-VALID"]
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if not auth.can_view_student_finance:
        return _restricted(
            definition,
            reason=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Student payment view permission required.",
            date_ctx=date_ctx,
            auth=auth,
        )

    # Legacy: organization-level only — never filter by inferred Centre (FI17).
    qs = Payment.objects.filter(
        status=PaymentStatus.POSTED,
        payment_date__gte=date_ctx.period.start,
        payment_date__lte=date_ctx.period.end,
    )
    total = qs.aggregate(total=Sum("amount")).get("total")
    count = qs.count()
    return _available_money(
        definition,
        amount=total or ZERO,
        count=count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=CentreScopeMode.LEGACY_STUDENT_UNSCOPED.value,
        centre_ids=(),
        lifecycle_states=(PaymentStatus.POSTED,),
    )


def _resolve_centre(centre_id: int):
    return Centre.objects.filter(pk=centre_id).first()


def _expense_valid_payments(
    user,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    definition = METRIC_REGISTRY["UF-EXP-VALID"]
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if not auth.can_view_expense_finance:
        return _restricted(
            definition,
            reason=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Expense view permission required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if auth.centre_scope_mode == CentreScopeMode.NONE:
        return _restricted(
            definition,
            reason=ReasonCode.NO_AUTHORIZED_CENTRE,
            message="No authorized Centre for expense reporting.",
            date_ctx=date_ctx,
            auth=auth,
        )

    # Prefer authoritative helper; narrow by selected Centre via payment snapshots.
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and auth.selected_centre_ids:
        qs = expense_scoped_payments_qs(user, status=ExpensePayment.Status.POSTED).filter(
            centre_id_snapshot__in=auth.selected_centre_ids,
            payment_date__gte=date_ctx.period.start,
            payment_date__lte=date_ctx.period.end,
        )
        total = qs.aggregate(total=Sum("amount")).get("total")
        count = qs.count()
        return _available_money(
            definition,
            amount=total or ZERO,
            count=count,
            date_ctx=date_ctx,
            auth=auth,
            centre_scope_mode=auth.centre_scope_mode.value,
            centre_ids=tuple(sorted(auth.selected_centre_ids)),
            lifecycle_states=(ExpensePayment.Status.POSTED,),
        )

    snap = expense_payment_activity(user, date_ctx.period, filters=None)
    return _available_money(
        definition,
        amount=snap.valid_posted_amount,
        count=snap.valid_posted_count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=(ExpensePayment.Status.POSTED,),
    )


def _faculty_valid_payouts(
    user,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    definition = METRIC_REGISTRY["UF-FC-VALID"]
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if not auth.can_view_faculty_finance:
        return _restricted(
            definition,
            reason=ReasonCode.DOMAIN_PERMISSION_DENIED,
            message="Faculty compensation report permission required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if auth.centre_scope_mode == CentreScopeMode.NONE:
        return _restricted(
            definition,
            reason=ReasonCode.NO_AUTHORIZED_CENTRE,
            message="No authorized Centre for faculty compensation reporting.",
            date_ctx=date_ctx,
            auth=auth,
        )

    filters = None
    if auth.centre_scope_mode == CentreScopeMode.SELECTED and len(auth.selected_centre_ids) == 1:
        centre = _resolve_centre(next(iter(auth.selected_centre_ids)))
        if centre is not None:
            filters = {"centre": centre}
    snap = faculty_payout_activity(user, date_ctx.period, filters=filters)
    return _available_money(
        definition,
        amount=snap.valid_posted_amount,
        count=snap.valid_posted_count,
        date_ctx=date_ctx,
        auth=auth,
        centre_scope_mode=auth.centre_scope_mode.value,
        centre_ids=tuple(sorted(auth.selected_centre_ids)),
        lifecycle_states=(FacultyCompensationPayout.Status.POSTED,),
    )


def _combined_or_deferred(
    definition: MetricDefinition,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext,
) -> MetricEnvelope:
    if definition.implementation == ImplementationStatus.DEFERRED:
        return _unavailable(
            definition,
            reason=ReasonCode.METRIC_DEFERRED,
            message=f"{definition.metric_id} is deferred by architecture (C83).",
            availability=MetricAvailability.DEFERRED,
            date_ctx=date_ctx,
            auth=auth,
        )

    domains: list[FinancialDomain] = []
    if definition.requires_student:
        domains.append(FinancialDomain.STUDENT)
    if definition.requires_expense:
        domains.append(FinancialDomain.EXPENSE)
    if definition.requires_faculty:
        domains.append(FinancialDomain.FACULTY)

    compat = evaluate_scope_compatibility(auth, domains=domains)
    if not auth.is_authenticated:
        return _restricted(
            definition,
            reason=ReasonCode.AUTH_REQUIRED,
            message="Authentication required.",
            date_ctx=date_ctx,
            auth=auth,
        )
    if compat.reason_code == ReasonCode.DOMAIN_PERMISSION_DENIED:
        return _restricted(
            definition,
            reason=compat.reason_code,
            message=compat.message,
            date_ctx=date_ctx,
            auth=auth,
        )
    if not compat.compatible:
        return _unavailable(
            definition,
            reason=compat.reason_code,
            message=compat.message,
            date_ctx=date_ctx,
            auth=auth,
            extra={"compatibility": compat.message},
        )

    # Compatible but calculation reserved for later phases.
    return _unavailable(
        definition,
        reason=ReasonCode.METRIC_NOT_IMPLEMENTED,
        message=(
            f"{definition.metric_id} scope is compatible under current authorization; "
            "amount calculation is reserved for a later P020 phase."
        ),
        availability=MetricAvailability.DEFERRED,
        date_ctx=date_ctx,
        auth=auth,
        extra={
            "compatibility_ok": True,
            "centre_comparable": compat.centre_comparable,
            "student_legacy_blocks_combined": compat.student_legacy_blocks_combined,
        },
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def evaluate_metric(
    user,
    metric_id: str,
    *,
    preset: str | None = None,
    start: date | None = None,
    end: date | None = None,
    as_of: date | None = None,
    selected_centre_ids: set[int] | frozenset[int] | list[int] | None = None,
    date_ctx: UnifiedFinanceDateContext | None = None,
    auth: UnifiedFinanceAuthContext | None = None,
) -> MetricEnvelope:
    """
    Evaluate one metric through the foundation.

    Authorization is resolved before any domain aggregation. Restricted results
    never contain monetary amounts or actionable drill-down metadata.
    """
    definition = get_metric_definition(metric_id)
    if definition is None:
        # Unknown metric — fail closed without amount.
        unknown = MetricDefinition(
            metric_id=metric_id,
            display_name=metric_id,
            domain=FinancialDomain.UNIFIED,
            family=MetricFamily.AVAILABILITY,
            date_basis="n/a",
            unit="money",
            implementation=ImplementationStatus.DEFERRED,
        )
        return _unavailable(
            unknown,
            reason=ReasonCode.METRIC_DEFERRED,
            message="Unknown or unsupported metric identifier.",
            availability=MetricAvailability.DEFERRED,
        )

    auth_ctx = auth or resolve_auth_context(user, selected_centre_ids=selected_centre_ids)

    # Detect unauthorized centre selection (requested ids not subset).
    if selected_centre_ids:
        requested = frozenset(int(x) for x in selected_centre_ids)
        live_ids = frozenset(get_authorized_centre_ids(user)) if user is not None else frozenset()
        if requested and not requested.issubset(live_ids):
            return _restricted(
                definition,
                reason=ReasonCode.CENTRE_SCOPE_DENIED,
                message="Selected Centre is not authorized.",
                auth=auth_ctx,
            )

    try:
        dctx = date_ctx or resolve_date_context(
            preset=preset, start=start, end=end, as_of=as_of
        )
    except ValidationError:
        return _unavailable(
            definition,
            reason=ReasonCode.INVALID_DATE_RANGE,
            message="Invalid reporting date range.",
            availability=MetricAvailability.UNAVAILABLE,
            auth=auth_ctx,
        )

    if definition.implementation == ImplementationStatus.FOUNDATION:
        # Lazy import avoids circular init with activity/balance modules.
        from . import unified_financial_activity as activity
        from . import unified_financial_balances as balances

        if metric_id in balances.BALANCE_METRIC_IDS:
            if metric_id == "UF-PAY-TOTAL":
                return balances.evaluate_uf_pay_total(user, auth_ctx, dctx)
            if metric_id.startswith("UF-STU-"):
                return balances.evaluate_student_balance_metric(metric_id, auth_ctx, dctx)
            if metric_id.startswith("UF-EXP-"):
                return balances.evaluate_expense_balance_metric(
                    user, metric_id, auth_ctx, dctx
                )
            if metric_id.startswith("UF-FC-"):
                return balances.evaluate_faculty_balance_metric(
                    user, metric_id, auth_ctx, dctx
                )

        if metric_id in activity.ACTIVITY_METRIC_IDS:
            if metric_id.startswith("UF-STU-"):
                return activity.evaluate_student_activity_metric(
                    metric_id, auth_ctx, dctx
                )
            if metric_id.startswith("UF-EXP-"):
                return activity.evaluate_expense_activity_metric(
                    user, metric_id, auth_ctx, dctx
                )
            if metric_id.startswith("UF-FC-"):
                return activity.evaluate_faculty_activity_metric(
                    user, metric_id, auth_ctx, dctx
                )
            if metric_id == "UF-OUT-VALID":
                return activity.evaluate_uf_out_valid(user, auth_ctx, dctx)
            if metric_id == "UF-DIFF-CO":
                return activity.evaluate_uf_diff_co(user, auth_ctx, dctx)
            if metric_id == "UF-DIFF-NET":
                return activity.evaluate_uf_diff_net(user, auth_ctx, dctx)

    return _combined_or_deferred(definition, auth_ctx, dctx)


def evaluate_foundation_metrics(
    user,
    *,
    preset: str | None = DEFAULT_PERIOD,
    start: date | None = None,
    end: date | None = None,
    as_of: date | None = None,
    selected_centre_ids: set[int] | frozenset[int] | list[int] | None = None,
) -> dict[str, MetricEnvelope]:
    """Evaluate all foundation metrics plus registered future/deferred guards."""
    auth = resolve_auth_context(user, selected_centre_ids=selected_centre_ids)
    try:
        date_ctx = resolve_date_context(
            preset=preset, start=start, end=end, as_of=as_of
        )
    except ValidationError:
        # Surface invalid date on each requested metric without aggregation.
        return {
            mid: evaluate_metric(
                user,
                mid,
                preset=preset,
                start=start,
                end=end,
                as_of=as_of,
                selected_centre_ids=selected_centre_ids,
                auth=auth,
            )
            for mid in METRIC_REGISTRY
        }

    return {
        mid: evaluate_metric(
            user,
            mid,
            selected_centre_ids=selected_centre_ids,
            date_ctx=date_ctx,
            auth=auth,
        )
        for mid in METRIC_REGISTRY
    }


def assert_read_only_models() -> tuple[str, ...]:
    """Documentation helper: models the foundation must never mutate."""
    return (
        "Admission",
        "Payment",
        "Receipt",
        "FeeChangeRequest",
        "FeeSchedule",
        "FeeInstallment",
        "PaymentAllocation",
        "FeeFollowUp",
        "Expense",
        "ExpensePayment",
        "RecurringExpense",
        "FacultyCompensationConfiguration",
        "FacultyCompensationAgreement",
        "FacultyCompensationEntitlement",
        "FacultyCompensationPayout",
        "Centre",
        "UserCentreMembership",
    )


# Re-export period constants for callers/tests.
__all__ = [
    "MetricAvailability",
    "MetricFamily",
    "FinancialDomain",
    "ReasonCode",
    "ImplementationStatus",
    "CentreScopeMode",
    "UnifiedFinanceAuthContext",
    "UnifiedFinanceDateContext",
    "MetricEnvelope",
    "DrillDownMetadata",
    "ScopeCompatibilityResult",
    "MetricDefinition",
    "METRIC_REGISTRY",
    "get_metric_definition",
    "list_foundation_metric_ids",
    "list_activity_metric_ids",
    "list_balance_metric_ids",
    "list_centre_reporting_metric_ids",
    "resolve_auth_context",
    "resolve_date_context",
    "evaluate_scope_compatibility",
    "evaluate_metric",
    "evaluate_foundation_metrics",
    "assert_read_only_models",
    "PERIOD_TODAY",
    "PERIOD_THIS_WEEK",
    "PERIOD_THIS_MONTH",
    "PERIOD_LAST_MONTH",
    "PERIOD_FINANCIAL_YEAR",
    "PERIOD_CUSTOM",
    "DEFAULT_PERIOD",
    "ZERO",
    "CURRENCY_INR",
]
