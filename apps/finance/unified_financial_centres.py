"""Centre-wise unified financial reporting (P020-B4 / C90).

Read-only. Reuses B1–B3 auth/date/envelope contracts and domain helpers.
Groups by stable Centre PK identity — never by display name alone.
Student Centre-sliced metrics remain unavailable (FI17).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from apps.core.centre_memberships import get_authorized_centre_ids
from apps.core.models import Centre

from .services import quantize_money
from .unified_financial_reporting import (
    ZERO,
    CentreScopeMode,
    MetricAvailability,
    MetricEnvelope,
    ReasonCode,
    UnifiedFinanceAuthContext,
    UnifiedFinanceDateContext,
    _unavailable,
    evaluate_metric,
    get_metric_definition,
    resolve_auth_context,
    resolve_date_context,
)


# Activity + balance metrics that are Centre-attributable (expense / faculty).
CENTRE_ACTIVITY_METRIC_IDS = (
    "UF-EXP-GROSS",
    "UF-EXP-VALID",
    "UF-EXP-REV",
    "UF-EXP-NET",
    "UF-FC-GROSS",
    "UF-FC-VALID",
    "UF-FC-REV",
    "UF-FC-NET",
    "UF-OUT-VALID",
)

CENTRE_BALANCE_METRIC_IDS = (
    "UF-EXP-VENDOR",
    "UF-EXP-REIMB",
    "UF-EXP-PEND",
    "UF-EXP-RETRO",
    "UF-FC-PAY",
    "UF-FC-PEND",
    "UF-FC-UNPAID",
    "UF-FC-PARTIAL",
    "UF-PAY-TOTAL",
)

# Explicitly unavailable when Centre-sliced (selected Centre request).
CENTRE_SLICED_STUDENT_METRIC_IDS = frozenset(
    {
        "UF-STU-GROSS",
        "UF-STU-VALID",
        "UF-STU-REV",
        "UF-STU-NET",
        "UF-STU-RECV",
        "UF-STU-PEND-ADM",
        "UF-STU-OD",
        "UF-STU-DUE-TODAY",
        "UF-STU-UPCOMING",
        "UF-STU-UNSCHED",
        "UF-STU-REVIEW",
        "UF-DIFF-CO",
        "UF-DIFF-NET",
        "UF-DIFF-RP",
    }
)


def student_centre_slice_unavailable(
    metric_id: str,
    auth: UnifiedFinanceAuthContext,
    date_ctx: UnifiedFinanceDateContext | None = None,
) -> MetricEnvelope:
    """FI17: Centre-sliced student / DIFF metrics have no reliable attribution."""
    definition = get_metric_definition(metric_id)
    if definition is None:
        raise KeyError(metric_id)
    if metric_id == "UF-DIFF-RP":
        from .unified_financial_reporting import ImplementationStatus, MetricAvailability as MA

        return _unavailable(
            definition,
            reason=ReasonCode.METRIC_DEFERRED,
            message="UF-DIFF-RP remains deferred.",
            availability=MA.DEFERRED,
            date_ctx=date_ctx,
            auth=auth,
        )
    return _unavailable(
        definition,
        reason=ReasonCode.LEGACY_STUDENT_CENTRE_UNSCOPED,
        message=(
            "Student finance Centre ownership is not attributable; "
            "Centre-sliced student metrics are unavailable (FI17)."
        ),
        date_ctx=date_ctx,
        auth=auth,
    )


def is_centre_sliced_request(auth: UnifiedFinanceAuthContext) -> bool:
    """True when the caller requested an explicit Centre selection."""
    return auth.centre_scope_mode == CentreScopeMode.SELECTED


def resolve_comparison_centre_ids(
    user,
    *,
    selected_centre_ids: set[int] | frozenset[int] | list[int] | None = None,
) -> tuple[frozenset[int], UnifiedFinanceAuthContext | MetricEnvelope]:
    """
    Resolve Centre PKs for comparison / all-authorized aggregation.

    Returns (centre_ids, auth) on success.
    If unauthorized selection, returns (frozenset(), restricted-like auth with NONE mode)
    — callers should check auth.centre_scope_mode / selected subset.
    """
    auth = resolve_auth_context(user, selected_centre_ids=selected_centre_ids)
    if selected_centre_ids:
        requested = frozenset(int(x) for x in selected_centre_ids)
        live = frozenset(get_authorized_centre_ids(user)) if user is not None else frozenset()
        if requested and not requested.issubset(live):
            return frozenset(), auth  # auth already NONE / empty selected
        # Deduplicate via frozenset; preserve only authorized
        return requested, auth
    # All authorized (or org-wide active set)
    return frozenset(auth.selected_centre_ids), auth


@dataclass(frozen=True)
class CentreMetricCell:
    metric_id: str
    availability: str
    amount: Decimal | None
    count: int | None
    reason_code: str
    as_of: str | None
    period_start: str | None
    period_end: str | None


@dataclass(frozen=True)
class CentreComparisonRow:
    centre_id: int
    centre_code: str
    centre_name: str
    metrics: dict[str, CentreMetricCell]


@dataclass(frozen=True)
class CentreComparisonResult:
    scope_mode: str
    centre_ids: tuple[int, ...]
    as_of: str
    period_start: str
    period_end: str
    rows: tuple[CentreComparisonRow, ...]
    aggregates: dict[str, CentreMetricCell]
    reconciles: bool
    student_centre_attributable: bool = False


def _cell_from_envelope(env: MetricEnvelope) -> CentreMetricCell:
    return CentreMetricCell(
        metric_id=env.metric_id,
        availability=env.availability.value if hasattr(env.availability, "value") else str(env.availability),
        amount=env.amount,
        count=env.count,
        reason_code=env.reason_code.value if hasattr(env.reason_code, "value") else str(env.reason_code),
        as_of=env.as_of.isoformat() if env.as_of else None,
        period_start=env.period_start.isoformat() if env.period_start else None,
        period_end=env.period_end.isoformat() if env.period_end else None,
    )


def _centre_label(centre: Centre) -> tuple[str, str]:
    return centre.code or "", centre.name or f"Centre #{centre.pk}"


def evaluate_for_centre(
    user,
    metric_id: str,
    centre_id: int,
    *,
    preset: str | None = None,
    start=None,
    end=None,
    as_of=None,
) -> MetricEnvelope:
    """Evaluate one metric for a single Centre PK (stable identity)."""
    if metric_id in CENTRE_SLICED_STUDENT_METRIC_IDS:
        auth = resolve_auth_context(user, selected_centre_ids={centre_id})
        date_ctx = resolve_date_context(preset=preset, start=start, end=end, as_of=as_of)
        return student_centre_slice_unavailable(metric_id, auth, date_ctx)
    return evaluate_metric(
        user,
        metric_id,
        preset=preset,
        start=start,
        end=end,
        as_of=as_of,
        selected_centre_ids={centre_id},
    )


def centre_comparison_report(
    user,
    *,
    metric_ids: tuple[str, ...] | list[str] | None = None,
    selected_centre_ids: set[int] | frozenset[int] | list[int] | None = None,
    preset: str | None = None,
    start=None,
    end=None,
    as_of=None,
) -> CentreComparisonResult | dict[str, Any]:
    """
    Backend Centre comparison (no UI).

    Unauthorized Centre selection → restricted dict (no rows / no amounts).
    Groups by Centre.pk. Display labels from current Centre master;
    financial attribution uses payment/expense Centre FKs and snapshots.
    """
    metrics = tuple(
        metric_ids
        or (
            "UF-EXP-VALID",
            "UF-FC-VALID",
            "UF-OUT-VALID",
            "UF-EXP-VENDOR",
            "UF-EXP-REIMB",
            "UF-FC-PAY",
            "UF-PAY-TOTAL",
            "UF-EXP-PEND",
            "UF-FC-PEND",
            "UF-EXP-RETRO",
        )
    )
    centre_ids, auth = resolve_comparison_centre_ids(
        user, selected_centre_ids=selected_centre_ids
    )
    date_ctx = resolve_date_context(preset=preset, start=start, end=end, as_of=as_of)

    if selected_centre_ids:
        requested = frozenset(int(x) for x in selected_centre_ids)
        if not requested.issubset(auth.authorized_centre_ids) or auth.centre_scope_mode == CentreScopeMode.NONE:
            return {
                "availability": MetricAvailability.RESTRICTED.value,
                "reason_code": ReasonCode.CENTRE_SCOPE_DENIED.value,
                "message": "Selected Centre is not authorized.",
                "rows": (),
                "aggregates": {},
            }

    if not auth.is_authenticated:
        return {
            "availability": MetricAvailability.RESTRICTED.value,
            "reason_code": ReasonCode.AUTH_REQUIRED.value,
            "message": "Authentication required.",
            "rows": (),
            "aggregates": {},
        }

    centres = {
        c.pk: c
        for c in Centre.objects.filter(pk__in=centre_ids).order_by("name", "id")
    }
    # Stable order by PK then name
    ordered_ids = tuple(sorted(centre_ids, key=lambda cid: (centres.get(cid).name if centres.get(cid) else "", cid)))

    rows: list[CentreComparisonRow] = []
    for cid in ordered_ids:
        centre = centres.get(cid)
        if centre is None:
            continue
        code, name = _centre_label(centre)
        cells: dict[str, CentreMetricCell] = {}
        for mid in metrics:
            env = evaluate_for_centre(
                user, mid, cid, preset=preset, start=start, end=end, as_of=as_of
            )
            cells[mid] = _cell_from_envelope(env)
        rows.append(
            CentreComparisonRow(
                centre_id=cid,
                centre_code=code,
                centre_name=name,
                metrics=cells,
            )
        )

    # Aggregate via all-authorized / selected set (same population) — not sum of
    # unauthorized helpers. Use evaluate_metric once for the full authorized set.
    agg_selected = set(centre_ids) if centre_ids else None
    aggregates: dict[str, CentreMetricCell] = {}
    for mid in metrics:
        if mid in CENTRE_SLICED_STUDENT_METRIC_IDS:
            env = student_centre_slice_unavailable(mid, auth, date_ctx)
        elif agg_selected and len(agg_selected) == 1:
            env = evaluate_metric(
                user,
                mid,
                preset=preset,
                start=start,
                end=end,
                as_of=as_of,
                selected_centre_ids=agg_selected,
            )
        elif agg_selected:
            # Multi-centre: evaluate without narrowing when set equals full authorized;
            # otherwise SELECTED multi-id path on existing helpers.
            if agg_selected == set(auth.authorized_centre_ids):
                env = evaluate_metric(
                    user, mid, preset=preset, start=start, end=end, as_of=as_of
                )
            else:
                env = evaluate_metric(
                    user,
                    mid,
                    preset=preset,
                    start=start,
                    end=end,
                    as_of=as_of,
                    selected_centre_ids=agg_selected,
                )
        else:
            env = evaluate_metric(
                user, mid, preset=preset, start=start, end=end, as_of=as_of
            )
        aggregates[mid] = _cell_from_envelope(env)

    reconciles = _reconcile_comparison(rows, aggregates, metrics)
    return CentreComparisonResult(
        scope_mode=auth.centre_scope_mode.value,
        centre_ids=ordered_ids,
        as_of=date_ctx.as_of.isoformat(),
        period_start=date_ctx.period.start.isoformat(),
        period_end=date_ctx.period.end.isoformat(),
        rows=tuple(rows),
        aggregates=aggregates,
        reconciles=reconciles,
        student_centre_attributable=False,
    )


def _reconcile_comparison(
    rows: list[CentreComparisonRow],
    aggregates: dict[str, CentreMetricCell],
    metrics: tuple[str, ...],
) -> bool:
    """Sum of available Centre cells must equal aggregate when partition complete."""
    for mid in metrics:
        if mid in CENTRE_SLICED_STUDENT_METRIC_IDS:
            continue
        agg = aggregates.get(mid)
        if agg is None or agg.availability != MetricAvailability.AVAILABLE.value:
            continue
        if agg.amount is None:
            continue
        total = ZERO
        for row in rows:
            cell = row.metrics.get(mid)
            if cell is None or cell.availability != MetricAvailability.AVAILABLE.value:
                return False
            if cell.amount is None:
                return False
            total = quantize_money(total + cell.amount)
        if total != agg.amount:
            return False
    return True


def centre_monthly_activity(
    user,
    *,
    domain: str,
    centre_id: int,
    months: int = 6,
    as_of=None,
) -> list[dict] | dict:
    """Monthly activity for one authorized Centre (expense or faculty). No charts."""
    from .unified_financial_activity import monthly_activity_series

    auth = resolve_auth_context(user, selected_centre_ids={centre_id})
    if auth.centre_scope_mode == CentreScopeMode.NONE:
        return {
            "availability": MetricAvailability.RESTRICTED.value,
            "reason_code": ReasonCode.CENTRE_SCOPE_DENIED.value,
            "series": [],
        }
    if domain == "student":
        return {
            "availability": MetricAvailability.UNAVAILABLE.value,
            "reason_code": ReasonCode.LEGACY_STUDENT_CENTRE_UNSCOPED.value,
            "series": [],
        }
    series = monthly_activity_series(
        domain=domain,
        user=user,
        auth=auth,
        months=months,
        as_of=as_of,
    )
    return {
        "availability": MetricAvailability.AVAILABLE.value,
        "centre_id": centre_id,
        "domain": domain,
        "series": series,
    }


def list_centre_reporting_metric_ids() -> tuple[str, ...]:
    return tuple(sorted(set(CENTRE_ACTIVITY_METRIC_IDS) | set(CENTRE_BALANCE_METRIC_IDS)))
