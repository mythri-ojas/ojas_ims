"""Recurring expense templates, occurrences, and manual generation (P018-B5)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.core.centre_memberships import (
    require_centre_access,
    scope_queryset_by_centre,
)
from apps.core.models import Centre
from common.permissions import (
    can_create_recurring_expenses,
    can_generate_recurring_expense,
    can_manage_recurring_expense_config,
    can_skip_recurring_occurrence,
    can_view_recurring_expenses,
)

from .expenses import (
    ZERO,
    _require_active_category,
    _snapshot_category,
    _snapshot_centre,
    create_expense_draft,
)
from .fee_followups import business_today
from .models import (
    Expense,
    ExpenseCategory,
    RecurringExpense,
    RecurringExpenseChangeHistory,
    RecurringExpenseOccurrence,
    RecurringExpenseSequence,
)
from .recurring_schedule import (
    SchedulePeriod,
    first_due_on_or_after,
    iter_schedule_periods,
    next_due_after,
    preview_schedule,
    quantize_money,
)

logger = logging.getLogger(__name__)

UPCOMING_WINDOW_DAYS = 30
OCCURRENCE_LOOKBACK_YEARS = 5
OCCURRENCE_MAX_COMPUTE = 400


class DueClassification:
    OVERDUE = "OVERDUE"
    DUE_TODAY = "DUE_TODAY"
    UPCOMING = "UPCOMING"
    NONE = "NONE"


@dataclass(frozen=True)
class VirtualOccurrence:
    recurring: RecurringExpense
    series_index: int
    period_key: str
    due_date: date
    expected_amount: Decimal | None
    status: str
    materialized: RecurringExpenseOccurrence | None
    due_classification: str
    eligible: bool
    ineligibility_reason: str = ""


def emit_recurring_audit(*, event: str, recurring: RecurringExpense, user, metadata: dict | None = None):
    meta = metadata or {}
    logger.info(
        "recurring_expense_audit event=%s recurring_id=%s number=%s centre_id=%s "
        "actor_id=%s meta_keys=%s",
        event,
        recurring.pk,
        recurring.recurring_number,
        recurring.centre_id,
        getattr(user, "pk", None),
        sorted(meta.keys()),
    )


def allocate_recurring_number(*, when: date | None = None) -> str:
    """Allocate next REC-YYYY-#### under row lock. Call inside an open transaction."""
    day = when or business_today()
    year = day.year
    seq = (
        RecurringExpenseSequence.objects.select_for_update(of=("self",))
        .filter(year=year)
        .first()
    )
    if seq is None:
        try:
            RecurringExpenseSequence.objects.create(year=year, next_value=1)
        except IntegrityError:
            pass
        seq = RecurringExpenseSequence.objects.select_for_update(of=("self",)).get(year=year)
    if seq.next_value < 1:
        raise ValidationError("Recurring expense sequence next_value is invalid.")
    value = int(seq.next_value)
    width = 4 if value <= 9999 else len(str(value))
    number = f"REC-{year}-{value:0{width}d}"
    if RecurringExpense.objects.filter(recurring_number=number).exists():
        raise ValidationError(
            f"Recurring expense number {number} already exists; refusing allocation."
        )
    seq.next_value = value + 1
    seq.save(update_fields=["next_value", "updated_at"])
    return number


def get_scoped_recurring_expenses(user):
    if not can_view_recurring_expenses(user):
        return RecurringExpense.objects.none()
    qs = RecurringExpense.objects.select_related(
        "centre",
        "category",
        "created_by",
        "updated_by",
    )
    return scope_queryset_by_centre(qs, user, field="centre_id")


def can_access_recurring_expense(user, recurring: RecurringExpense) -> bool:
    if recurring is None or not can_view_recurring_expenses(user):
        return False
    from apps.core.centre_memberships import can_access_centre

    return can_access_centre(user, recurring.centre, allow_inactive_historical=True)


def _require_active_centre(centre: Centre) -> Centre:
    if not centre.is_active:
        raise ValidationError("Centre is inactive.")
    return centre


