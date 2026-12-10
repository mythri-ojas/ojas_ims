"""Installment balances, due-date classification and overdue aging (P017-B2.5).

Dynamic calculations only — no mutable installment status/balance fields.
Business dates use Asia/Kolkata via Django TIME_ZONE + timezone.localdate().
Operational ACTIVE activation remains fail-closed (OD22 / RC16).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db.models import Prefetch
from django.utils import timezone

from common.choices import FeeScheduleStatus, PaymentAllocationStatus, PaymentStatus

from .fee_allocation import (
    allocated_total_for_installment,
    current_operational_schedule,
    remaining_installment_amount,
    valid_allocation_qs,
)
from .fee_reconciliation import confirmed_overdue_schedule_eligible
from .models import FeeInstallment, FeeSchedule, PaymentAllocation
from .services import ZERO, admission_financial_summary, quantize_money

# Sentinel: distinguish "schedule not supplied" from "no ACTIVE schedule".
_SCHEDULE_UNSET = object()

BUSINESS_TZ = ZoneInfo("Asia/Kolkata")

PAYMENT_STATUS_UNPAID = "UNPAID"
PAYMENT_STATUS_PARTIALLY_PAID = "PARTIALLY_PAID"
PAYMENT_STATUS_FULLY_PAID = "FULLY_PAID"

DUE_STATUS_UPCOMING = "UPCOMING"
DUE_STATUS_DUE_TODAY = "DUE_TODAY"
DUE_STATUS_OVERDUE = "OVERDUE"
DUE_STATUS_SETTLED = "SETTLED"
DUE_STATUS_REVIEW_REQUIRED = "REVIEW_REQUIRED"
DUE_STATUS_NOT_OPERATIONAL = "NOT_OPERATIONAL"

AGING_1_7 = "1-7"
AGING_8_15 = "8-15"
AGING_16_30 = "16-30"
AGING_31_60 = "31-60"
AGING_61_PLUS = "61+"

AGING_BUCKET_ORDER = (
    AGING_1_7,
    AGING_8_15,
    AGING_16_30,
    AGING_31_60,
    AGING_61_PLUS,
)

AGING_BUCKET_LABELS = {
    AGING_1_7: "1–7 days",
    AGING_8_15: "8–15 days",
    AGING_16_30: "16–30 days",
    AGING_31_60: "31–60 days",
    AGING_61_PLUS: "61+ days",
}

DUE_CATEGORY_ALL = "all"
DUE_CATEGORY_OVERDUE = "overdue"
DUE_CATEGORY_DUE_TODAY = "due_today"
DUE_CATEGORY_UPCOMING = "upcoming"
DUE_CATEGORY_UNSCHEDULED = "unscheduled"
DUE_CATEGORY_REVIEW = "review"

DUE_CATEGORY_CHOICES = (
    (DUE_CATEGORY_ALL, "All Dues"),
    (DUE_CATEGORY_OVERDUE, "Overdue"),
    (DUE_CATEGORY_DUE_TODAY, "Due Today"),
    (DUE_CATEGORY_UPCOMING, "Upcoming"),
    (DUE_CATEGORY_UNSCHEDULED, "Unscheduled"),
    (DUE_CATEGORY_REVIEW, "Review Required"),
)


def business_today(*, as_of: date | datetime | None = None) -> date:
    """Server-side Asia/Kolkata business date (injectable for tests)."""
    if as_of is None:
        return timezone.localdate()
    if isinstance(as_of, datetime):
        if timezone.is_naive(as_of):
            as_of = timezone.make_aware(as_of, BUSINESS_TZ)
        return timezone.localtime(as_of, BUSINESS_TZ).date()
    return as_of


def aging_bucket_for_days(overdue_days: int | None) -> str | None:
    if overdue_days is None or overdue_days <= 0:
        return None
    if overdue_days <= 7:
        return AGING_1_7
    if overdue_days <= 15:
        return AGING_8_15
    if overdue_days <= 30:
        return AGING_16_30
    if overdue_days <= 60:
        return AGING_31_60
    return AGING_61_PLUS


def installment_payment_status(*, original: Decimal, paid: Decimal) -> str:
    original = quantize_money(original)
    paid = quantize_money(paid)
    if original <= ZERO:
        return PAYMENT_STATUS_FULLY_PAID
    if paid <= ZERO:
        return PAYMENT_STATUS_UNPAID
    if paid < original:
        return PAYMENT_STATUS_PARTIALLY_PAID
    return PAYMENT_STATUS_FULLY_PAID


def valid_installment_paid_amount(
    installment: FeeInstallment,
    *,
    prefetched: bool = False,
) -> Decimal:
    """OD01 — sum ACTIVE allocations for POSTED payments on this installment."""
    if prefetched:
        total = ZERO
        for alloc in installment.allocations.all():
            if alloc.status != PaymentAllocationStatus.ACTIVE:
                continue
            payment = alloc.payment
            if payment is None or payment.status != PaymentStatus.POSTED:
                continue
            if payment.admission_id != installment.schedule.admission_id:
                continue
            total += quantize_money(alloc.amount)
        return quantize_money(total)
    return allocated_total_for_installment(installment)


def installment_remaining_amount(
    installment: FeeInstallment,
    *,
    paid: Decimal | None = None,
    allow_overallocation_error: bool = True,
) -> Decimal:
    """OD02 — original minus valid paid. Over-allocation is an integrity anomaly."""
    original = quantize_money(installment.amount)
    paid_amount = (
        quantize_money(paid)
        if paid is not None
        else valid_installment_paid_amount(installment)
    )
    remaining = original - paid_amount
    if remaining < ZERO:
        if allow_overallocation_error:
            raise ValidationError(
                f"Installment {installment.pk} is over-allocated relative to its amount."
            )
        return remaining
    return quantize_money(remaining)


@dataclass(frozen=True)
class InstallmentFinancialView:
    installment: FeeInstallment
    original_amount: Decimal
    paid_amount: Decimal
    remaining_amount: Decimal
    payment_status: str
    due_status: str
    overdue_days: int | None
    aging_bucket: str | None
    integrity_anomaly: bool = False

    @property
    def sequence(self) -> int:
        return self.installment.sequence

    @property
    def due_date(self) -> date:
        return self.installment.due_date

    @property
    def scheduled_amount(self) -> Decimal:
        return self.original_amount

    @property
    def days_overdue(self) -> int | None:
        return self.overdue_days


@dataclass(frozen=True)
class AdmissionDueBreakdown:
    admission_id: int
    agreed_fee: Decimal
    valid_paid: Decimal
    actual_outstanding: Decimal
    schedule: FeeSchedule | None
    schedule_version: int | None
    original_scheduled_amount: Decimal
    valid_installment_allocations: Decimal
    remaining_scheduled_commitments: Decimal
    confirmed_overdue: Decimal
    due_today: Decimal
    upcoming_scheduled: Decimal
    unscheduled_outstanding: Decimal
    review_required_outstanding: Decimal
    review_required: bool
    oldest_overdue_due_date: date | None
    next_upcoming_due_date: date | None
    overdue_installment_count: int
    due_today_installment_count: int
    upcoming_installment_count: int
    settled_installment_count: int
    installments: tuple[InstallmentFinancialView, ...] = ()
    classification_consistent: bool = True
    integrity_exception: bool = False

    @property
    def unscheduled_remaining(self) -> Decimal:
        """Template alias for unscheduled outstanding remainder."""
        return self.unscheduled_outstanding

    def matches_due_category(self, category: str) -> bool:
        if category in ("", DUE_CATEGORY_ALL):
            return self.actual_outstanding > ZERO
        if category == DUE_CATEGORY_OVERDUE:
            return self.confirmed_overdue > ZERO
        if category == DUE_CATEGORY_DUE_TODAY:
            return self.due_today > ZERO
        if category == DUE_CATEGORY_UPCOMING:
            return self.upcoming_scheduled > ZERO
        if category == DUE_CATEGORY_UNSCHEDULED:
            return self.unscheduled_outstanding > ZERO
        if category == DUE_CATEGORY_REVIEW:
            return self.review_required
        return False


@dataclass
class AgingBucketTotals:
    amounts: dict[str, Decimal] = field(
        default_factory=lambda: {k: ZERO for k in AGING_BUCKET_ORDER}
    )
    installment_counts: dict[str, int] = field(
        default_factory=lambda: {k: 0 for k in AGING_BUCKET_ORDER}
    )

    def add(self, bucket: str | None, amount: Decimal) -> None:
        if not bucket:
            return
        self.amounts[bucket] = quantize_money(self.amounts.get(bucket, ZERO) + amount)
        self.installment_counts[bucket] = self.installment_counts.get(bucket, 0) + 1


@dataclass(frozen=True)
class PortfolioDueSummary:
    confirmed_overdue: Decimal
    due_today: Decimal
    upcoming_scheduled: Decimal
    unscheduled_outstanding: Decimal
    review_required_outstanding: Decimal
    overdue_admission_count: int
    due_today_admission_count: int
    upcoming_admission_count: int
    unscheduled_admission_count: int
    review_required_admission_count: int
    aging: AgingBucketTotals
    total_actual_outstanding: Decimal


def _classify_installment_due(
    *,
    remaining: Decimal,
    due_date: date,
    business_date: date,
    schedule_eligible: bool,
    review_required: bool,
    schedule_operational: bool,
) -> tuple[str, int | None, str | None]:
    if remaining <= ZERO:
        return DUE_STATUS_SETTLED, None, None
    if not schedule_operational:
        return DUE_STATUS_NOT_OPERATIONAL, None, None
    if review_required or not schedule_eligible:
        return DUE_STATUS_REVIEW_REQUIRED, None, None
    if due_date > business_date:
        return DUE_STATUS_UPCOMING, None, None
    if due_date == business_date:
        return DUE_STATUS_DUE_TODAY, None, None
    overdue_days = (business_date - due_date).days
    return DUE_STATUS_OVERDUE, overdue_days, aging_bucket_for_days(overdue_days)


def build_installment_financial_view(
    installment: FeeInstallment,
    *,
    business_date: date | None = None,
    schedule_eligible: bool | None = None,
    prefetched: bool = False,
) -> InstallmentFinancialView:
    as_of = business_today(as_of=business_date)
    schedule = installment.schedule
    paid = valid_installment_paid_amount(installment, prefetched=prefetched)
    anomaly = False
    try:
        remaining = installment_remaining_amount(
            installment, paid=paid, allow_overallocation_error=True
        )
    except ValidationError:
        remaining = quantize_money(installment.amount) - paid
        anomaly = True
    payment_status = installment_payment_status(
        original=installment.amount, paid=paid
    )
    eligible = (
        confirmed_overdue_schedule_eligible(schedule)
        if schedule_eligible is None
        else schedule_eligible
    )
    operational = schedule.status == FeeScheduleStatus.ACTIVE
    due_status, overdue_days, bucket = _classify_installment_due(
        remaining=remaining if not anomaly else max(remaining, ZERO),
        due_date=installment.due_date,
        business_date=as_of,
        schedule_eligible=eligible,
        review_required=bool(schedule.review_required),
        schedule_operational=operational,
    )
    if anomaly:
        # Integrity anomaly: do not invent confirmed overdue from negative remaining.
        due_status = DUE_STATUS_REVIEW_REQUIRED if operational else DUE_STATUS_NOT_OPERATIONAL
        overdue_days = None
        bucket = None
    return InstallmentFinancialView(
        installment=installment,
        original_amount=quantize_money(installment.amount),
        paid_amount=paid,
        remaining_amount=remaining,
        payment_status=payment_status,
        due_status=due_status,
        overdue_days=overdue_days,
        aging_bucket=bucket,
        integrity_anomaly=anomaly,
    )


def _financial_summary_for_due(admission, summary: dict | None) -> dict:
    """Prefer caller summary / list annotations over per-admission payment queries."""
    if summary is not None:
        return summary
    if hasattr(admission, "annotated_total_paid") and hasattr(
        admission, "annotated_outstanding"
    ):
        return {
            "agreed_fee": quantize_money(admission.agreed_fee),
            "total_paid": quantize_money(admission.annotated_total_paid),
            "outstanding": quantize_money(admission.annotated_outstanding),
        }
    if hasattr(admission, "annotated_total_paid"):
        paid = quantize_money(admission.annotated_total_paid)
        return {
            "agreed_fee": quantize_money(admission.agreed_fee),
            "total_paid": paid,
            "outstanding": quantize_money(admission.agreed_fee) - paid,
        }
    return admission_financial_summary(admission)


def _recon_fields_from_due_views(
    schedule: FeeSchedule | None,
    views: list[InstallmentFinancialView],
) -> tuple[Decimal, Decimal, Decimal]:
    """Derive schedule recon display fields from installment views (no extra SQL).

    Matches build_reconciliation_summary semantics for original / valid alloc /
    remaining commitments without re-querying payments or allocations.
    """
    if schedule is None:
        return ZERO, ZERO, ZERO
    original = quantize_money(schedule.total_scheduled_amount)
    if not views:
        return original, ZERO, ZERO
    valid_alloc = ZERO
    remaining = ZERO
    for view in views:
        valid_alloc += view.paid_amount
        remaining += max(view.remaining_amount, ZERO)
    return original, quantize_money(valid_alloc), quantize_money(remaining)


def build_admission_due_breakdown(
    admission,
    *,
    business_date: date | None = None,
    schedule=_SCHEDULE_UNSET,
    summary: dict | None = None,
) -> AdmissionDueBreakdown:
    as_of = business_today(as_of=business_date)
    financial = _financial_summary_for_due(admission, summary)
    agreed = quantize_money(financial["agreed_fee"])
    paid = quantize_money(financial["total_paid"])
    outstanding = quantize_money(financial["outstanding"])
    integrity = outstanding < ZERO

    if schedule is _SCHEDULE_UNSET:
        sched = current_operational_schedule(admission)
    else:
        # Explicit None means prefetch already established there is no ACTIVE schedule.
        sched = schedule

    views: list[InstallmentFinancialView] = []
    confirmed_overdue = ZERO
    due_today = ZERO
    upcoming = ZERO
    oldest_overdue: date | None = None
    next_upcoming: date | None = None
    overdue_count = due_today_count = upcoming_count = settled_count = 0
    anomaly = False

    if sched is not None and sched.status == FeeScheduleStatus.ACTIVE:
        eligible = confirmed_overdue_schedule_eligible(sched)
        installments = list(sched.installments.all())
        # Prefetch path supplies allocations; fall back safely if not prefetched.
        prefetched_allocs = bool(
            installments
            and (
                hasattr(installments[0], "_prefetched_objects_cache")
                and "allocations" in getattr(installments[0], "_prefetched_objects_cache", {})
            )
        )
        for inst in installments:
            inst.schedule = sched
            view = build_installment_financial_view(
                inst,
                business_date=as_of,
                schedule_eligible=eligible,
                prefetched=prefetched_allocs,
            )
            views.append(view)
            if view.integrity_anomaly:
                anomaly = True
            if view.due_status == DUE_STATUS_SETTLED:
                settled_count += 1
            elif view.due_status == DUE_STATUS_OVERDUE:
                confirmed_overdue += view.remaining_amount
                overdue_count += 1
                if oldest_overdue is None or inst.due_date < oldest_overdue:
                    oldest_overdue = inst.due_date
            elif view.due_status == DUE_STATUS_DUE_TODAY:
                due_today += view.remaining_amount
                due_today_count += 1
            elif view.due_status == DUE_STATUS_UPCOMING:
                upcoming += view.remaining_amount
                upcoming_count += 1
                if next_upcoming is None or inst.due_date < next_upcoming:
                    next_upcoming = inst.due_date

    original_scheduled, valid_alloc, remaining_scheduled = _recon_fields_from_due_views(
        sched if (sched is not None and sched.status == FeeScheduleStatus.ACTIVE) else None,
        views,
    )

    review_required = bool(sched and sched.review_required)
    if review_required:
        # OD10 / OD24 — exclude disputed commitments from confirmed categories.
        confirmed_overdue = ZERO
        due_today = ZERO
        upcoming = ZERO
        oldest_overdue = None
        next_upcoming = None
        overdue_count = due_today_count = upcoming_count = 0
        review_outstanding = max(outstanding, ZERO)
        unscheduled = ZERO
    elif sched is None or sched.status != FeeScheduleStatus.ACTIVE:
        review_outstanding = ZERO
        unscheduled = max(outstanding, ZERO)
        confirmed_overdue = due_today = upcoming = ZERO
    else:
        review_outstanding = ZERO
        scheduled_remaining = confirmed_overdue + due_today + upcoming
        unscheduled = quantize_money(max(outstanding - scheduled_remaining, ZERO))

    confirmed_overdue = quantize_money(confirmed_overdue)
    due_today = quantize_money(due_today)
    upcoming = quantize_money(upcoming)
    unscheduled = quantize_money(unscheduled)
    review_outstanding = quantize_money(review_outstanding)

    parts = confirmed_overdue + due_today + upcoming + unscheduled + review_outstanding
    consistent = (not integrity) and (not anomaly) and (
        parts == max(outstanding, ZERO) or outstanding <= ZERO and parts == ZERO
    )

    return AdmissionDueBreakdown(
        admission_id=admission.pk,
        agreed_fee=agreed,
        valid_paid=paid,
        actual_outstanding=outstanding,
        schedule=sched,
        schedule_version=getattr(sched, "version", None),
        original_scheduled_amount=original_scheduled,
        valid_installment_allocations=valid_alloc,
        remaining_scheduled_commitments=remaining_scheduled,
        confirmed_overdue=confirmed_overdue,
        due_today=due_today,
        upcoming_scheduled=upcoming,
        unscheduled_outstanding=unscheduled,
        review_required_outstanding=review_outstanding,
        review_required=review_required,
        oldest_overdue_due_date=oldest_overdue,
        next_upcoming_due_date=next_upcoming,
        overdue_installment_count=overdue_count,
        due_today_installment_count=due_today_count,
        upcoming_installment_count=upcoming_count,
        settled_installment_count=settled_count,
        installments=tuple(views),
        classification_consistent=consistent,
        integrity_exception=integrity or anomaly,
    )


def prefetch_schedules_for_dues(admissions):
    """Attach ACTIVE schedules with installments/allocations for due calculations."""
    admission_list = list(admissions)
    if not admission_list:
        return admission_list
    ids = [a.pk for a in admission_list]
    alloc_qs = PaymentAllocation.objects.select_related("payment").order_by("id")
    schedules = (
        FeeSchedule.objects.filter(
            admission_id__in=ids,
            status=FeeScheduleStatus.ACTIVE,
        )
        .prefetch_related(
            Prefetch(
                "installments",
                queryset=FeeInstallment.objects.order_by(
                    "due_date", "sequence", "id"
                ).prefetch_related(Prefetch("allocations", queryset=alloc_qs)),
            )
        )
        .order_by("admission_id", "-version", "-id")
    )
    by_admission: dict[int, FeeSchedule] = {}
    for schedule in schedules:
        by_admission.setdefault(schedule.admission_id, schedule)
    for admission in admission_list:
        admission._dues_active_schedule = by_admission.get(admission.pk)
    return admission_list


def attach_due_breakdowns(
    admissions,
    *,
    business_date: date | None = None,
) -> list[AdmissionDueBreakdown]:
    as_of = business_today(as_of=business_date)
    rows = prefetch_schedules_for_dues(admissions)
    out: list[AdmissionDueBreakdown] = []
    for admission in rows:
        # Always pass resolved schedule (None = no ACTIVE schedule) to avoid
        # a second current_operational_schedule lookup per admission.
        schedule = getattr(admission, "_dues_active_schedule", None)
        if hasattr(admission, "annotated_total_paid"):
            paid = quantize_money(admission.annotated_total_paid)
            if hasattr(admission, "annotated_outstanding"):
                outstanding = quantize_money(admission.annotated_outstanding)
            else:
                outstanding = quantize_money(admission.agreed_fee) - paid
            summary = {
                "agreed_fee": quantize_money(admission.agreed_fee),
                "total_paid": paid,
                "outstanding": outstanding,
            }
        else:
            summary = admission_financial_summary(admission)
        breakdown = build_admission_due_breakdown(
            admission,
            business_date=as_of,
            schedule=schedule,
            summary=summary,
        )
        admission.due_breakdown = breakdown
        out.append(breakdown)
    return out


def aggregate_portfolio_due_summary(
    admissions,
    *,
    business_date: date | None = None,
) -> PortfolioDueSummary:
    """Summarize scheduled-due categories for an authorized admission iterable.

    ``admissions`` should be the authorized pending-fee population (positive
    outstanding). Review-required outstanding/count are taken from the full
    review-required population (includes zero-outstanding reviews).
    """
    as_of = business_today(as_of=business_date)
    breakdowns = attach_due_breakdowns(admissions, business_date=as_of)
    aging = AgingBucketTotals()
    confirmed = due_today = upcoming = unscheduled = ZERO
    overdue_adm = due_adm = up_adm = unsched_adm = 0
    total_outstanding = ZERO
    pending_review_ids = set()

    for b in breakdowns:
        total_outstanding += max(b.actual_outstanding, ZERO)
        confirmed += b.confirmed_overdue
        due_today += b.due_today
        upcoming += b.upcoming_scheduled
        unscheduled += b.unscheduled_outstanding
        if b.review_required:
            pending_review_ids.add(b.admission_id)
        if b.confirmed_overdue > ZERO:
            overdue_adm += 1
        if b.due_today > ZERO:
            due_adm += 1
        if b.upcoming_scheduled > ZERO:
            up_adm += 1
        if b.unscheduled_outstanding > ZERO:
            unsched_adm += 1
        for view in b.installments:
            if view.due_status == DUE_STATUS_OVERDUE and view.aging_bucket:
                aging.add(view.aging_bucket, view.remaining_amount)

    from .fee_dues import review_required_schedule_queryset

    # Full review-required population (includes zero-outstanding Fully Paid).
    # Reuse pending breakdowns already computed; prefetch only the remainder.
    review_rows = list(review_required_schedule_queryset())
    review_amt = ZERO
    pending_review_breakdowns = {
        b.admission_id: b for b in breakdowns if b.review_required
    }
    missing_review = []
    for admission in review_rows:
        existing = pending_review_breakdowns.get(admission.pk)
        if existing is not None:
            review_amt += existing.review_required_outstanding
        else:
            missing_review.append(admission)
    if missing_review:
        for b in attach_due_breakdowns(missing_review, business_date=as_of):
            review_amt += b.review_required_outstanding

    return PortfolioDueSummary(
        confirmed_overdue=quantize_money(confirmed),
        due_today=quantize_money(due_today),
        upcoming_scheduled=quantize_money(upcoming),
        unscheduled_outstanding=quantize_money(unscheduled),
        review_required_outstanding=quantize_money(review_amt),
        overdue_admission_count=overdue_adm,
        due_today_admission_count=due_adm,
        upcoming_admission_count=up_adm,
        unscheduled_admission_count=unsched_adm,
        review_required_admission_count=len(review_rows),
        aging=aging,
        total_actual_outstanding=quantize_money(total_outstanding),
    )


def filter_admissions_by_due_category(
    admissions,
    category: str,
    *,
    business_date: date | None = None,
) -> list:
    """Filter admissions by due category. Review uses the review-required population."""
    from .fee_dues import review_required_schedule_queryset

    as_of = business_today(as_of=business_date)
    category = (category or DUE_CATEGORY_ALL).strip().lower()
    if category == DUE_CATEGORY_REVIEW:
        return list(review_required_schedule_queryset())

    rows = list(admissions)
    attach_due_breakdowns(rows, business_date=as_of)
    if category in ("", DUE_CATEGORY_ALL):
        return [a for a in rows if a.due_breakdown.actual_outstanding > ZERO]
    return [a for a in rows if a.due_breakdown.matches_due_category(category)]


def sort_admissions_for_overdue(admissions) -> list:
    """Oldest unpaid confirmed overdue due date, then admission id."""
    def key(admission):
        b = getattr(admission, "due_breakdown", None)
        due = b.oldest_overdue_due_date if b else None
        return (due or date.max, admission.pk)

    return sorted(admissions, key=key)
