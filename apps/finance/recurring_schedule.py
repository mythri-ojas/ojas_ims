"""Deterministic recurring expense calendar helpers (P018-B5 / Asia/Kolkata)."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError

from .models import RecurringExpense


@dataclass(frozen=True)
class SchedulePeriod:
    series_index: int
    period_key: str
    due_date: date


def _add_months(year: int, month: int, months: int) -> tuple[int, int]:
    total = year * 12 + (month - 1) + months
    return total // 12, total % 12 + 1


def date_with_anchor_day(year: int, month: int, anchor_day: int) -> date:
    """Preserve month-end anchors without permanent drift to the 28th."""
    last_day = calendar.monthrange(year, month)[1]
    day = min(max(1, anchor_day), last_day)
    return date(year, month, day)


def add_calendar_months(base: date, months: int, *, anchor_day: int | None = None) -> date:
    day = anchor_day if anchor_day is not None else base.day
    year, month = _add_months(base.year, base.month, months)
    return date_with_anchor_day(year, month, day)


def months_for_frequency(frequency: str) -> int | None:
    mapping = {
        RecurringExpense.Frequency.MONTHLY: 1,
        RecurringExpense.Frequency.QUARTERLY: 3,
        RecurringExpense.Frequency.HALF_YEARLY: 6,
        RecurringExpense.Frequency.ANNUALLY: 12,
    }
    return mapping.get(frequency)


def period_key_for(frequency: str, due_date: date, series_index: int) -> str:
    if frequency == RecurringExpense.Frequency.MONTHLY:
        return f"M:{due_date.year:04d}-{due_date.month:02d}"
    if frequency == RecurringExpense.Frequency.QUARTERLY:
        quarter = (due_date.month - 1) // 3 + 1
        return f"Q:{due_date.year:04d}-Q{quarter}"
    if frequency == RecurringExpense.Frequency.HALF_YEARLY:
        half = 1 if due_date.month <= 6 else 2
        return f"H:{due_date.year:04d}-H{half}"
    if frequency == RecurringExpense.Frequency.ANNUALLY:
        return f"Y:{due_date.year:04d}"
    return f"C:{series_index:05d}:{due_date.isoformat()}"


def first_due_on_or_after(
    *,
    start_date: date,
    schedule_anchor_date: date,
    frequency: str,
    custom_interval_days: int | None,
) -> date:
    """First due date on/after start_date using the schedule anchor day/interval."""
    if frequency == RecurringExpense.Frequency.CUSTOM:
        if not custom_interval_days or custom_interval_days < 1:
            raise ValidationError({"custom_interval_days": "Custom interval must be >= 1."})
        return start_date

    anchor_day = schedule_anchor_date.day
    candidate = date_with_anchor_day(start_date.year, start_date.month, anchor_day)
    if candidate < start_date:
        step = months_for_frequency(frequency) or 1
        # Align to the correct step from the anchor month when needed.
        candidate = add_calendar_months(candidate, step, anchor_day=anchor_day)
    # For quarterly/half/annual, walk forward until period alignment matches step from anchor.
    step = months_for_frequency(frequency) or 1
    if step > 1:
        # Months since anchor month modulo step should be 0.
        months_from_anchor = (candidate.year - schedule_anchor_date.year) * 12 + (
            candidate.month - schedule_anchor_date.month
        )
        rem = months_from_anchor % step
        if rem != 0:
            candidate = add_calendar_months(candidate, step - rem, anchor_day=anchor_day)
        if candidate < start_date:
            candidate = add_calendar_months(candidate, step, anchor_day=anchor_day)
    return candidate


def next_due_after(
    current: date,
    *,
    frequency: str,
    schedule_anchor_date: date,
    custom_interval_days: int | None,
) -> date:
    if frequency == RecurringExpense.Frequency.CUSTOM:
        if not custom_interval_days or custom_interval_days < 1:
            raise ValidationError({"custom_interval_days": "Custom interval must be >= 1."})
        return current + timedelta(days=custom_interval_days)
    step = months_for_frequency(frequency)
    if step is None:
        raise ValidationError({"frequency": "Unsupported frequency."})
    return add_calendar_months(current, step, anchor_day=schedule_anchor_date.day)


def iter_schedule_periods(
    *,
    start_date: date,
    schedule_anchor_date: date,
    frequency: str,
    custom_interval_days: int | None = None,
    end_date: date | None = None,
    until_date: date | None = None,
    max_periods: int = 500,
) -> list[SchedulePeriod]:
    """Bounded deterministic period list. Does not persist rows."""
    if max_periods < 1:
        raise ValidationError("max_periods must be >= 1.")
    first = first_due_on_or_after(
        start_date=start_date,
        schedule_anchor_date=schedule_anchor_date,
        frequency=frequency,
        custom_interval_days=custom_interval_days,
    )
    periods: list[SchedulePeriod] = []
    due = first
    index = 0
    while index < max_periods:
        if end_date is not None and due > end_date:
            break
        if until_date is not None and due > until_date:
            break
        periods.append(
            SchedulePeriod(
                series_index=index,
                period_key=period_key_for(frequency, due, index),
                due_date=due,
            )
        )
        due = next_due_after(
            due,
            frequency=frequency,
            schedule_anchor_date=schedule_anchor_date,
            custom_interval_days=custom_interval_days,
        )
        index += 1
    return periods


def preview_schedule(
    *,
    start_date: date,
    schedule_anchor_date: date,
    frequency: str,
    custom_interval_days: int | None = None,
    end_date: date | None = None,
    count: int = 6,
) -> list[date]:
    periods = iter_schedule_periods(
        start_date=start_date,
        schedule_anchor_date=schedule_anchor_date,
        frequency=frequency,
        custom_interval_days=custom_interval_days,
        end_date=end_date,
        max_periods=count,
    )
    return [p.due_date for p in periods]


def quantize_money(value: Decimal | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(value).quantize(Decimal("0.01"))