def _config_snapshot(recurring: RecurringExpense) -> dict:
    return {
        "title": recurring.title,
        "description": recurring.description,
        "vendor_name": recurring.vendor_name,
        "vendor_contact": recurring.vendor_contact,
        "category_id": recurring.category_id,
        "amount_type": recurring.amount_type,
        "expected_amount": str(recurring.expected_amount)
        if recurring.expected_amount is not None
        else None,
        "frequency": recurring.frequency,
        "custom_interval_days": recurring.custom_interval_days,
        "schedule_anchor_date": recurring.schedule_anchor_date.isoformat(),
        "start_date": recurring.start_date.isoformat(),
        "end_date": recurring.end_date.isoformat() if recurring.end_date else None,
        "status": recurring.status,
        "next_due_date": recurring.next_due_date.isoformat()
        if recurring.next_due_date
        else None,
    }


def _append_history(
    *,
    recurring: RecurringExpense,
    event_type: str,
    actor,
    reason: str = "",
    from_status: str = "",
    to_status: str = "",
    pause_start_date: date | None = None,
    pause_end_date: date | None = None,
    config_before: dict | None = None,
    config_after: dict | None = None,
    idempotency_key: str | None = None,
) -> RecurringExpenseChangeHistory:
    return RecurringExpenseChangeHistory.objects.create(
        recurring=recurring,
        event_type=event_type,
        actor=actor,
        reason=(reason or "").strip(),
        from_status=from_status or "",
        to_status=to_status or "",
        pause_start_date=pause_start_date,
        pause_end_date=pause_end_date,
        config_before=config_before or {},
        config_after=config_after or {},
        idempotency_key=idempotency_key,
    )


def _normalize_template_fields(fields: dict) -> dict:
    data = dict(fields)
    title = (data.get("title") or "").strip()
    if not title:
        raise ValidationError({"title": "Title is required."})
    vendor_name = (data.get("vendor_name") or "").strip()
    if not vendor_name:
        raise ValidationError({"vendor_name": "Vendor name is required."})
    amount_type = data.get("amount_type") or RecurringExpense.AmountType.FIXED
    if amount_type not in RecurringExpense.AmountType.values:
        raise ValidationError({"amount_type": "Invalid amount type."})
    frequency = data.get("frequency")
    if frequency not in RecurringExpense.Frequency.values:
        raise ValidationError({"frequency": "Invalid frequency."})
    custom_interval_days = data.get("custom_interval_days")
    if frequency == RecurringExpense.Frequency.CUSTOM:
        try:
            custom_interval_days = int(custom_interval_days)
        except (TypeError, ValueError):
            raise ValidationError(
                {"custom_interval_days": "Custom interval must be a positive integer."}
            )
        if custom_interval_days < 1:
            raise ValidationError(
                {"custom_interval_days": "Custom interval must be a positive integer."}
            )
    else:
        custom_interval_days = None

    expected_amount = quantize_money(data.get("expected_amount"))
    if amount_type == RecurringExpense.AmountType.FIXED:
        if expected_amount is None or expected_amount < Decimal("0.01"):
            raise ValidationError(
                {"expected_amount": "Expected amount is required for fixed templates."}
            )
    elif expected_amount is not None and expected_amount < Decimal("0.01"):
        raise ValidationError(
            {"expected_amount": "Expected amount must be at least 0.01 when provided."}
        )

    start_date = data.get("start_date")
    schedule_anchor_date = data.get("schedule_anchor_date") or start_date
    end_date = data.get("end_date")
    if not isinstance(start_date, date):
        raise ValidationError({"start_date": "Start date is required."})
    if not isinstance(schedule_anchor_date, date):
        raise ValidationError({"schedule_anchor_date": "Schedule anchor date is required."})
    if end_date is not None and not isinstance(end_date, date):
        raise ValidationError({"end_date": "Invalid end date."})
    if end_date is not None and end_date < start_date:
        raise ValidationError({"end_date": "End date cannot be before start date."})

    return {
        "title": title,
        "description": (data.get("description") or "").strip(),
        "vendor_name": vendor_name,
        "vendor_contact": (data.get("vendor_contact") or "").strip(),
        "amount_type": amount_type,
        "expected_amount": expected_amount,
        "frequency": frequency,
        "custom_interval_days": custom_interval_days,
        "schedule_anchor_date": schedule_anchor_date,
        "start_date": start_date,
        "end_date": end_date,
    }


def compute_next_due_date(recurring: RecurringExpense, *, today: date | None = None) -> date | None:
    today = today or business_today()
    eligible = list_eligible_virtual_occurrences(
        recurring,
        today=today,
        upcoming_days=UPCOMING_WINDOW_DAYS,
        include_overdue=True,
    )
    if not eligible:
        # Look slightly further for next planning date.
        future = list_schedule_with_materialized(
            recurring,
            today=today,
            until_date=today + timedelta(days=366),
        )
        pending = [
            v
            for v in future
            if v.status == RecurringExpenseOccurrence.Status.PENDING and v.eligible
        ]
        return pending[0].due_date if pending else None
    return eligible[0].due_date


