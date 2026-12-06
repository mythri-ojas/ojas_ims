"""Expense report period presets (P018-B6 / ER02–ER05). Asia/Kolkata business dates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from django.core.exceptions import ValidationError

from .fee_followups import business_today

PERIOD_TODAY = "TODAY"
PERIOD_THIS_WEEK = "THIS_WEEK"
PERIOD_THIS_MONTH = "THIS_MONTH"
PERIOD_LAST_MONTH = "LAST_MONTH"
PERIOD_FINANCIAL_YEAR = "FINANCIAL_YEAR"
PERIOD_CUSTOM = "CUSTOM"

PERIOD_CHOICES = (
    (PERIOD_THIS_MONTH, "This month"),
    (PERIOD_TODAY, "Today"),
    (PERIOD_THIS_WEEK, "This week"),
    (PERIOD_LAST_MONTH, "Last month"),
    (PERIOD_FINANCIAL_YEAR, "Financial year (Apr–Mar)"),
    (PERIOD_CUSTOM, "Custom"),
)

DEFAULT_PERIOD = PERIOD_THIS_MONTH


@dataclass(frozen=True)
class ReportPeriod:
    preset: str
    start: date
    end: date
    label: str
    timezone_name: str = "Asia/Kolkata"

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end


def indian_financial_year_bounds(as_of: date) -> tuple[date, date]:
    """Indian FY begins 1 April. End is 31 March of the following calendar year."""
    if as_of.month >= 4:
        start = date(as_of.year, 4, 1)
        end = date(as_of.year + 1, 3, 31)
    else:
        start = date(as_of.year - 1, 4, 1)
        end = date(as_of.year, 3, 31)
    return start, end


def week_bounds_monday(as_of: date) -> tuple[date, date]:
    start = as_of - timedelta(days=as_of.weekday())  # Monday
    end = start + timedelta(days=6)
    return start, end


def month_bounds(as_of: date) -> tuple[date, date]:
    start = date(as_of.year, as_of.month, 1)
    if as_of.month == 12:
        end = date(as_of.year, 12, 31)
    else:
        end = date(as_of.year, as_of.month + 1, 1) - timedelta(days=1)
    return start, end


def last_month_bounds(as_of: date) -> tuple[date, date]:
    first_this = date(as_of.year, as_of.month, 1)
    end = first_this - timedelta(days=1)
    start = date(end.year, end.month, 1)
    return start, end


def resolve_report_period(
    *,
    preset: str | None = None,
    start: date | None = None,
    end: date | None = None,
    as_of: date | None = None,
    activity_through_today: bool = True,
) -> ReportPeriod:
    """
    Resolve inclusive business-date period.

    Current-period activity (today / this week / this month / FY) ends at `as_of`
    (today) when activity_through_today is True — not future month/year end.
    Last month and custom use full bounds.
    """
    today = as_of or business_today()
    key = (preset or DEFAULT_PERIOD).strip().upper() or DEFAULT_PERIOD

    if key == PERIOD_CUSTOM:
        if start is None or end is None:
            raise ValidationError({"period": "Custom range requires start and end dates."})
        if end < start:
            raise ValidationError({"period": "End date cannot be before start date."})
        return ReportPeriod(
            preset=PERIOD_CUSTOM,
            start=start,
            end=end,
            label=f"{start.isoformat()} → {end.isoformat()} (IST)",
        )

    if key == PERIOD_TODAY:
        return ReportPeriod(
            preset=PERIOD_TODAY,
            start=today,
            end=today,
            label=f"Today {today.isoformat()} (IST)",
        )

    if key == PERIOD_THIS_WEEK:
        start_w, end_w = week_bounds_monday(today)
        end_eff = min(end_w, today) if activity_through_today else end_w
        return ReportPeriod(
            preset=PERIOD_THIS_WEEK,
            start=start_w,
            end=end_eff,
            label=f"This week {start_w.isoformat()} → {end_eff.isoformat()} (IST)",
        )

    if key == PERIOD_THIS_MONTH:
        start_m, end_m = month_bounds(today)
        end_eff = min(end_m, today) if activity_through_today else end_m
        return ReportPeriod(
            preset=PERIOD_THIS_MONTH,
            start=start_m,
            end=end_eff,
            label=f"This month {start_m.isoformat()} → {end_eff.isoformat()} (IST)",
        )

    if key == PERIOD_LAST_MONTH:
        start_l, end_l = last_month_bounds(today)
        return ReportPeriod(
            preset=PERIOD_LAST_MONTH,
            start=start_l,
            end=end_l,
            label=f"Last month {start_l.isoformat()} → {end_l.isoformat()} (IST)",
        )

    if key == PERIOD_FINANCIAL_YEAR:
        start_fy, end_fy = indian_financial_year_bounds(today)
        end_eff = min(end_fy, today) if activity_through_today else end_fy
        return ReportPeriod(
            preset=PERIOD_FINANCIAL_YEAR,
            start=start_fy,
            end=end_eff,
            label=f"FY {start_fy.isoformat()} → {end_eff.isoformat()} (IST)",
        )

    raise ValidationError({"period": f"Unknown period preset: {preset}"})
