"""Fee Dues unified workspace helpers (P017-B3.5).

Presentation / query architecture only. Reuses outstanding, installment,
promise-fulfillment, and lifecycle services without duplicating financial logic.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from urllib.parse import urlencode

from django import forms
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import Case, IntegerField, Prefetch, Q, Value, When
from django.urls import reverse

from apps.batches.models import Batch
from apps.courses.models import Course
from common.choices import (
    FeeFollowUpClosureRequestStatus,
    FeeFollowUpPaymentPromiseLifecycle,
    FeeFollowUpPriority,
    FeeFollowUpReopenReviewStatus,
    FeeFollowUpStatus,
)
from common.money import format_inr
from common.permissions import (
    can_assign_fee_followup,
    can_collect_payments,
    can_decide_fee_followup_closure,
    can_manage_fee_followup_reopen_review,
    can_record_fee_followup_interaction,
    can_request_fee_followup_closure,
    can_update_assigned_fee_followup,
    can_view_fee_followups,
)

from .fee_dues import (
    DEFAULT_PAGE_SIZE,
    PAGE_SIZE_CHOICES,
    aggregate_pending_summary,
    apply_fee_dues_filters,
    apply_fee_dues_sort,
    filters_querystring as outstanding_filters_querystring,
    has_active_filters as outstanding_has_active_filters,
    parse_fee_dues_filters,
    pending_fee_base_queryset,
)
from .fee_followup_interactions import (
    STATUS_MISSED,
    calculate_promise_fulfillment,
    get_current_payment_promise,
    promise_summary_for_display,
)
from .fee_followups import business_today
from .fee_installments import (
    DUE_CATEGORY_ALL,
    DUE_CATEGORY_DUE_TODAY,
    DUE_CATEGORY_OVERDUE,
    aggregate_portfolio_due_summary,
)
from .models import (
    FeeFollowUp,
    FeeFollowUpClosureRequest,
    FeeFollowUpInteraction,
    FeeFollowUpPaymentPromise,
    FeeFollowUpReopenReview,
)
from .services import annotate_financials, financial_summary_from_annotation, quantize_money

User = get_user_model()

ZERO = Decimal("0.00")

TAB_OUTSTANDING = "outstanding"
TAB_INSTALLMENTS = "installments"
TAB_FOLLOWUPS = "followups"
TAB_CLOSURE_REQUESTS = "closure_requests"
TAB_REOPENED_REVIEWS = "reopened_reviews"

WORKSPACE_TABS = (
    (TAB_OUTSTANDING, "Outstanding Fees"),
    (TAB_INSTALLMENTS, "Installments"),
    (TAB_FOLLOWUPS, "Follow-ups"),
    (TAB_CLOSURE_REQUESTS, "Closure Requests"),
    (TAB_REOPENED_REVIEWS, "Reopened Reviews"),
)
DEFAULT_TAB = TAB_OUTSTANDING
TAB_VALUES = {value for value, _label in WORKSPACE_TABS}
FOLLOWUP_TABS = frozenset(
    {TAB_FOLLOWUPS, TAB_CLOSURE_REQUESTS, TAB_REOPENED_REVIEWS}
)

FU_CLASS_ACTIVE = "active"
FU_CLASS_OVERDUE = "overdue"
FU_CLASS_DUE_TODAY = "due_today"
FU_CLASS_UPCOMING = "upcoming"
FU_CLASS_ACTION_DUE = "action_due"
FU_CLASS_MISSED = "missed_promises"
FU_CLASS_CLOSED = "closed"

FOLLOWUP_CLASSIFICATION_CHOICES = (
    (FU_CLASS_ACTIVE, "All Active"),
    (FU_CLASS_OVERDUE, "Overdue"),
    (FU_CLASS_DUE_TODAY, "Due Today"),
    (FU_CLASS_UPCOMING, "Upcoming"),
    (FU_CLASS_ACTION_DUE, "Action Due"),
    (FU_CLASS_MISSED, "Missed Promises"),
    (FU_CLASS_CLOSED, "Closed"),
)
FOLLOWUP_CLASSIFICATION_VALUES = {v for v, _ in FOLLOWUP_CLASSIFICATION_CHOICES}
DEFAULT_FOLLOWUP_CLASSIFICATION = FU_CLASS_ACTIVE

CLOSURE_STATUS_CHOICES = (
    (FeeFollowUpClosureRequestStatus.PENDING, "Pending"),
    (FeeFollowUpClosureRequestStatus.APPROVED, "Approved"),
    (FeeFollowUpClosureRequestStatus.REJECTED, "Rejected"),
    (FeeFollowUpClosureRequestStatus.WITHDRAWN, "Withdrawn"),
    (FeeFollowUpClosureRequestStatus.SUPERSEDED_BY_SETTLEMENT, "Superseded by Settlement"),
)
DEFAULT_CLOSURE_STATUS = FeeFollowUpClosureRequestStatus.PENDING

REOPEN_STATUS_CHOICES = (
    (FeeFollowUpReopenReviewStatus.PENDING, "Pending"),
    (FeeFollowUpReopenReviewStatus.RESOLVED, "Resolved"),
)
DEFAULT_REOPEN_STATUS = FeeFollowUpReopenReviewStatus.PENDING

PRIORITY_RANK = {
    FeeFollowUpPriority.HIGH: 0,
    FeeFollowUpPriority.MEDIUM: 1,
    FeeFollowUpPriority.LOW: 2,
}

CLASSIFICATION_LABELS = {
    FU_CLASS_ACTIVE: "Active",
    FU_CLASS_OVERDUE: "Overdue",
    FU_CLASS_DUE_TODAY: "Due today",
    FU_CLASS_UPCOMING: "Upcoming",
    FU_CLASS_ACTION_DUE: "Action due",
    FU_CLASS_MISSED: "Missed promise",
    FU_CLASS_CLOSED: "Closed",
}


def parse_workspace_tab(request) -> str:
    raw = (request.GET.get("tab") or DEFAULT_TAB).strip().lower()
    if raw not in TAB_VALUES:
        return DEFAULT_TAB
    return raw


def workspace_tab_allowed(user, tab: str) -> bool:
    if tab in FOLLOWUP_TABS:
        return can_view_fee_followups(user)
    return True


def resolve_workspace_tab(request) -> str:
    tab = parse_workspace_tab(request)
    if not workspace_tab_allowed(request.user, tab):
        return DEFAULT_TAB
    return tab


def workspace_url(tab: str = DEFAULT_TAB, **params) -> str:
    query = {"tab": tab}
    for key, value in params.items():
        if value is None or value == "":
            continue
        if isinstance(value, bool):
            if value:
                query[key] = "1"
            continue
        if hasattr(value, "isoformat"):
            query[key] = value.isoformat()
        else:
            query[key] = str(value)
    return f"{reverse('fee_dues_list')}?{urlencode(query)}"


def followup_base_queryset():
    """Authorized fee follow-up rows with related admission / staff."""
    return FeeFollowUp.objects.select_related(
        "admission",
        "admission__course",
        "admission__batch",
        "admission__batch__course",
        "assigned_to",
        "closed_by",
        "closure_financial_actor",
        "approved_closure_request",
    )


def open_followup_queryset():
    return followup_base_queryset().filter(status=FeeFollowUpStatus.OPEN)


def closed_followup_queryset():
    return followup_base_queryset().filter(status=FeeFollowUpStatus.CLOSED)


def classify_followup_date(follow_up: FeeFollowUp, *, today: date | None = None) -> str:
    """Date classification for presentation (not a persisted status)."""
    if follow_up.status == FeeFollowUpStatus.CLOSED:
        return FU_CLASS_CLOSED
    today = today or business_today()
    next_date = follow_up.next_follow_up_date
    if next_date is None:
        return FU_CLASS_ACTIVE
    if next_date < today:
        return FU_CLASS_OVERDUE
    if next_date == today:
        return FU_CLASS_DUE_TODAY
    return FU_CLASS_UPCOMING


def _priority_annotation():
    return Case(
        When(priority=FeeFollowUpPriority.HIGH, then=Value(0)),
        When(priority=FeeFollowUpPriority.MEDIUM, then=Value(1)),
        When(priority=FeeFollowUpPriority.LOW, then=Value(2)),
        default=Value(9),
        output_field=IntegerField(),
    )


def sort_open_followups(queryset):
    """WS03: Overdue first, then due date, then priority, then id."""
    today = business_today()
    return queryset.annotate(priority_rank=_priority_annotation()).annotate(
        date_bucket=Case(
            When(next_follow_up_date__lt=today, then=Value(0)),
            When(next_follow_up_date=today, then=Value(1)),
            When(next_follow_up_date__gt=today, then=Value(2)),
            default=Value(3),
            output_field=IntegerField(),
        )
    ).order_by("date_bucket", "next_follow_up_date", "priority_rank", "id")


def sort_closed_followups(queryset):
    """Most recently closed first; null closed_at last (legacy), then id DESC."""
    return queryset.order_by(
        Case(
            When(closed_at__isnull=True, then=Value(1)),
            default=Value(0),
            output_field=IntegerField(),
        ),
        "-closed_at",
        "-id",
    )


def attach_admission_finance(follow_ups):
    """Attach annotated finance summaries without per-row outstanding queries."""
    admission_ids = {
        fu.admission_id for fu in follow_ups if getattr(fu, "admission_id", None)
    }
    if not admission_ids:
        return
    finance_by_id = {}
    qs = annotate_financials(
        type(follow_ups[0].admission).objects.filter(pk__in=admission_ids)
    )
    for admission in qs:
        finance_by_id[admission.pk] = financial_summary_from_annotation(admission)
    for follow_up in follow_ups:
        follow_up.finance = finance_by_id.get(
            follow_up.admission_id,
            {
                "agreed_fee": ZERO,
                "total_paid": ZERO,
                "outstanding": ZERO,
                "payment_status": "",
                "payment_status_label": "",
            },
        )


def prefetch_followup_list_relations(queryset):
    """Prefetch latest interaction and CURRENT/ended promises for list rendering."""
    return queryset.prefetch_related(
        Prefetch(
            "interactions",
            queryset=FeeFollowUpInteraction.objects.order_by(
                "-recorded_at", "-id"
            ).select_related("recorded_by"),
            to_attr="prefetched_interactions",
        ),
        Prefetch(
            "payment_promises",
            queryset=FeeFollowUpPaymentPromise.objects.filter(
                lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT
            ).select_related("created_by", "source_interaction"),
            to_attr="prefetched_current_promises",
        ),
        Prefetch(
            "payment_promises",
            queryset=FeeFollowUpPaymentPromise.objects.filter(
                lifecycle_status=(
                    FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE
                )
            ).order_by("-id"),
            to_attr="prefetched_ended_promises",
        ),
        Prefetch(
            "closure_requests",
            queryset=FeeFollowUpClosureRequest.objects.filter(
                status=FeeFollowUpClosureRequestStatus.PENDING
            ).select_related("requested_by"),
            to_attr="prefetched_pending_closure_requests",
        ),
    )


def latest_interaction_for(follow_up: FeeFollowUp):
    rows = getattr(follow_up, "prefetched_interactions", None)
    if rows is not None:
        return rows[0] if rows else None
    return (
        follow_up.interactions.order_by("-recorded_at", "-id")
        .select_related("recorded_by")
        .first()
    )


def current_promise_for(follow_up: FeeFollowUp):
    rows = getattr(follow_up, "prefetched_current_promises", None)
    if rows is not None:
        return rows[0] if rows else None
    return get_current_payment_promise(follow_up)


def pending_closure_for(follow_up: FeeFollowUp):
    rows = getattr(follow_up, "prefetched_pending_closure_requests", None)
    if rows is not None:
        return rows[0] if rows else None
    return follow_up.closure_requests.filter(
        status=FeeFollowUpClosureRequestStatus.PENDING
    ).first()


def enrich_followup_row(follow_up: FeeFollowUp, *, user, today: date | None = None):
    """Attach presentation fields used by desktop table and mobile cards."""
    today = today or business_today()
    classification = classify_followup_date(follow_up, today=today)
    follow_up.date_classification = classification
    follow_up.classification_label = CLASSIFICATION_LABELS.get(
        classification, classification
    )
    outstanding = quantize_money(
        getattr(follow_up, "finance", {}).get("outstanding", ZERO)
    )
    follow_up.display_outstanding = outstanding
    interaction = latest_interaction_for(follow_up)
    follow_up.latest_interaction = interaction
    follow_up.latest_outcome_label = (
        interaction.get_outcome_display() if interaction else "—"
    )
    promise = current_promise_for(follow_up)
    if follow_up.status == FeeFollowUpStatus.CLOSED:
        # Historical CLOSED: show closure-time promise evidence when present.
        ended_rows = getattr(follow_up, "prefetched_ended_promises", None)
        if ended_rows is not None:
            ended = ended_rows[0] if ended_rows else None
        else:
            ended = (
                follow_up.payment_promises.filter(
                    lifecycle_status=(
                        FeeFollowUpPaymentPromiseLifecycle.ENDED_BY_FOLLOWUP_CLOSURE
                    )
                )
                .order_by("-id")
                .first()
            )
        if ended is not None:
            label = ended.get_closure_fulfillment_label_display() or (
                "Ended by follow-up closure"
            )
            follow_up.promise_summary = {
                "status_label": label,
                "promised_payment_date": ended.promised_payment_date,
                "promised_amount": ended.promised_payment_amount,
                "amount_specified": ended.promised_payment_amount is not None,
                "eligible_valid_paid": ended.closure_eligible_paid_snapshot,
                "lifecycle_status": ended.lifecycle_status,
                "historical": True,
            }
            follow_up.current_promise = ended
        else:
            follow_up.promise_summary = None
            follow_up.current_promise = None
        follow_up.promise_missed = False
    else:
        follow_up.current_promise = promise
        follow_up.promise_summary = promise_summary_for_display(
            promise, outstanding=outstanding, business_date=today
        )
        follow_up.promise_missed = bool(
            follow_up.promise_summary
            and follow_up.promise_summary.get("status_label") == STATUS_MISSED
        )
        if follow_up.promise_missed and classification != FU_CLASS_CLOSED:
            follow_up.date_classification = FU_CLASS_MISSED
            follow_up.classification_label = CLASSIFICATION_LABELS[FU_CLASS_MISSED]
    follow_up.pending_closure_request = pending_closure_for(follow_up)
    assigned = follow_up.assigned_to
    follow_up.assigned_inactive = bool(assigned and not assigned.is_active)
    follow_up.quick_actions = build_followup_quick_actions(follow_up, user=user)
    return follow_up


def build_followup_quick_actions(follow_up: FeeFollowUp, *, user) -> list[dict]:
    actions = [
        {
            "label": "View",
            "url": reverse("fee_followup_detail", kwargs={"pk": follow_up.pk}),
            "tone": "outline-primary",
        }
    ]
    is_open = follow_up.status == FeeFollowUpStatus.OPEN
    if is_open and can_record_fee_followup_interaction(user, follow_up):
        actions.append(
            {
                "label": "Record interaction",
                "url": reverse(
                    "fee_followup_record_interaction", kwargs={"pk": follow_up.pk}
                ),
                "tone": "outline-secondary",
            }
        )
    if (
        is_open
        and can_collect_payments(user)
        and quantize_money(getattr(follow_up, "display_outstanding", ZERO)) > ZERO
    ):
        actions.append(
            {
                "label": "Collect payment",
                "url": reverse(
                    "collect_payment", kwargs={"admission_pk": follow_up.admission_id}
                ),
                "tone": "primary",
            }
        )
    if is_open and can_update_assigned_fee_followup(user, follow_up):
        actions.append(
            {
                "label": "Update",
                "url": reverse("fee_followup_update", kwargs={"pk": follow_up.pk}),
                "tone": "outline-secondary",
            }
        )
    if is_open and can_assign_fee_followup(user):
        actions.append(
            {
                "label": "Reassign",
                "url": reverse("fee_followup_reassign", kwargs={"pk": follow_up.pk}),
                "tone": "outline-secondary",
            }
        )
    if is_open and can_request_fee_followup_closure(user, follow_up):
        if follow_up.pending_closure_request:
            actions.append(
                {
                    "label": "View closure request",
                    "url": reverse("fee_followup_detail", kwargs={"pk": follow_up.pk}),
                    "tone": "outline-warning",
                }
            )
        else:
            actions.append(
                {
                    "label": "Request closure",
                    "url": reverse(
                        "fee_followup_closure_request", kwargs={"pk": follow_up.pk}
                    ),
                    "tone": "outline-warning",
                }
            )
    return actions


def followup_is_missed(follow_up: FeeFollowUp, *, today: date | None = None) -> bool:
    """Exact FP missed semantics for CURRENT applicable promises only."""
    if follow_up.status != FeeFollowUpStatus.OPEN:
        return False
    promise = current_promise_for(follow_up)
    if promise is None:
        return False
    if promise.lifecycle_status != FeeFollowUpPaymentPromiseLifecycle.CURRENT:
        return False
    outstanding = quantize_money(
        getattr(follow_up, "finance", {}).get("outstanding", ZERO)
    )
    calc = calculate_promise_fulfillment(
        promise, outstanding=outstanding, business_date=today or business_today()
    )
    return calc.get("status_label") == STATUS_MISSED


def filter_missed_promise_followups(follow_ups, *, today: date | None = None):
    """Filter the complete candidate population before pagination (WS04 / §32)."""
    today = today or business_today()
    return [fu for fu in follow_ups if followup_is_missed(fu, today=today)]


def count_missed_promise_followups(queryset=None, *, today: date | None = None) -> int:
    """Count distinct OPEN follow-ups with a CURRENT missed promise (authorized scope).

    Exact FP fulfillment is evaluated in Python after a single candidate fetch.
    Candidate set is restricted to OPEN + CURRENT promises before pagination.
    """
    qs = queryset if queryset is not None else open_followup_queryset()
    qs = qs.filter(
        payment_promises__lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT
    ).distinct()
    # Avoid unused interaction/closure prefetches for summary counting.
    qs = qs.prefetch_related(
        Prefetch(
            "payment_promises",
            queryset=FeeFollowUpPaymentPromise.objects.filter(
                lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT
            ).select_related("created_by", "source_interaction"),
            to_attr="prefetched_current_promises",
        )
    )
    rows = list(qs)
    if not rows:
        return 0
    attach_admission_finance(rows)
    return len(filter_missed_promise_followups(rows, today=today))


def count_active_followups() -> int:
    return open_followup_queryset().count()


def count_pending_closure_requests() -> int:
    return FeeFollowUpClosureRequest.objects.filter(
        status=FeeFollowUpClosureRequestStatus.PENDING
    ).count()


def count_pending_reopened_reviews() -> int:
    return FeeFollowUpReopenReview.objects.filter(
        status=FeeFollowUpReopenReviewStatus.PENDING
    ).count()


def build_primary_workspace_metrics(*, user) -> dict:
    """Full authorized workspace scope (not current tab filters)."""
    overall_qs = pending_fee_base_queryset()
    overall_summary = aggregate_pending_summary(overall_qs)
    dues_summary = aggregate_portfolio_due_summary(overall_qs)
    can_fu = can_view_fee_followups(user)
    active_count = count_active_followups() if can_fu else 0
    missed_count = count_missed_promise_followups() if can_fu else 0
    pending_reopen = count_pending_reopened_reviews() if can_fu else 0
    pending_closure = count_pending_closure_requests() if can_fu else 0
    return {
        "overall_summary": overall_summary,
        "dues_summary": dues_summary,
        "active_followups": active_count,
        "missed_promises": missed_count,
        "pending_reopened_reviews": pending_reopen,
        "pending_closure_requests": pending_closure,
        "can_view_followups": can_fu,
    }


def build_primary_summary_cards(metrics: dict) -> list[dict]:
    overall = metrics["overall_summary"]
    dues = metrics["dues_summary"]
    cards = [
        {
            "key": "outstanding",
            "label": "Total Outstanding Fees",
            "value": format_inr(overall["total_outstanding"]),
            "hint": f"{overall['pending_count']} pending admissions · full workspace scope",
            "icon": "bi-exclamation-circle",
            "tone": "warning",
            "url": workspace_url(TAB_OUTSTANDING),
        },
        {
            "key": "overdue_fees",
            "label": "Confirmed Overdue Fees",
            "value": format_inr(dues.confirmed_overdue),
            "hint": f"{dues.overdue_admission_count} admissions · confirmed scheduled only",
            "icon": "bi-calendar-x",
            "tone": "danger",
            "url": workspace_url(TAB_INSTALLMENTS, due_category=DUE_CATEGORY_OVERDUE),
        },
        {
            "key": "due_today_fees",
            "label": "Confirmed Due Today Fees",
            "value": format_inr(dues.due_today),
            "hint": f"{dues.due_today_admission_count} admissions · Asia/Kolkata today",
            "icon": "bi-calendar-day",
            "tone": "warning",
            "url": workspace_url(TAB_INSTALLMENTS, due_category=DUE_CATEGORY_DUE_TODAY),
        },
    ]
    if metrics["can_view_followups"]:
        cards.extend(
            [
                {
                    "key": "active_followups",
                    "label": "Active Follow-ups",
                    "value": metrics["active_followups"],
                    "hint": "Distinct OPEN follow-ups",
                    "icon": "bi-person-lines-fill",
                    "tone": "info",
                    "url": workspace_url(
                        TAB_FOLLOWUPS, fu_class=FU_CLASS_ACTIVE
                    ),
                },
                {
                    "key": "missed_promises",
                    "label": "Missed Payment Promises",
                    "value": metrics["missed_promises"],
                    "hint": "CURRENT promises dynamically missed",
                    "icon": "bi-alarm",
                    "tone": "danger",
                    "url": workspace_url(
                        TAB_FOLLOWUPS, fu_class=FU_CLASS_MISSED
                    ),
                },
                {
                    "key": "pending_reopened",
                    "label": "Pending Reopened Reviews",
                    "value": metrics["pending_reopened_reviews"],
                    "hint": "PENDING reviews only",
                    "icon": "bi-arrow-counterclockwise",
                    "tone": "warning",
                    "url": workspace_url(
                        TAB_REOPENED_REVIEWS,
                        reopen_status=FeeFollowUpReopenReviewStatus.PENDING,
                    ),
                },
                {
                    "key": "pending_closure",
                    "label": "Pending Closure Requests",
                    "value": metrics["pending_closure_requests"],
                    "hint": "Awaiting management decision",
                    "icon": "bi-clipboard-check",
                    "tone": "secondary",
                    "url": workspace_url(
                        TAB_CLOSURE_REQUESTS,
                        closure_status=FeeFollowUpClosureRequestStatus.PENDING,
                    ),
                },
            ]
        )
    return cards


class FeeFollowUpWorkspaceFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=100)
    fu_class = forms.ChoiceField(
        required=False,
        choices=FOLLOWUP_CLASSIFICATION_CHOICES,
    )
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    batch = forms.ModelChoiceField(
        required=False,
        queryset=Batch.objects.none(),
        empty_label="All batches",
    )
    assigned_to = forms.ModelChoiceField(
        required=False,
        queryset=User.objects.none(),
        empty_label="All assigned staff",
    )
    priority = forms.ChoiceField(
        required=False,
        choices=[("", "All priorities")] + list(FeeFollowUpPriority.choices),
    )
    my_followups = forms.BooleanField(required=False)
    date_from = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[(str(s), str(s)) for s in PAGE_SIZE_CHOICES],
        coerce=int,
        empty_value=DEFAULT_PAGE_SIZE,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_fu_ws_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name", "id")
        self.fields["course"].label_from_instance = (
            lambda c: c.name if c.is_active else f"{c.name} (inactive)"
        )
        self.fields["batch"].queryset = Batch.objects.select_related("course").order_by(
            "-start_date", "-id"
        )
        self.fields["batch"].label_from_instance = (
            lambda b: f"{b.batch_number} — {b.course.name}"
        )
        # Include inactive assigned users for historical discovery.
        assignee_ids = (
            FeeFollowUp.objects.order_by()
            .values_list("assigned_to_id", flat=True)
            .distinct()
        )
        self.fields["assigned_to"].queryset = User.objects.filter(
            pk__in=assignee_ids
        ).order_by("first_name", "username")
        self.fields["assigned_to"].label_from_instance = (
            lambda u: (
                f"{u.get_full_name() or u.username}"
                + ("" if u.is_active else " (inactive)")
            )
        )
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Student, mobile, admission, or FUP number",
                "autocomplete": "off",
            }
        )
        for name in ("fu_class", "course", "batch", "assigned_to", "priority", "page_size"):
            self.fields[name].widget.attrs["class"] = "form-select"
        for name in ("date_from", "date_to"):
            self.fields[name].widget.attrs["class"] = "form-control"
        self.fields["my_followups"].widget.attrs["class"] = "form-check-input"
        self.fields["fu_class"].initial = DEFAULT_FOLLOWUP_CLASSIFICATION
        self.fields["page_size"].initial = DEFAULT_PAGE_SIZE

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_fu_class(self):
        value = (self.cleaned_data.get("fu_class") or DEFAULT_FOLLOWUP_CLASSIFICATION)
        value = value.strip().lower()
        if value not in FOLLOWUP_CLASSIFICATION_VALUES:
            return DEFAULT_FOLLOWUP_CLASSIFICATION
        return value

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or DEFAULT_PAGE_SIZE
        if page_size not in PAGE_SIZE_CHOICES:
            return DEFAULT_PAGE_SIZE
        return page_size


class ClosureRequestWorkspaceFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=100)
    closure_status = forms.ChoiceField(
        required=False,
        choices=CLOSURE_STATUS_CHOICES,
    )
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    batch = forms.ModelChoiceField(
        required=False,
        queryset=Batch.objects.none(),
        empty_label="All batches",
    )
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[(str(s), str(s)) for s in PAGE_SIZE_CHOICES],
        coerce=int,
        empty_value=DEFAULT_PAGE_SIZE,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_cr_ws_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name", "id")
        self.fields["batch"].queryset = Batch.objects.select_related("course").order_by(
            "-start_date", "-id"
        )
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Student, admission, or FUP number",
                "autocomplete": "off",
            }
        )
        for name in ("closure_status", "course", "batch", "page_size"):
            self.fields[name].widget.attrs["class"] = "form-select"
        self.fields["closure_status"].initial = DEFAULT_CLOSURE_STATUS
        self.fields["page_size"].initial = DEFAULT_PAGE_SIZE

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_closure_status(self):
        value = (
            self.cleaned_data.get("closure_status") or DEFAULT_CLOSURE_STATUS
        ).strip().upper()
        allowed = {v for v, _ in CLOSURE_STATUS_CHOICES}
        if value not in allowed:
            return DEFAULT_CLOSURE_STATUS
        return value

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or DEFAULT_PAGE_SIZE
        if page_size not in PAGE_SIZE_CHOICES:
            return DEFAULT_PAGE_SIZE
        return page_size


class ReopenedReviewWorkspaceFilterForm(forms.Form):
    q = forms.CharField(required=False, max_length=100)
    reopen_status = forms.ChoiceField(
        required=False,
        choices=REOPEN_STATUS_CHOICES,
    )
    course = forms.ModelChoiceField(
        required=False,
        queryset=Course.objects.none(),
        empty_label="All courses",
    )
    batch = forms.ModelChoiceField(
        required=False,
        queryset=Batch.objects.none(),
        empty_label="All batches",
    )
    page_size = forms.TypedChoiceField(
        required=False,
        choices=[(str(s), str(s)) for s in PAGE_SIZE_CHOICES],
        coerce=int,
        empty_value=DEFAULT_PAGE_SIZE,
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("auto_id", "id_rr_ws_%s")
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = Course.objects.order_by("name", "id")
        self.fields["batch"].queryset = Batch.objects.select_related("course").order_by(
            "-start_date", "-id"
        )
        self.fields["q"].widget.attrs.update(
            {
                "class": "form-control",
                "placeholder": "Student, admission, or previous FUP",
                "autocomplete": "off",
            }
        )
        for name in ("reopen_status", "course", "batch", "page_size"):
            self.fields[name].widget.attrs["class"] = "form-select"
        self.fields["reopen_status"].initial = DEFAULT_REOPEN_STATUS
        self.fields["page_size"].initial = DEFAULT_PAGE_SIZE

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_reopen_status(self):
        value = (
            self.cleaned_data.get("reopen_status") or DEFAULT_REOPEN_STATUS
        ).strip().upper()
        allowed = {v for v, _ in REOPEN_STATUS_CHOICES}
        if value not in allowed:
            return DEFAULT_REOPEN_STATUS
        return value

    def clean_page_size(self):
        page_size = self.cleaned_data.get("page_size") or DEFAULT_PAGE_SIZE
        if page_size not in PAGE_SIZE_CHOICES:
            return DEFAULT_PAGE_SIZE
        return page_size


def _pk_str(obj):
    return str(obj.pk) if obj else ""


def parse_followup_workspace_filters(request):
    raw = {
        "q": request.GET.get("q", ""),
        "fu_class": (request.GET.get("fu_class") or DEFAULT_FOLLOWUP_CLASSIFICATION)
        .strip()
        .lower(),
        "course": request.GET.get("course", ""),
        "batch": request.GET.get("batch", ""),
        "assigned_to": request.GET.get("assigned_to", ""),
        "priority": (request.GET.get("priority") or "").strip().upper(),
        "my_followups": request.GET.get("my_followups", ""),
        "date_from": request.GET.get("date_from", ""),
        "date_to": request.GET.get("date_to", ""),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    if raw["fu_class"] not in FOLLOWUP_CLASSIFICATION_VALUES:
        raw["fu_class"] = DEFAULT_FOLLOWUP_CLASSIFICATION
    # Never accept arbitrary user id as My Follow-ups substitute.
    raw["my_followups"] = "1" if raw["my_followups"] in {"1", "true", "on", "yes"} else ""
    form = FeeFollowUpWorkspaceFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}
    if is_valid:
        filters = {
            "q": cleaned.get("q", ""),
            "fu_class": cleaned.get("fu_class") or DEFAULT_FOLLOWUP_CLASSIFICATION,
            "course": _pk_str(cleaned.get("course")),
            "batch": _pk_str(cleaned.get("batch")),
            "assigned_to": _pk_str(cleaned.get("assigned_to")),
            "priority": cleaned.get("priority") or "",
            "my_followups": bool(cleaned.get("my_followups")),
            "date_from": cleaned.get("date_from"),
            "date_to": cleaned.get("date_to"),
            "page_size": cleaned.get("page_size") or DEFAULT_PAGE_SIZE,
        }
    else:
        filters = {
            "q": "",
            "fu_class": DEFAULT_FOLLOWUP_CLASSIFICATION,
            "course": "",
            "batch": "",
            "assigned_to": "",
            "priority": "",
            "my_followups": False,
            "date_from": None,
            "date_to": None,
            "page_size": DEFAULT_PAGE_SIZE,
        }
    return form, filters


def parse_closure_workspace_filters(request):
    raw = {
        "q": request.GET.get("q", ""),
        "closure_status": (
            request.GET.get("closure_status") or DEFAULT_CLOSURE_STATUS
        ).strip().upper(),
        "course": request.GET.get("course", ""),
        "batch": request.GET.get("batch", ""),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    form = ClosureRequestWorkspaceFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}
    if is_valid:
        filters = {
            "q": cleaned.get("q", ""),
            "closure_status": cleaned.get("closure_status") or DEFAULT_CLOSURE_STATUS,
            "course": _pk_str(cleaned.get("course")),
            "batch": _pk_str(cleaned.get("batch")),
            "page_size": cleaned.get("page_size") or DEFAULT_PAGE_SIZE,
        }
    else:
        filters = {
            "q": "",
            "closure_status": DEFAULT_CLOSURE_STATUS,
            "course": "",
            "batch": "",
            "page_size": DEFAULT_PAGE_SIZE,
        }
    return form, filters


def parse_reopen_workspace_filters(request):
    raw = {
        "q": request.GET.get("q", ""),
        "reopen_status": (
            request.GET.get("reopen_status") or DEFAULT_REOPEN_STATUS
        ).strip().upper(),
        "course": request.GET.get("course", ""),
        "batch": request.GET.get("batch", ""),
        "page_size": request.GET.get("page_size", str(DEFAULT_PAGE_SIZE)),
    }
    form = ReopenedReviewWorkspaceFilterForm(data=raw)
    is_valid = form.is_valid()
    cleaned = form.cleaned_data if is_valid else {}
    if is_valid:
        filters = {
            "q": cleaned.get("q", ""),
            "reopen_status": cleaned.get("reopen_status") or DEFAULT_REOPEN_STATUS,
            "course": _pk_str(cleaned.get("course")),
            "batch": _pk_str(cleaned.get("batch")),
            "page_size": cleaned.get("page_size") or DEFAULT_PAGE_SIZE,
        }
    else:
        filters = {
            "q": "",
            "reopen_status": DEFAULT_REOPEN_STATUS,
            "course": "",
            "batch": "",
            "page_size": DEFAULT_PAGE_SIZE,
        }
    return form, filters


def apply_followup_search_filters(queryset, filters, *, user):
    search = filters.get("q") or ""
    if search:
        queryset = queryset.filter(
            Q(follow_up_number__icontains=search)
            | Q(admission__admission_number__icontains=search)
            | Q(admission__student_name__icontains=search)
            | Q(admission__mobile__icontains=search)
            | Q(admission__course__name__icontains=search)
            | Q(admission__batch__batch_number__icontains=search)
        )
    if filters.get("course"):
        queryset = queryset.filter(admission__course_id=int(filters["course"]))
    if filters.get("batch"):
        queryset = queryset.filter(admission__batch_id=int(filters["batch"]))
    if filters.get("assigned_to"):
        queryset = queryset.filter(assigned_to_id=int(filters["assigned_to"]))
    if filters.get("priority"):
        queryset = queryset.filter(priority=filters["priority"])
    if filters.get("my_followups"):
        queryset = queryset.filter(assigned_to_id=user.pk)
    date_from = filters.get("date_from")
    if date_from:
        queryset = queryset.filter(next_follow_up_date__gte=date_from)
    date_to = filters.get("date_to")
    if date_to:
        queryset = queryset.filter(next_follow_up_date__lte=date_to)
    return queryset


def followup_queryset_for_classification(
    fu_class: str, *, today: date | None = None
):
    as_of = today or business_today()
    if fu_class == FU_CLASS_CLOSED:
        return sort_closed_followups(closed_followup_queryset())
    base = open_followup_queryset()
    if fu_class == FU_CLASS_OVERDUE:
        base = base.filter(next_follow_up_date__lt=as_of)
    elif fu_class == FU_CLASS_DUE_TODAY:
        base = base.filter(next_follow_up_date=as_of)
    elif fu_class == FU_CLASS_UPCOMING:
        base = base.filter(next_follow_up_date__gt=as_of)
    elif fu_class == FU_CLASS_ACTION_DUE:
        # DB03 / DB07 — Overdue + Due Today OPEN follow-ups (read-only filter).
        base = base.filter(next_follow_up_date__lte=as_of)
    elif fu_class == FU_CLASS_MISSED:
        # Candidates only — exact missed filter applied after enrichment.
        base = base.filter(
            payment_promises__lifecycle_status=FeeFollowUpPaymentPromiseLifecycle.CURRENT
        ).distinct()
    return sort_open_followups(base)


def count_followups_for_classification(
    fu_class: str, *, today: date | None = None
) -> int:
    """Distinct OPEN (or CLOSED) follow-ups for an accepted classification."""
    return followup_queryset_for_classification(fu_class, today=today).count()


def count_action_due_followups(*, today: date | None = None) -> int:
    """Overdue + Due Today OPEN follow-ups (DB03 Dues Follow-ups KPI)."""
    return count_followups_for_classification(FU_CLASS_ACTION_DUE, today=today)


def followup_filters_querystring(filters) -> str:
    params = {"tab": TAB_FOLLOWUPS}
    if filters.get("q"):
        params["q"] = filters["q"]
    fu_class = filters.get("fu_class") or DEFAULT_FOLLOWUP_CLASSIFICATION
    if fu_class != DEFAULT_FOLLOWUP_CLASSIFICATION:
        params["fu_class"] = fu_class
    for key in ("course", "batch", "assigned_to", "priority"):
        if filters.get(key):
            params[key] = filters[key]
    if filters.get("my_followups"):
        params["my_followups"] = "1"
    if filters.get("date_from"):
        params["date_from"] = filters["date_from"].isoformat()
    if filters.get("date_to"):
        params["date_to"] = filters["date_to"].isoformat()
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    if page_size != DEFAULT_PAGE_SIZE:
        params["page_size"] = str(page_size)
    return urlencode(params)


def followup_has_active_filters(filters) -> bool:
    return bool(
        filters.get("q")
        or (
            filters.get("fu_class")
            and filters["fu_class"] != DEFAULT_FOLLOWUP_CLASSIFICATION
        )
        or filters.get("course")
        or filters.get("batch")
        or filters.get("assigned_to")
        or filters.get("priority")
        or filters.get("my_followups")
        or filters.get("date_from")
        or filters.get("date_to")
        or (
            filters.get("page_size")
            and filters["page_size"] != DEFAULT_PAGE_SIZE
        )
    )


def build_followup_tab_context(request):
    form, filters = parse_followup_workspace_filters(request)
    fu_class = filters["fu_class"]
    qs = apply_followup_search_filters(
        followup_queryset_for_classification(fu_class),
        filters,
        user=request.user,
    )
    qs = prefetch_followup_list_relations(qs)
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    today = business_today()

    if fu_class == FU_CLASS_MISSED:
        candidates = list(qs)
        attach_admission_finance(candidates)
        filtered = filter_missed_promise_followups(candidates, today=today)
        # Preserve WS03 order already applied on queryset.
        paginator = Paginator(filtered, page_size)
        page_obj = paginator.get_page(request.GET.get("page"))
        follow_ups = list(page_obj.object_list)
    else:
        page_obj = Paginator(qs, page_size).get_page(request.GET.get("page"))
        follow_ups = list(page_obj.object_list)
        attach_admission_finance(follow_ups)

    for follow_up in follow_ups:
        enrich_followup_row(follow_up, user=request.user, today=today)

    return {
        "filter_form": form,
        "filters": filters,
        "follow_ups": follow_ups,
        "page_obj": page_obj,
        "result_count": page_obj.paginator.count,
        "list_query": followup_filters_querystring(filters),
        "has_active_filters": followup_has_active_filters(filters),
        "fu_class": fu_class,
        "fu_class_choices": FOLLOWUP_CLASSIFICATION_CHOICES,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "clear_url": workspace_url(TAB_FOLLOWUPS),
    }


def closure_base_queryset():
    return FeeFollowUpClosureRequest.objects.select_related(
        "follow_up",
        "follow_up__admission",
        "follow_up__admission__course",
        "follow_up__admission__batch",
        "follow_up__assigned_to",
        "requested_by",
        "decided_by",
        "withdrawn_by",
    ).order_by("-requested_at", "-id")


def apply_closure_filters(queryset, filters):
    status = filters.get("closure_status") or DEFAULT_CLOSURE_STATUS
    queryset = queryset.filter(status=status)
    search = filters.get("q") or ""
    if search:
        queryset = queryset.filter(
            Q(follow_up__follow_up_number__icontains=search)
            | Q(follow_up__admission__admission_number__icontains=search)
            | Q(follow_up__admission__student_name__icontains=search)
            | Q(follow_up__admission__mobile__icontains=search)
        )
    if filters.get("course"):
        queryset = queryset.filter(
            follow_up__admission__course_id=int(filters["course"])
        )
    if filters.get("batch"):
        queryset = queryset.filter(
            follow_up__admission__batch_id=int(filters["batch"])
        )
    return queryset


def closure_filters_querystring(filters) -> str:
    params = {"tab": TAB_CLOSURE_REQUESTS}
    status = filters.get("closure_status") or DEFAULT_CLOSURE_STATUS
    if status != DEFAULT_CLOSURE_STATUS:
        params["closure_status"] = status
    if filters.get("q"):
        params["q"] = filters["q"]
    if filters.get("course"):
        params["course"] = filters["course"]
    if filters.get("batch"):
        params["batch"] = filters["batch"]
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    if page_size != DEFAULT_PAGE_SIZE:
        params["page_size"] = str(page_size)
    return urlencode(params)


def build_closure_request_actions(req: FeeFollowUpClosureRequest, *, user) -> list[dict]:
    actions = [
        {
            "label": "View follow-up",
            "url": reverse(
                "fee_followup_detail", kwargs={"pk": req.follow_up_id}
            ),
            "tone": "outline-primary",
        }
    ]
    if req.status != FeeFollowUpClosureRequestStatus.PENDING:
        return actions
    can_decide = can_decide_fee_followup_closure(user)
    is_requester = req.requested_by_id == getattr(user, "pk", None)
    if can_decide and not is_requester:
        actions.append(
            {
                "label": "Approve",
                "url": reverse(
                    "fee_followup_closure_approve", kwargs={"pk": req.follow_up_id}
                ),
                "tone": "success",
            }
        )
        actions.append(
            {
                "label": "Reject",
                "url": reverse(
                    "fee_followup_closure_reject", kwargs={"pk": req.follow_up_id}
                ),
                "tone": "outline-danger",
            }
        )
    if is_requester and can_request_fee_followup_closure(user, req.follow_up):
        actions.append(
            {
                "label": "Withdraw",
                "url": reverse(
                    "fee_followup_closure_withdraw", kwargs={"pk": req.follow_up_id}
                ),
                "tone": "outline-secondary",
            }
        )
    return actions


def build_closure_tab_context(request):
    form, filters = parse_closure_workspace_filters(request)
    qs = apply_closure_filters(closure_base_queryset(), filters)
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = Paginator(qs, page_size).get_page(request.GET.get("page"))
    rows = list(page_obj.object_list)
    follow_ups = [r.follow_up for r in rows]
    attach_admission_finance(follow_ups)
    for req in rows:
        req.finance = getattr(req.follow_up, "finance", {})
        req.reason_preview = (req.request_reason or "")[:120]
        req.quick_actions = build_closure_request_actions(req, user=request.user)
    return {
        "filter_form": form,
        "filters": filters,
        "closure_requests": rows,
        "page_obj": page_obj,
        "result_count": page_obj.paginator.count,
        "list_query": closure_filters_querystring(filters),
        "has_active_filters": bool(
            filters.get("q")
            or filters.get("course")
            or filters.get("batch")
            or (
                filters.get("closure_status")
                and filters["closure_status"] != DEFAULT_CLOSURE_STATUS
            )
            or (
                filters.get("page_size")
                and filters["page_size"] != DEFAULT_PAGE_SIZE
            )
        ),
        "closure_status_choices": CLOSURE_STATUS_CHOICES,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "clear_url": workspace_url(TAB_CLOSURE_REQUESTS),
        "can_decide_closure": can_decide_fee_followup_closure(request.user),
    }


def reopen_base_queryset():
    return FeeFollowUpReopenReview.objects.select_related(
        "admission",
        "admission__course",
        "admission__batch",
        "previous_closed_follow_up",
        "replacement_follow_up",
        "triggered_by",
        "resolved_by",
        "settlement_financial_actor",
    ).order_by("-triggered_at", "-id")


def apply_reopen_filters(queryset, filters):
    status = filters.get("reopen_status") or DEFAULT_REOPEN_STATUS
    queryset = queryset.filter(status=status)
    search = filters.get("q") or ""
    if search:
        queryset = queryset.filter(
            Q(admission__admission_number__icontains=search)
            | Q(admission__student_name__icontains=search)
            | Q(admission__mobile__icontains=search)
            | Q(previous_closed_follow_up__follow_up_number__icontains=search)
            | Q(replacement_follow_up__follow_up_number__icontains=search)
        )
    if filters.get("course"):
        queryset = queryset.filter(admission__course_id=int(filters["course"]))
    if filters.get("batch"):
        queryset = queryset.filter(admission__batch_id=int(filters["batch"]))
    return queryset


def reopen_filters_querystring(filters) -> str:
    params = {"tab": TAB_REOPENED_REVIEWS}
    status = filters.get("reopen_status") or DEFAULT_REOPEN_STATUS
    if status != DEFAULT_REOPEN_STATUS:
        params["reopen_status"] = status
    if filters.get("q"):
        params["q"] = filters["q"]
    if filters.get("course"):
        params["course"] = filters["course"]
    if filters.get("batch"):
        params["batch"] = filters["batch"]
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    if page_size != DEFAULT_PAGE_SIZE:
        params["page_size"] = str(page_size)
    return urlencode(params)


def build_reopen_review_actions(review: FeeFollowUpReopenReview, *, user) -> list[dict]:
    actions = [
        {
            "label": "View review",
            "url": reverse(
                "fee_followup_reopen_review_detail", kwargs={"pk": review.pk}
            ),
            "tone": "outline-primary",
        }
    ]
    if (
        review.status == FeeFollowUpReopenReviewStatus.PENDING
        and can_manage_fee_followup_reopen_review(user)
    ):
        actions.append(
            {
                "label": "Resolve",
                "url": reverse(
                    "fee_followup_reopen_review_resolve", kwargs={"pk": review.pk}
                ),
                "tone": "warning",
            }
        )
    return actions


def build_reopen_tab_context(request):
    form, filters = parse_reopen_workspace_filters(request)
    qs = apply_reopen_filters(reopen_base_queryset(), filters)
    page_size = filters.get("page_size") or DEFAULT_PAGE_SIZE
    page_obj = Paginator(qs, page_size).get_page(request.GET.get("page"))
    rows = list(page_obj.object_list)
    admissions = [r.admission for r in rows]
    finance_by_id = {}
    if admissions:
        for admission in annotate_financials(
            type(admissions[0]).objects.filter(pk__in=[a.pk for a in admissions])
        ):
            finance_by_id[admission.pk] = financial_summary_from_annotation(admission)
    empty_finance = {
        "agreed_fee": ZERO,
        "total_paid": ZERO,
        "outstanding": ZERO,
        "payment_status": "",
        "payment_status_label": "",
    }
    for review in rows:
        review.finance = finance_by_id.get(review.admission_id, empty_finance)
        review.quick_actions = build_reopen_review_actions(review, user=request.user)
    return {
        "filter_form": form,
        "filters": filters,
        "reopened_reviews": rows,
        "page_obj": page_obj,
        "result_count": page_obj.paginator.count,
        "list_query": reopen_filters_querystring(filters),
        "has_active_filters": bool(
            filters.get("q")
            or filters.get("course")
            or filters.get("batch")
            or (
                filters.get("reopen_status")
                and filters["reopen_status"] != DEFAULT_REOPEN_STATUS
            )
            or (
                filters.get("page_size")
                and filters["page_size"] != DEFAULT_PAGE_SIZE
            )
        ),
        "reopen_status_choices": REOPEN_STATUS_CHOICES,
        "page_size_choices": PAGE_SIZE_CHOICES,
        "clear_url": workspace_url(TAB_REOPENED_REVIEWS),
        "can_manage_reopen": can_manage_fee_followup_reopen_review(request.user),
    }


def outstanding_list_query_with_tab(filters, tab: str) -> str:
    base = outstanding_filters_querystring(filters)
    prefix = f"tab={tab}"
    return f"{prefix}&{base}" if base else prefix


# Re-export outstanding helpers used by the view for a single import surface.
__all__ = [
    "DEFAULT_TAB",
    "FOLLOWUP_TABS",
    "TAB_CLOSURE_REQUESTS",
    "TAB_FOLLOWUPS",
    "TAB_INSTALLMENTS",
    "TAB_OUTSTANDING",
    "TAB_REOPENED_REVIEWS",
    "TAB_VALUES",
    "WORKSPACE_TABS",
    "apply_fee_dues_filters",
    "apply_fee_dues_sort",
    "build_closure_tab_context",
    "build_followup_tab_context",
    "build_primary_summary_cards",
    "build_primary_workspace_metrics",
    "build_reopen_tab_context",
    "FU_CLASS_ACTION_DUE",
    "count_action_due_followups",
    "count_active_followups",
    "count_followups_for_classification",
    "count_missed_promise_followups",
    "count_pending_closure_requests",
    "count_pending_reopened_reviews",
    "followup_queryset_for_classification",
    "outstanding_has_active_filters",
    "outstanding_list_query_with_tab",
    "parse_fee_dues_filters",
    "parse_workspace_tab",
    "pending_fee_base_queryset",
    "resolve_workspace_tab",
    "workspace_tab_allowed",
    "workspace_url",
]