def _pause_intervals(recurring: RecurringExpense) -> list[tuple[date, date | None]]:
    """Return open/closed pause intervals as (start_date, end_date_or_None)."""
    pause_types = {
        RecurringExpenseChangeHistory.EventType.PAUSED,
        RecurringExpenseChangeHistory.EventType.RESUMED,
    }
    # Prefer prefetched change_history when available to avoid N+1.
    cache = getattr(recurring, "_prefetched_objects_cache", {})
    if "change_history" in cache:
        events = sorted(
            (e for e in recurring.change_history.all() if e.event_type in pause_types),
            key=lambda e: (e.acted_at, e.pk or 0),
        )
    else:
        events = list(
            recurring.change_history.filter(event_type__in=pause_types).order_by(
                "acted_at", "id"
            )
        )
    intervals: list[tuple[date, date | None]] = []
    open_start: date | None = None
    for event in events:
        if event.event_type == RecurringExpenseChangeHistory.EventType.PAUSED:
            open_start = event.pause_start_date or event.acted_at.date()
        elif event.event_type == RecurringExpenseChangeHistory.EventType.RESUMED and open_start:
            end = event.pause_end_date or event.acted_at.date()
            intervals.append((open_start, end))
            open_start = None
    if open_start is not None:
        intervals.append((open_start, None))
    elif recurring.status == RecurringExpense.Status.PAUSED:
        # Defensive: status paused without history interval.
        intervals.append((business_today(), None))
    return intervals


def _due_in_pause(due: date, intervals: list[tuple[date, date | None]]) -> bool:
    for start, end in intervals:
        if due < start:
            continue
        if end is None or due <= end:
            return True
    return False


def classify_due(due: date, *, today: date) -> str:
    if due < today:
        return DueClassification.OVERDUE
    if due == today:
        return DueClassification.DUE_TODAY
    if due <= today + timedelta(days=UPCOMING_WINDOW_DAYS):
        return DueClassification.UPCOMING
    return DueClassification.NONE


def list_schedule_with_materialized(
    recurring: RecurringExpense,
    *,
    today: date | None = None,
    until_date: date | None = None,
    max_periods: int = OCCURRENCE_MAX_COMPUTE,
) -> list[VirtualOccurrence]:
    today = today or business_today()
    lookback_start = max(
        recurring.start_date,
        date(today.year - OCCURRENCE_LOOKBACK_YEARS, 1, 1),
    )
    until = until_date or (today + timedelta(days=UPCOMING_WINDOW_DAYS))
    if recurring.end_date and until > recurring.end_date:
        until = recurring.end_date

    periods = iter_schedule_periods(
        start_date=recurring.start_date,
        schedule_anchor_date=recurring.schedule_anchor_date,
        frequency=recurring.frequency,
        custom_interval_days=recurring.custom_interval_days,
        end_date=recurring.end_date,
        until_date=until,
        max_periods=max_periods,
    )
    # Keep overdue history even when until is near-term: include from lookback.
    if lookback_start < recurring.start_date:
        lookback_start = recurring.start_date
    if periods and periods[0].due_date > lookback_start:
        periods = iter_schedule_periods(
            start_date=recurring.start_date,
            schedule_anchor_date=recurring.schedule_anchor_date,
            frequency=recurring.frequency,
            custom_interval_days=recurring.custom_interval_days,
            end_date=recurring.end_date,
            until_date=until,
            max_periods=max_periods,
        )

    materialized = {
        occ.period_key: occ
        for occ in recurring.occurrences.all()
    }
    # Prefer series_index map for due-date revisions.
    by_index = {occ.series_index: occ for occ in recurring.occurrences.all()}
    pause_intervals = _pause_intervals(recurring)
    results: list[VirtualOccurrence] = []
    for period in periods:
        if period.due_date < lookback_start and period.period_key not in materialized:
            # Still include if overdue relative to today and ungenerated.
            if period.due_date >= today or period.series_index in by_index:
                pass
            elif period.due_date < today:
                pass
            else:
                continue
        occ = by_index.get(period.series_index) or materialized.get(period.period_key)
        due = occ.due_date if occ is not None else period.due_date
        status = occ.status if occ is not None else RecurringExpenseOccurrence.Status.PENDING
        paused = _due_in_pause(due, pause_intervals)
        eligible = (
            status == RecurringExpenseOccurrence.Status.PENDING
            and recurring.status == RecurringExpense.Status.ACTIVE
            and not paused
            and (recurring.end_date is None or due <= recurring.end_date)
        )
        reason = ""
        if status != RecurringExpenseOccurrence.Status.PENDING:
            reason = f"Occurrence is {status.lower()}."
        elif recurring.status != RecurringExpense.Status.ACTIVE:
            reason = f"Template is {recurring.status.lower()}."
        elif paused:
            reason = "Due date falls within a paused interval."
        results.append(
            VirtualOccurrence(
                recurring=recurring,
                series_index=period.series_index,
                period_key=period.period_key,
                due_date=due,
                expected_amount=(
                    occ.expected_amount_snapshot
                    if occ is not None
                    else recurring.expected_amount
                ),
                status=status,
                materialized=occ,
                due_classification=classify_due(due, today=today),
                eligible=eligible,
                ineligibility_reason=reason,
            )
        )
    return results


