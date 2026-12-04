"""Fee Dues dashboard presentation assembler (P017-B4).

Coordinates accepted Fee Dues / installment / follow-up helpers for the
Operations Dashboard. Does not implement independent financial business rules.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db.models import Count, Q

from common.money import format_inr
from common.permissions import can_view_fee_dues, can_view_fee_followups
from apps.finance.fee_dues import (
    aggregate_pending_summary,
    pending_fee_base_queryset,
    review_required_schedule_queryset,
)
from apps.finance.fee_dues_workspace import (
    FU_CLASS_ACTION_DUE,
    FU_CLASS_ACTIVE,
    FU_CLASS_DUE_TODAY,
    FU_CLASS_MISSED,
    FU_CLASS_OVERDUE,
    FU_CLASS_UPCOMING,
    TAB_CLOSURE_REQUESTS,
    TAB_FOLLOWUPS,
    TAB_INSTALLMENTS,
    TAB_OUTSTANDING,
    TAB_REOPENED_REVIEWS,
    count_missed_promise_followups,
    count_pending_closure_requests,
    count_pending_reopened_reviews,
    open_followup_queryset,
    workspace_url,
)
from apps.finance.fee_followups import business_today
from apps.finance.fee_installments import (
    DUE_CATEGORY_DUE_TODAY,
    DUE_CATEGORY_OVERDUE,
    DUE_CATEGORY_REVIEW,
    DUE_CATEGORY_UNSCHEDULED,
    DUE_CATEGORY_UPCOMING,
    aggregate_portfolio_due_summary,
)
from apps.finance.services import quantize_money
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpReopenReviewStatus,
)

ZERO = Decimal("0.00")


def _money_card(*, key, label, amount, icon, tone, url, hint=""):
    return {
        "key": key,
        "label": label,
        "value": format_inr(amount),
        "amount": quantize_money(amount),
        "icon": icon,
        "tone": tone,
        "url": url,
        "hint": hint,
        "kind": "money",
    }


def _count_card(*, key, label, count, icon, tone, url, hint=""):
    return {
        "key": key,
        "label": label,
        "value": count,
        "count": count,
        "icon": icon,
        "tone": tone,
        "url": url,
        "hint": hint,
        "kind": "count",
    }


def _distribution_segments(
    *,
    total_outstanding: Decimal,
    confirmed_overdue: Decimal,
    due_today: Decimal,
    upcoming: Decimal,
    unscheduled: Decimal,
    review_required: Decimal,
):
    """Build mutually exclusive display segments for the pending population."""
    categories = (
        ("overdue", "Confirmed Overdue", confirmed_overdue, "danger", DUE_CATEGORY_OVERDUE),
        ("due_today", "Due Today", due_today, "warning", DUE_CATEGORY_DUE_TODAY),
        ("upcoming", "Upcoming Scheduled", upcoming, "info", DUE_CATEGORY_UPCOMING),
        (
            "unscheduled",
            "Unscheduled Outstanding",
            unscheduled,
            "secondary",
            DUE_CATEGORY_UNSCHEDULED,
        ),
        (
            "review_required",
            "Review Required",
            review_required,
            "review",
            DUE_CATEGORY_REVIEW,
        ),
    )
    parts_sum = quantize_money(
        confirmed_overdue + due_today + upcoming + unscheduled + review_required
    )
    total = quantize_money(total_outstanding)
    reconciles = parts_sum == total
    segments = []
    for key, label, amount, tone, due_category in categories:
        amount = quantize_money(amount)
        if total > ZERO:
            # Display-only percentage; does not alter financial totals.
            pct = (amount * Decimal("100") / total).quantize(Decimal("0.1"))
        else:
            pct = ZERO
        segments.append(
            {
                "key": key,
                "label": label,
                "amount": amount,
                "display": format_inr(amount),
                "percent": pct,
                "tone": tone,
                "url": workspace_url(TAB_INSTALLMENTS, due_category=due_category),
            }
        )
    return {
        "total": total,
        "total_display": format_inr(total),
        "segments": segments,
        "reconciles": reconciles,
        "parts_sum": parts_sum,
        "empty": total == ZERO,
    }


def build_fee_dues_dashboard_context(user=None, *, business_date: date | None = None):
    """Assemble Fee Dues overview, distribution and follow-up Action Centre.

    Financial metrics require ``can_view_fee_dues``. Follow-up / closure /
    reopen metrics require ``can_view_fee_followups``. Unauthorized sections
    are omitted (not rendered as misleading zeros).
    """
    as_of = business_today(as_of=business_date)
    as_of_label = as_of.strftime("%d %B %Y")
    can_finance = bool(user and can_view_fee_dues(user))
    can_followups = bool(user and can_view_fee_followups(user))

    context = {
        "fee_dues_overview_available": can_finance,
        "fee_dues_followup_centre_available": can_followups,
        "fee_dues_business_date": as_of,
        "fee_dues_as_of_label": f"As of {as_of_label} · IST",
        "fee_dues_financial_cards": [],
        "fee_dues_distribution": None,
        "fee_dues_action_centre": [],
        "dues_follow_ups_kpi": {
            "available": False,
            "value": None,
            "url": None,
            "unavailable_reason": (
                "Not authorized to view fee follow-ups."
                if user and not can_followups
                else "Sign in to view fee follow-up priorities."
            ),
        },
    }

    pending_summary = None
    dues_summary = None
    if can_finance:
        pending_qs = pending_fee_base_queryset()
        pending_summary = aggregate_pending_summary(pending_qs)
        dues_summary = aggregate_portfolio_due_summary(
            pending_qs, business_date=as_of
        )
        total_outstanding = quantize_money(pending_summary["total_outstanding"])
        confirmed = dues_summary.confirmed_overdue
        due_today = dues_summary.due_today
        upcoming = dues_summary.upcoming_scheduled
        unscheduled = dues_summary.unscheduled_outstanding
        # Pending-population review amount for exact distribution reconciliation.
        # Portfolio review_required_outstanding may include zero-outstanding reviews.
        classified = quantize_money(confirmed + due_today + upcoming + unscheduled)
        review_in_distribution = quantize_money(
            max(total_outstanding - classified, ZERO)
        )

        context["fee_dues_financial_cards"] = [
            _money_card(
                key="total_outstanding",
                label="Total Outstanding Fees",
                amount=total_outstanding,
                icon="bi-exclamation-circle",
                tone="warning",
                url=workspace_url(TAB_OUTSTANDING),
                hint=f"{pending_summary['pending_count']} pending admissions",
            ),
            _count_card(
                key="pending_admissions",
                label="Pending Fee Admissions",
                count=pending_summary["pending_count"],
                icon="bi-people",
                tone="info",
                url=workspace_url(TAB_OUTSTANDING),
                hint="Distinct active admissions with positive outstanding",
            ),
            _money_card(
                key="confirmed_overdue",
                label="Confirmed Overdue Fees",
                amount=confirmed,
                icon="bi-calendar-x",
                tone="danger",
                url=workspace_url(
                    TAB_INSTALLMENTS, due_category=DUE_CATEGORY_OVERDUE
                ),
                hint=f"{dues_summary.overdue_admission_count} admissions",
            ),
            _money_card(
                key="due_today_fees",
                label="Due Today Fees",
                amount=due_today,
                icon="bi-calendar-day",
                tone="warning",
                url=workspace_url(
                    TAB_INSTALLMENTS, due_category=DUE_CATEGORY_DUE_TODAY
                ),
                hint=f"{dues_summary.due_today_admission_count} admissions",
            ),
            _money_card(
                key="upcoming_scheduled",
                label="Upcoming Scheduled Dues",
                amount=upcoming,
                icon="bi-calendar-event",
                tone="info",
                url=workspace_url(
                    TAB_INSTALLMENTS, due_category=DUE_CATEGORY_UPCOMING
                ),
                hint=f"{dues_summary.upcoming_admission_count} admissions",
            ),
            _money_card(
                key="unscheduled",
                label="Unscheduled Outstanding",
                amount=unscheduled,
                icon="bi-calendar2-minus",
                tone="secondary",
                url=workspace_url(
                    TAB_INSTALLMENTS, due_category=DUE_CATEGORY_UNSCHEDULED
                ),
                hint=f"{dues_summary.unscheduled_admission_count} admissions",
            ),
        ]

        distribution = _distribution_segments(
            total_outstanding=total_outstanding,
            confirmed_overdue=confirmed,
            due_today=due_today,
            upcoming=upcoming,
            unscheduled=unscheduled,
            review_required=review_in_distribution,
        )
        distribution["review_required_admission_count"] = (
            dues_summary.review_required_admission_count
        )
        distribution["review_required_portfolio_amount"] = (
            dues_summary.review_required_outstanding
        )
        context["fee_dues_distribution"] = distribution

    if can_followups:
        # Single OPEN aggregate for date classifications (DB03 / Action Centre).
        date_counts = open_followup_queryset().aggregate(
            active=Count("id"),
            overdue=Count("id", filter=Q(next_follow_up_date__lt=as_of)),
            due_today=Count("id", filter=Q(next_follow_up_date=as_of)),
            upcoming=Count("id", filter=Q(next_follow_up_date__gt=as_of)),
            action_due=Count("id", filter=Q(next_follow_up_date__lte=as_of)),
        )
        overdue_count = date_counts["overdue"]
        due_today_count = date_counts["due_today"]
        upcoming_count = date_counts["upcoming"]
        action_due_count = date_counts["action_due"]
        active_count = date_counts["active"]
        missed_count = count_missed_promise_followups(today=as_of)
        pending_closure = count_pending_closure_requests()
        pending_reopen = count_pending_reopened_reviews()
        schedule_review_count = review_required_schedule_queryset().count()

        action_due_url = workspace_url(
            TAB_FOLLOWUPS, fu_class=FU_CLASS_ACTION_DUE
        )
        context["dues_follow_ups_kpi"] = {
            "available": True,
            "value": action_due_count,
            "url": action_due_url,
            "unavailable_reason": "",
        }

        context["fee_dues_action_centre"] = [
            _count_card(
                key="active_followups",
                label="Active Follow-ups",
                count=active_count,
                icon="bi-person-lines-fill",
                tone="info",
                url=workspace_url(TAB_FOLLOWUPS, fu_class=FU_CLASS_ACTIVE),
                hint="Distinct OPEN follow-ups",
            ),
            _count_card(
                key="overdue_followups",
                label="Overdue Follow-ups",
                count=overdue_count,
                icon="bi-alarm",
                tone="danger",
                url=workspace_url(TAB_FOLLOWUPS, fu_class=FU_CLASS_OVERDUE),
            ),
            _count_card(
                key="due_today_followups",
                label="Due Today Follow-ups",
                count=due_today_count,
                icon="bi-calendar-day",
                tone="warning",
                url=workspace_url(TAB_FOLLOWUPS, fu_class=FU_CLASS_DUE_TODAY),
            ),
            _count_card(
                key="upcoming_followups",
                label="Upcoming Follow-ups",
                count=upcoming_count,
                icon="bi-calendar-plus",
                tone="secondary",
                url=workspace_url(TAB_FOLLOWUPS, fu_class=FU_CLASS_UPCOMING),
            ),
            _count_card(
                key="missed_promises",
                label="Missed Payment Promises",
                count=missed_count,
                icon="bi-exclamation-octagon",
                tone="danger",
                url=workspace_url(TAB_FOLLOWUPS, fu_class=FU_CLASS_MISSED),
                hint="CURRENT promises dynamically missed",
            ),
            _count_card(
                key="pending_closure",
                label="Pending Closure Requests",
                count=pending_closure,
                icon="bi-clipboard-check",
                tone="warning",
                url=workspace_url(
                    TAB_CLOSURE_REQUESTS,
                    closure_status=FeeFollowUpClosureRequestStatus.PENDING,
                ),
            ),
            _count_card(
                key="pending_reopened",
                label="Pending Reopened Reviews",
                count=pending_reopen,
                icon="bi-arrow-counterclockwise",
                tone="warning",
                url=workspace_url(
                    TAB_REOPENED_REVIEWS,
                    reopen_status=FeeFollowUpReopenReviewStatus.PENDING,
                ),
            ),
            _count_card(
                key="schedule_review",
                label="Schedule Review Required",
                count=schedule_review_count,
                icon="bi-shield-exclamation",
                tone="review",
                url=workspace_url(
                    TAB_INSTALLMENTS, due_category=DUE_CATEGORY_REVIEW
                ),
                hint="Distinct admissions with review-required schedules",
            ),
        ]

        # Date classifications should cover OPEN rows that have a next date.
        # Rows with a null next date remain in Active only.
        context["fee_dues_followup_date_reconcile"] = {
            "overdue": overdue_count,
            "due_today": due_today_count,
            "upcoming": upcoming_count,
            "action_due": action_due_count,
            "action_due_matches": action_due_count
            == (overdue_count + due_today_count),
            "active": active_count,
        }

    context["_pending_summary"] = pending_summary
    context["_dues_summary"] = dues_summary
    return context