def list_eligible_virtual_occurrences(
    recurring: RecurringExpense,
    *,
    today: date | None = None,
    upcoming_days: int = UPCOMING_WINDOW_DAYS,
    include_overdue: bool = True,
) -> list[VirtualOccurrence]:
    today = today or business_today()
    until = today + timedelta(days=upcoming_days)
    items = list_schedule_with_materialized(recurring, today=today, until_date=until)
    out = []
    for item in items:
        if not item.eligible:
            continue
        if item.due_date < today and not include_overdue:
            continue
        if item.due_date > until:
            continue
        out.append(item)
    return out


def refresh_next_due_date(recurring: RecurringExpense, *, today: date | None = None) -> RecurringExpense:
    recurring.next_due_date = compute_next_due_date(recurring, today=today)
    recurring.save(update_fields=["next_due_date", "updated_at"])
    return recurring


@transaction.atomic
def create_recurring_expense(*, actor, centre: Centre, category: ExpenseCategory, **fields) -> RecurringExpense:
    if not can_create_recurring_expenses(actor):
        raise ValidationError("You do not have permission to create recurring expenses.")
    normalized = _normalize_template_fields(fields)
    locked_centre = Centre.objects.select_for_update().get(pk=centre.pk)
    require_centre_access(actor, locked_centre)
    _require_active_centre(locked_centre)
    locked_category = _require_active_category(category)

    number = allocate_recurring_number()
    first_due = first_due_on_or_after(
        start_date=normalized["start_date"],
        schedule_anchor_date=normalized["schedule_anchor_date"],
        frequency=normalized["frequency"],
        custom_interval_days=normalized["custom_interval_days"],
    )
    recurring = RecurringExpense(
        recurring_number=number,
        centre=locked_centre,
        category=locked_category,
        status=RecurringExpense.Status.ACTIVE,
        next_due_date=first_due,
        created_by=actor,
        updated_by=actor,
        **_snapshot_centre(locked_centre),
        **_snapshot_category(locked_category),
        **normalized,
    )
    recurring.full_clean()
    recurring.save()
    _append_history(
        recurring=recurring,
        event_type=RecurringExpenseChangeHistory.EventType.CREATED,
        actor=actor,
        reason="Template created",
        to_status=RecurringExpense.Status.ACTIVE,
        config_after=_config_snapshot(recurring),
    )
    emit_recurring_audit(event="created", recurring=recurring, user=actor)
    return recurring


CONFIG_REASON_FIELDS = {
    "expected_amount",
    "frequency",
    "custom_interval_days",
    "schedule_anchor_date",
    "start_date",
    "end_date",
}


@transaction.atomic
def revise_recurring_expense(
    *,
    actor,
    recurring: RecurringExpense,
    reason: str,
    centre: Centre | None = None,
    category: ExpenseCategory | None = None,
    **fields,
) -> RecurringExpense:
    if not can_manage_recurring_expense_config(actor):
        raise ValidationError("You do not have permission to revise recurring templates.")
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "A meaningful reason is required for configuration changes."})

    locked = (
        RecurringExpense.objects.select_for_update()
        .select_related("centre", "category")
        .get(pk=recurring.pk)
    )
    Centre.objects.select_for_update().get(pk=locked.centre_id)
    require_centre_access(actor, locked.centre)
    if locked.status == RecurringExpense.Status.RETIRED:
        raise ValidationError("Retired templates cannot be revised.")

    before = _config_snapshot(locked)
    payload = {
        "title": fields.get("title", locked.title),
        "description": fields.get("description", locked.description),
        "vendor_name": fields.get("vendor_name", locked.vendor_name),
        "vendor_contact": fields.get("vendor_contact", locked.vendor_contact),
        "amount_type": fields.get("amount_type", locked.amount_type),
        "expected_amount": fields.get("expected_amount", locked.expected_amount),
        "frequency": fields.get("frequency", locked.frequency),
        "custom_interval_days": fields.get(
            "custom_interval_days", locked.custom_interval_days
        ),
        "schedule_anchor_date": fields.get(
            "schedule_anchor_date", locked.schedule_anchor_date
        ),
        "start_date": fields.get("start_date", locked.start_date),
        "end_date": fields.get("end_date", locked.end_date),
    }
    normalized = _normalize_template_fields(payload)

    needs_reason_fields = False
    for key in CONFIG_REASON_FIELDS:
        if before.get(key if key != "expected_amount" else "expected_amount") != (
            str(normalized["expected_amount"])
            if key == "expected_amount" and normalized["expected_amount"] is not None
            else (
                normalized[key].isoformat()
                if key in {"schedule_anchor_date", "start_date"} and normalized[key]
                else (
                    normalized["end_date"].isoformat()
                    if key == "end_date" and normalized["end_date"]
                    else normalized.get(key)
                )
            )
        ):
            # Compare via snapshot after apply instead.
            needs_reason_fields = True
            break

    locked_centre = locked.centre
    if centre is not None and centre.pk != locked.centre_id:
        raise ValidationError({"centre": "Centre cannot be changed after creation."})
    locked_category = locked.category
    if category is not None:
        locked_category = _require_active_category(category)

    for key, value in normalized.items():
        setattr(locked, key, value)
    locked.category = locked_category
    locked.updated_by = actor
    for k, v in _snapshot_category(locked_category).items():
        setattr(locked, k, v)
    locked.full_clean()
    locked.save()

    after = _config_snapshot(locked)
    if before == after:
        raise ValidationError("No configuration changes detected.")

    meaningful = any(
        before.get(k) != after.get(k)
        for k in (
            "expected_amount",
            "frequency",
            "custom_interval_days",
            "schedule_anchor_date",
            "start_date",
            "end_date",
            "amount_type",
        )
    )
    if meaningful and not reason:
        raise ValidationError({"reason": "A meaningful reason is required."})

    # Due-date revisions for future PENDING materialized rows only.
    # Already-due ungenerated periods must remain visible: do not delete PENDING overdue.
    today = business_today()
    for occ in locked.occurrences.select_for_update().filter(
        status=RecurringExpenseOccurrence.Status.PENDING,
        due_date__gt=today,
    ):
        # Recompute due for same series_index under new schedule.
        periods = iter_schedule_periods(
            start_date=locked.start_date,
            schedule_anchor_date=locked.schedule_anchor_date,
            frequency=locked.frequency,
            custom_interval_days=locked.custom_interval_days,
            end_date=locked.end_date,
            max_periods=occ.series_index + 1,
        )
        if len(periods) > occ.series_index:
            new_due = periods[occ.series_index].due_date
            if new_due != occ.due_date:
                occ.due_date = new_due
                occ.expected_amount_snapshot = locked.expected_amount
                occ.save(
                    update_fields=[
                        "due_date",
                        "expected_amount_snapshot",
                        "updated_at",
                    ]
                )

    refresh_next_due_date(locked, today=today)
    _append_history(
        recurring=locked,
        event_type=RecurringExpenseChangeHistory.EventType.CONFIG_REVISED,
        actor=actor,
        reason=reason,
        from_status=before.get("status", ""),
        to_status=locked.status,
        config_before=before,
        config_after=_config_snapshot(locked),
    )
    emit_recurring_audit(
        event="config_revised",
        recurring=locked,
        user=actor,
        metadata={"reason_present": True},
    )
    return locked


@transaction.atomic
def pause_recurring_expense(*, actor, recurring: RecurringExpense, reason: str) -> RecurringExpense:
    if not can_manage_recurring_expense_config(actor):
        raise ValidationError("You do not have permission to pause recurring templates.")
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Pause reason is required."})
    locked = RecurringExpense.objects.select_for_update().select_related("centre").get(
        pk=recurring.pk
    )
    Centre.objects.select_for_update().get(pk=locked.centre_id)
    require_centre_access(actor, locked.centre)
    if locked.status != RecurringExpense.Status.ACTIVE:
        raise ValidationError("Only active templates can be paused.")
    today = business_today()
    before = locked.status
    locked.status = RecurringExpense.Status.PAUSED
    locked.updated_by = actor
    locked.save(update_fields=["status", "updated_by", "updated_at"])
    _append_history(
        recurring=locked,
        event_type=RecurringExpenseChangeHistory.EventType.PAUSED,
        actor=actor,
        reason=reason,
        from_status=before,
        to_status=locked.status,
        pause_start_date=today,
        config_before={"status": before},
        config_after={"status": locked.status},
    )
    refresh_next_due_date(locked, today=today)
    emit_recurring_audit(event="paused", recurring=locked, user=actor)
    return locked


@transaction.atomic
def resume_recurring_expense(*, actor, recurring: RecurringExpense, reason: str) -> RecurringExpense:
    if not can_manage_recurring_expense_config(actor):
        raise ValidationError("You do not have permission to resume recurring templates.")
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Resume reason is required."})
    locked = RecurringExpense.objects.select_for_update().select_related("centre").get(
        pk=recurring.pk
    )
    Centre.objects.select_for_update().get(pk=locked.centre_id)
    require_centre_access(actor, locked.centre)
    if locked.status != RecurringExpense.Status.PAUSED:
        raise ValidationError("Only paused templates can be resumed.")
    today = business_today()
    before = locked.status
    locked.status = RecurringExpense.Status.ACTIVE
    locked.updated_by = actor
    locked.save(update_fields=["status", "updated_by", "updated_at"])
    _append_history(
        recurring=locked,
        event_type=RecurringExpenseChangeHistory.EventType.RESUMED,
        actor=actor,
        reason=reason,
        from_status=before,
        to_status=locked.status,
        pause_end_date=today,
        config_before={"status": before},
        config_after={"status": locked.status},
    )
    # Do not silently backfill paused periods — they remain ineligible via pause intervals.
    refresh_next_due_date(locked, today=today)
    emit_recurring_audit(event="resumed", recurring=locked, user=actor)
    return locked


@transaction.atomic
def retire_recurring_expense(*, actor, recurring: RecurringExpense, reason: str) -> RecurringExpense:
    if not can_manage_recurring_expense_config(actor):
        raise ValidationError("You do not have permission to retire recurring templates.")
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Retirement reason is required."})
    locked = RecurringExpense.objects.select_for_update().select_related("centre").get(
        pk=recurring.pk
    )
    Centre.objects.select_for_update().get(pk=locked.centre_id)
    require_centre_access(actor, locked.centre)
    if locked.status == RecurringExpense.Status.RETIRED:
        raise ValidationError("Template is already retired.")
    before = locked.status
    locked.status = RecurringExpense.Status.RETIRED
    locked.updated_by = actor
    locked.next_due_date = None
    locked.save(update_fields=["status", "updated_by", "next_due_date", "updated_at"])
    _append_history(
        recurring=locked,
        event_type=RecurringExpenseChangeHistory.EventType.RETIRED,
        actor=actor,
        reason=reason,
        from_status=before,
        to_status=locked.status,
    )
    emit_recurring_audit(event="retired", recurring=locked, user=actor)
    return locked


def _get_or_materialize_occurrence(
    *,
    recurring: RecurringExpense,
    virtual: VirtualOccurrence,
) -> RecurringExpenseOccurrence:
    if virtual.materialized is not None:
        return (
            RecurringExpenseOccurrence.objects.select_for_update()
            .select_related("expense", "recurring")
            .get(pk=virtual.materialized.pk)
        )
    try:
        occ = RecurringExpenseOccurrence.objects.create(
            recurring=recurring,
            period_key=virtual.period_key,
            series_index=virtual.series_index,
            due_date=virtual.due_date,
            original_due_date=virtual.due_date,
            expected_amount_snapshot=virtual.expected_amount,
            status=RecurringExpenseOccurrence.Status.PENDING,
        )
    except IntegrityError:
        occ = RecurringExpenseOccurrence.objects.select_for_update().get(
            recurring=recurring,
            period_key=virtual.period_key,
        )
    return (
        RecurringExpenseOccurrence.objects.select_for_update()
        .select_related("expense", "recurring")
        .get(pk=occ.pk)
    )


def find_virtual_occurrence(
    recurring: RecurringExpense,
    *,
    period_key: str | None = None,
    series_index: int | None = None,
    today: date | None = None,
) -> VirtualOccurrence:
    today = today or business_today()
    # Bound far enough to include historical overdue.
    until = today + timedelta(days=366)
    items = list_schedule_with_materialized(recurring, today=today, until_date=until)
    for item in items:
        if period_key is not None and item.period_key == period_key:
            return item
        if series_index is not None and item.series_index == series_index:
            return item
    # Also search materialized-only outliers.
    if period_key:
        occ = recurring.occurrences.filter(period_key=period_key).first()
        if occ:
            return VirtualOccurrence(
                recurring=recurring,
                series_index=occ.series_index,
                period_key=occ.period_key,
                due_date=occ.due_date,
                expected_amount=occ.expected_amount_snapshot,
                status=occ.status,
                materialized=occ,
                due_classification=classify_due(occ.due_date, today=today),
                eligible=occ.status == RecurringExpenseOccurrence.Status.PENDING
                and recurring.status == RecurringExpense.Status.ACTIVE,
            )
    raise ValidationError("Occurrence period was not found.")


@transaction.atomic
def skip_recurring_occurrence(
    *,
    actor,
    recurring: RecurringExpense,
    reason: str,
    period_key: str | None = None,
    series_index: int | None = None,
) -> RecurringExpenseOccurrence:
    if not can_skip_recurring_occurrence(actor):
        raise ValidationError("You do not have permission to skip occurrences.")
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "Skip reason is required."})

    locked = RecurringExpense.objects.select_for_update().select_related("centre").get(
        pk=recurring.pk
    )
    Centre.objects.select_for_update().get(pk=locked.centre_id)
    require_centre_access(actor, locked.centre)

    virtual = find_virtual_occurrence(
        locked, period_key=period_key, series_index=series_index
    )
    if virtual.status == RecurringExpenseOccurrence.Status.GENERATED:
        raise ValidationError("Generated occurrences cannot be skipped.")
    if virtual.status == RecurringExpenseOccurrence.Status.SKIPPED:
        raise ValidationError("Occurrence is already skipped.")

    occ = _get_or_materialize_occurrence(recurring=locked, virtual=virtual)
    if occ.status == RecurringExpenseOccurrence.Status.GENERATED:
        raise ValidationError("Generated occurrences cannot be skipped.")
    if occ.status == RecurringExpenseOccurrence.Status.SKIPPED:
        return occ

    occ.status = RecurringExpenseOccurrence.Status.SKIPPED
    occ.skip_reason = reason
    occ.skipped_by = actor
    occ.skipped_at = timezone.now()
    occ.full_clean()
    occ.save()
    refresh_next_due_date(locked)
    emit_recurring_audit(
        event="occurrence_skipped",
        recurring=locked,
        user=actor,
        metadata={"period_key": occ.period_key},
    )
    return occ


@transaction.atomic
def generate_expense_from_occurrence(
    *,
    actor,
    recurring: RecurringExpense,
    period_key: str | None = None,
    series_index: int | None = None,
    actual_amount: Decimal | None = None,
    amount_deviation_reason: str = "",
    expense_date: date | None = None,
    description: str = "",
) -> tuple[RecurringExpenseOccurrence, Expense]:
    if not can_generate_recurring_expense(actor):
        raise ValidationError("You do not have permission to generate expenses.")

    locked = RecurringExpense.objects.select_for_update().select_related(
        "centre", "category"
    ).get(pk=recurring.pk)
    Centre.objects.select_for_update().get(pk=locked.centre_id)
    require_centre_access(actor, locked.centre)
    _require_active_centre(locked.centre)
    if locked.status != RecurringExpense.Status.ACTIVE:
        raise ValidationError("Only active templates can generate expenses.")

    virtual = find_virtual_occurrence(
        locked, period_key=period_key, series_index=series_index
    )
    if not virtual.eligible and virtual.status == RecurringExpenseOccurrence.Status.PENDING:
        raise ValidationError(virtual.ineligibility_reason or "Occurrence is not eligible.")
    if virtual.status == RecurringExpenseOccurrence.Status.GENERATED:
        occ = virtual.materialized
        if occ is None:
            raise ValidationError("Generated occurrence is missing its expense link.")
        return occ, occ.expense
    if virtual.status == RecurringExpenseOccurrence.Status.SKIPPED:
        raise ValidationError("Skipped occurrences cannot be regenerated.")

    occ = _get_or_materialize_occurrence(recurring=locked, virtual=virtual)
    if occ.status == RecurringExpenseOccurrence.Status.GENERATED and occ.expense_id:
        return occ, occ.expense
    if occ.status == RecurringExpenseOccurrence.Status.SKIPPED:
        raise ValidationError("Skipped occurrences cannot be regenerated.")

    amount = quantize_money(actual_amount)
    deviation_reason = (amount_deviation_reason or "").strip()
    if locked.amount_type == RecurringExpense.AmountType.FIXED:
        if amount is None:
            amount = locked.expected_amount
        if amount is None or amount < Decimal("0.01"):
            raise ValidationError({"actual_amount": "A positive amount is required."})
        if locked.expected_amount is not None and amount != locked.expected_amount:
            if not deviation_reason:
                raise ValidationError(
                    {
                        "amount_deviation_reason": (
                            "A reason is required when the amount differs from the fixed estimate."
                        )
                    }
                )
    else:
        if amount is None or amount < Decimal("0.01"):
            raise ValidationError(
                {"actual_amount": "Actual amount is required for variable templates."}
            )

    today = business_today()
    exp_date = expense_date or today
    expense = create_expense_draft(
        actor=actor,
        centre=locked.centre,
        category=locked.category,
        title=locked.title,
        description=(description or locked.description or "").strip(),
        expense_date=exp_date,
        due_date=occ.due_date,
        vendor_name=locked.vendor_name,
        vendor_contact=locked.vendor_contact,
        amount=amount,
        documents_available=False,
        missing_document_reason="Supporting documents to be attached after generation.",
        funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
        is_capital=False,
        backdated_reason=(
            "Generated from recurring template after due date."
            if exp_date < today
            else ""
        ),
    )

    occ.status = RecurringExpenseOccurrence.Status.GENERATED
    occ.expense = expense
    occ.actual_amount = amount
    occ.amount_deviation_reason = deviation_reason
    occ.generated_by = actor
    occ.generated_at = timezone.now()
    occ.expected_amount_snapshot = locked.expected_amount
    occ.full_clean()
    occ.save()

    refresh_next_due_date(locked, today=today)
    emit_recurring_audit(
        event="occurrence_generated",
        recurring=locked,
        user=actor,
        metadata={"period_key": occ.period_key, "expense_id": expense.pk},
    )
    return occ, expense


def recurring_summary_stats(user) -> dict:
    if not can_view_recurring_expenses(user):
        return {
            "active_templates": 0,
            "paused_templates": 0,
            "due_today": 0,
            "overdue": 0,
            "upcoming_30": 0,
            "generated_this_month": 0,
        }
    qs = get_scoped_recurring_expenses(user)
    today = business_today()
    month_start = date(today.year, today.month, 1)
    active = qs.filter(status=RecurringExpense.Status.ACTIVE).count()
    paused = qs.filter(status=RecurringExpense.Status.PAUSED).count()
    generated_this_month = RecurringExpenseOccurrence.objects.filter(
        recurring_id__in=qs.values("pk"),
        status=RecurringExpenseOccurrence.Status.GENERATED,
        generated_at__date__gte=month_start,
        generated_at__date__lte=today,
    ).count()

    due_today = 0
    overdue = 0
    upcoming = 0
    # Bound: evaluate active + paused templates only (retired excluded from due metrics).
    for recurring in qs.exclude(status=RecurringExpense.Status.RETIRED).prefetch_related(
        "occurrences", "change_history"
    ):
        items = list_eligible_virtual_occurrences(
            recurring, today=today, upcoming_days=UPCOMING_WINDOW_DAYS
        )
        for item in items:
            if item.due_classification == DueClassification.DUE_TODAY:
                due_today += 1
            elif item.due_classification == DueClassification.OVERDUE:
                overdue += 1
            elif item.due_classification == DueClassification.UPCOMING:
                upcoming += 1
    return {
        "active_templates": active,
        "paused_templates": paused,
        "due_today": due_today,
        "overdue": overdue,
        "upcoming_30": upcoming,
        "generated_this_month": generated_this_month,
    }


def template_due_classification(recurring: RecurringExpense, *, today: date | None = None) -> str:
    today = today or business_today()
    if recurring.next_due_date is None:
        return DueClassification.NONE
    return classify_due(recurring.next_due_date, today=today)


def schedule_preview_for_form(**kwargs) -> list[date]:
    return preview_schedule(**kwargs)
