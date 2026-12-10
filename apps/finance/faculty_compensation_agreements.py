"""Faculty compensation agreement configuration services (P019-B1).

Configuration only — never creates Expense, Payment, entitlement, or payout rows.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.core.centre_memberships import (
    can_access_centre,
    get_authorized_centres,
    require_centre_access,
    scope_queryset_by_centre,
)
from apps.core.models import Centre
from apps.courses.models import Course
from apps.faculty.models import Faculty
from common.permissions import (
    can_manage_faculty_compensation_agreements,
    can_view_faculty_compensation_agreements,
)

from .models import (
    FacultyCompensationAgreement,
    FacultyCompensationAgreementChangeHistory,
    FacultyCompensationAgreementSequence,
)

logger = logging.getLogger(__name__)

MONEY_QUANTUM = Decimal("0.01")
PERCENT_QUANTUM = Decimal("0.01")
FIXED_MAX = Decimal("99999999.99")
PERCENT_MIN = Decimal("0.01")
PERCENT_MAX = Decimal("100.00")
NOTES_MAX = 2000
REASON_MAX = 2000


def business_today() -> date:
    return timezone.localdate()


def _quantize_money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def _quantize_percent(value: Decimal) -> Decimal:
    return value.quantize(PERCENT_QUANTUM, rounding=ROUND_HALF_UP)


def _as_decimal(raw, *, field: str) -> Decimal:
    if raw is None or raw == "":
        raise ValidationError({field: "This field is required."})
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError({field: "Enter a valid number."}) from exc
    if not value.is_finite():
        raise ValidationError({field: "Enter a valid number."})
    return value


def _normalize_notes(raw: str | None) -> str:
    notes = "" if raw is None else str(raw).strip()
    if len(notes) > NOTES_MAX:
        raise ValidationError({"notes": f"Notes cannot exceed {NOTES_MAX} characters."})
    return notes


def _normalize_reason(raw: str | None, *, required: bool, field: str = "reason") -> str:
    reason = "" if raw is None else str(raw).strip()
    if required and not reason:
        raise ValidationError({field: "A reason is required."})
    if len(reason) > REASON_MAX:
        raise ValidationError({field: f"Reason cannot exceed {REASON_MAX} characters."})
    return reason


def _require_manage_actor(actor) -> None:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_manage_faculty_compensation_agreements(actor):
        raise ValidationError(
            "You do not have permission to manage faculty compensation configurations."
        )


def _require_view_actor(actor) -> None:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_view_faculty_compensation_agreements(actor):
        raise ValidationError(
            "You do not have permission to view faculty compensation configurations."
        )


@dataclass(frozen=True)
class NormalizedAgreementInput:
    faculty: Faculty
    centre: Centre
    course: Course
    scheme: str
    fixed_amount: Decimal | None
    percent_rate: Decimal | None
    effective_from: date
    effective_to: date | None
    notes: str


def normalize_scheme_fields(*, scheme: str, fixed_amount=None, percent_rate=None):
    scheme = (scheme or "").strip().upper()
    if scheme == "PERCENT":
        scheme = FacultyCompensationAgreement.Scheme.PERCENT_COLLECTIONS
    if scheme not in FacultyCompensationAgreement.Scheme.values:
        raise ValidationError({"scheme": "Select FIXED or PERCENT."})
    if scheme == FacultyCompensationAgreement.Scheme.FIXED:
        raw = _as_decimal(fixed_amount, field="fixed_amount")
        if raw <= 0:
            raise ValidationError({"fixed_amount": "Fixed amount must be greater than zero."})
        if raw != _quantize_money(raw):
            raise ValidationError(
                {"fixed_amount": "Use at most two decimal places for amounts."}
            )
        amount = _quantize_money(raw)
        if amount > FIXED_MAX:
            raise ValidationError(
                {"fixed_amount": f"Fixed amount cannot exceed {FIXED_MAX}."}
            )
        if percent_rate not in (None, ""):
            raise ValidationError(
                {"percent_rate": "Percentage is not used for FIXED configurations."}
            )
        return scheme, amount, None

    rate = _as_decimal(percent_rate, field="percent_rate")
    if rate != _quantize_percent(rate):
        raise ValidationError(
            {"percent_rate": "Use at most two decimal places for percentages."}
        )
    rate = _quantize_percent(rate)
    if rate < PERCENT_MIN or rate > PERCENT_MAX:
        raise ValidationError(
            {
                "percent_rate": (
                    f"Percentage must be between {PERCENT_MIN} and {PERCENT_MAX}."
                )
            }
        )
    if fixed_amount not in (None, ""):
        raise ValidationError(
            {"fixed_amount": "Fixed amount is not used for PERCENT configurations."}
        )
    return scheme, None, rate


def normalize_effective_dates(*, effective_from, effective_to=None):
    if effective_from is None or effective_from == "":
        raise ValidationError({"effective_from": "Effective start date is required."})
    if not isinstance(effective_from, date):
        raise ValidationError({"effective_from": "Enter a valid start date."})
    end = effective_to
    if end in ("", None):
        end = None
    elif not isinstance(end, date):
        raise ValidationError({"effective_to": "Enter a valid end date."})
    if end is not None and end < effective_from:
        raise ValidationError(
            {"effective_to": "End date cannot be before the start date."}
        )
    return effective_from, end


def _validate_faculty_course_eligibility(*, faculty: Faculty, course: Course) -> None:
    if not faculty.is_active:
        raise ValidationError({"faculty": "Select an active faculty member."})
    if not course.is_active:
        raise ValidationError({"course": "Select an active course."})
    if not faculty.courses.filter(pk=course.pk).exists():
        raise ValidationError(
            {
                "course": (
                    "Selected course is not in this faculty member's eligible courses. "
                    "Update Faculty Master first."
                )
            }
        )


def _ranges_overlap(
    start_a: date, end_a: date | None, start_b: date, end_b: date | None
) -> bool:
    a_end = end_a or date.max
    b_end = end_b or date.max
    return start_a <= b_end and start_b <= a_end


def find_overlapping_active_agreements(
    *,
    faculty_id: int,
    centre_id: int,
    course_id: int,
    effective_from: date,
    effective_to: date | None,
    exclude_pk=None,
):
    qs = FacultyCompensationAgreement.objects.filter(
        faculty_id=faculty_id,
        centre_id=centre_id,
        course_id=course_id,
        status=FacultyCompensationAgreement.Status.ACTIVE,
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    conflicts = []
    for row in qs:
        if _ranges_overlap(
            effective_from, effective_to, row.effective_from, row.effective_to
        ):
            conflicts.append(row)
    return conflicts


def assert_no_active_overlap(
    *,
    faculty_id: int,
    centre_id: int,
    course_id: int,
    effective_from: date,
    effective_to: date | None,
    exclude_pk=None,
) -> None:
    conflicts = find_overlapping_active_agreements(
        faculty_id=faculty_id,
        centre_id=centre_id,
        course_id=course_id,
        effective_from=effective_from,
        effective_to=effective_to,
        exclude_pk=exclude_pk,
    )
    if conflicts:
        raise ValidationError(
            {
                "effective_from": (
                    "An active configuration already covers this faculty, course, "
                    "and centre for an overlapping effective period."
                )
            }
        )


def normalize_agreement_input(
    *,
    actor,
    faculty,
    centre,
    course,
    scheme,
    fixed_amount=None,
    percent_rate=None,
    effective_from=None,
    effective_to=None,
    notes="",
    require_active_eligibility: bool = True,
) -> NormalizedAgreementInput:
    _require_manage_actor(actor)
    if faculty is None:
        raise ValidationError({"faculty": "Faculty is required."})
    if centre is None:
        raise ValidationError({"centre": "Centre is required."})
    if course is None:
        raise ValidationError({"course": "Course is required."})
    require_centre_access(actor, centre)
    if not centre.is_active:
        raise ValidationError({"centre": "Select an active centre."})
    if require_active_eligibility:
        _validate_faculty_course_eligibility(faculty=faculty, course=course)
    scheme, amount, rate = normalize_scheme_fields(
        scheme=scheme, fixed_amount=fixed_amount, percent_rate=percent_rate
    )
    start, end = normalize_effective_dates(
        effective_from=effective_from, effective_to=effective_to
    )
    return NormalizedAgreementInput(
        faculty=faculty,
        centre=centre,
        course=course,
        scheme=scheme,
        fixed_amount=amount,
        percent_rate=rate,
        effective_from=start,
        effective_to=end,
        notes=_normalize_notes(notes),
    )


def allocate_agreement_number(*, when: date | None = None) -> str:
    """Allocate next FCA-YYYY-#### under row lock. Call inside an open transaction."""
    day = when or business_today()
    year = day.year
    seq = (
        FacultyCompensationAgreementSequence.objects.select_for_update(of=("self",))
        .filter(year=year)
        .first()
    )
    if seq is None:
        try:
            FacultyCompensationAgreementSequence.objects.create(year=year, next_value=1)
        except IntegrityError:
            pass
        seq = FacultyCompensationAgreementSequence.objects.select_for_update(
            of=("self",)
        ).get(year=year)
    if seq.next_value < 1:
        raise ValidationError("Faculty compensation agreement sequence is invalid.")
    value = int(seq.next_value)
    width = 4 if value <= 9999 else len(str(value))
    number = f"FCA-{year}-{value:0{width}d}"
    if FacultyCompensationAgreement.objects.filter(agreement_number=number).exists():
        raise ValidationError(
            f"Agreement number {number} already exists; refusing allocation."
        )
    seq.next_value = value + 1
    seq.save(update_fields=["next_value", "updated_at"])
    return number


def _snapshot_dict(agreement: FacultyCompensationAgreement) -> dict[str, Any]:
    return {
        "agreement_number": agreement.agreement_number,
        "faculty_id": agreement.faculty_id,
        "centre_id": agreement.centre_id,
        "course_id": agreement.course_id,
        "scheme": agreement.scheme,
        "fixed_amount": (
            str(agreement.fixed_amount) if agreement.fixed_amount is not None else None
        ),
        "percent_rate": (
            str(agreement.percent_rate) if agreement.percent_rate is not None else None
        ),
        "effective_from": agreement.effective_from.isoformat(),
        "effective_to": (
            agreement.effective_to.isoformat() if agreement.effective_to else None
        ),
        "status": agreement.status,
        "notes": agreement.notes,
    }


def _record_history(
    *,
    agreement: FacultyCompensationAgreement,
    event_type: str,
    actor,
    reason: str = "",
    from_status: str = "",
    to_status: str = "",
    before: dict | None = None,
    after: dict | None = None,
    idempotency_key: str | None = None,
) -> FacultyCompensationAgreementChangeHistory:
    return FacultyCompensationAgreementChangeHistory.objects.create(
        agreement=agreement,
        event_type=event_type,
        actor=actor,
        reason=reason,
        from_status=from_status,
        to_status=to_status,
        config_before=before or {},
        config_after=after or {},
        idempotency_key=idempotency_key,
    )


def get_scoped_agreements(user):
    if not can_view_faculty_compensation_agreements(user):
        return FacultyCompensationAgreement.objects.none()
    qs = FacultyCompensationAgreement.objects.select_related(
        "faculty", "centre", "course", "created_by", "updated_by"
    )
    return scope_queryset_by_centre(qs, user, field="centre_id")


def agreement_summary_stats(user) -> dict[str, int]:
    qs = get_scoped_agreements(user)
    aggregates = qs.aggregate(
        total=Count("id"),
        active_count=Count(
            "id", filter=Q(status=FacultyCompensationAgreement.Status.ACTIVE)
        ),
        active_fixed=Count(
            "id",
            filter=Q(
                status=FacultyCompensationAgreement.Status.ACTIVE,
                scheme=FacultyCompensationAgreement.Scheme.FIXED,
            ),
        ),
        active_percent=Count(
            "id",
            filter=Q(
                status=FacultyCompensationAgreement.Status.ACTIVE,
                scheme=FacultyCompensationAgreement.Scheme.PERCENT_COLLECTIONS,
            ),
        ),
    )
    return {
        "total": aggregates["total"] or 0,
        "active_count": aggregates["active_count"] or 0,
        "active_fixed": aggregates["active_fixed"] or 0,
        "active_percent": aggregates["active_percent"] or 0,
    }


def centres_for_agreement_form(user):
    return get_authorized_centres(user)


@transaction.atomic
def create_agreement(
    *,
    actor,
    faculty,
    centre,
    course,
    scheme,
    fixed_amount=None,
    percent_rate=None,
    effective_from=None,
    effective_to=None,
    notes="",
    idempotency_key: str | None = None,
) -> FacultyCompensationAgreement:
    normalized = normalize_agreement_input(
        actor=actor,
        faculty=faculty,
        centre=centre,
        course=course,
        scheme=scheme,
        fixed_amount=fixed_amount,
        percent_rate=percent_rate,
        effective_from=effective_from,
        effective_to=effective_to,
        notes=notes,
    )
    if idempotency_key:
        existing = FacultyCompensationAgreementChangeHistory.objects.filter(
            idempotency_key=idempotency_key,
            event_type=FacultyCompensationAgreementChangeHistory.EventType.CREATED,
        ).select_related("agreement").first()
        if existing:
            return existing.agreement

    agreement = FacultyCompensationAgreement(
        faculty=normalized.faculty,
        centre=normalized.centre,
        centre_code_snapshot=normalized.centre.code,
        centre_name_snapshot=normalized.centre.name,
        course=normalized.course,
        course_name_snapshot=normalized.course.name,
        course_code_snapshot=getattr(normalized.course, "course_code", "") or "",
        faculty_name_snapshot=normalized.faculty.name,
        scheme=normalized.scheme,
        fixed_amount=normalized.fixed_amount,
        percent_rate=normalized.percent_rate,
        effective_from=normalized.effective_from,
        effective_to=normalized.effective_to,
        notes=normalized.notes,
        status=FacultyCompensationAgreement.Status.DRAFT,
        created_by=actor,
        updated_by=actor,
    )
    agreement.save()
    _record_history(
        agreement=agreement,
        event_type=FacultyCompensationAgreementChangeHistory.EventType.CREATED,
        actor=actor,
        from_status="",
        to_status=agreement.status,
        after=_snapshot_dict(agreement),
        idempotency_key=idempotency_key,
    )
    logger.info(
        "faculty_compensation_agreement_created id=%s actor_id=%s",
        agreement.pk,
        getattr(actor, "pk", None),
    )
    return agreement


@transaction.atomic
def revise_agreement(
    *,
    actor,
    agreement: FacultyCompensationAgreement,
    scheme,
    fixed_amount=None,
    percent_rate=None,
    effective_from=None,
    effective_to=None,
    notes="",
    reason="",
) -> FacultyCompensationAgreement:
    _require_manage_actor(actor)
    locked = (
        FacultyCompensationAgreement.objects.select_for_update(of=("self",))
        .select_related("faculty", "centre", "course")
        .get(pk=agreement.pk)
    )
    if not can_access_centre(actor, locked.centre, allow_inactive_historical=True):
        raise ValidationError("You are not authorized for this centre.")
    if locked.status not in (
        FacultyCompensationAgreement.Status.DRAFT,
        FacultyCompensationAgreement.Status.ACTIVE,
    ):
        raise ValidationError("Only draft or active configurations can be revised.")
    reason_text = _normalize_reason(
        reason, required=locked.status == FacultyCompensationAgreement.Status.ACTIVE
    )
    before = _snapshot_dict(locked)
    require_active = locked.status == FacultyCompensationAgreement.Status.DRAFT
    normalized = normalize_agreement_input(
        actor=actor,
        faculty=locked.faculty,
        centre=locked.centre,
        course=locked.course,
        scheme=scheme,
        fixed_amount=fixed_amount,
        percent_rate=percent_rate,
        effective_from=effective_from,
        effective_to=effective_to,
        notes=notes,
        require_active_eligibility=require_active,
    )
    if locked.status == FacultyCompensationAgreement.Status.ACTIVE:
        assert_no_active_overlap(
            faculty_id=locked.faculty_id,
            centre_id=locked.centre_id,
            course_id=locked.course_id,
            effective_from=normalized.effective_from,
            effective_to=normalized.effective_to,
            exclude_pk=locked.pk,
        )
    locked.scheme = normalized.scheme
    locked.fixed_amount = normalized.fixed_amount
    locked.percent_rate = normalized.percent_rate
    locked.effective_from = normalized.effective_from
    locked.effective_to = normalized.effective_to
    locked.notes = normalized.notes
    locked.updated_by = actor
    locked.save(
        update_fields=[
            "scheme",
            "fixed_amount",
            "percent_rate",
            "effective_from",
            "effective_to",
            "notes",
            "updated_by",
            "updated_at",
        ]
    )
    _record_history(
        agreement=locked,
        event_type=FacultyCompensationAgreementChangeHistory.EventType.REVISED,
        actor=actor,
        reason=reason_text,
        from_status=before["status"],
        to_status=locked.status,
        before=before,
        after=_snapshot_dict(locked),
    )
    return locked


@transaction.atomic
def activate_agreement(
    *, actor, agreement: FacultyCompensationAgreement, reason: str = ""
) -> FacultyCompensationAgreement:
    _require_manage_actor(actor)
    locked = (
        FacultyCompensationAgreement.objects.select_for_update(of=("self",))
        .select_related("faculty", "centre", "course")
        .get(pk=agreement.pk)
    )
    require_centre_access(actor, locked.centre)
    if locked.status == FacultyCompensationAgreement.Status.ACTIVE:
        return locked
    if locked.status != FacultyCompensationAgreement.Status.DRAFT:
        raise ValidationError("Only draft configurations can be activated.")
    _validate_faculty_course_eligibility(faculty=locked.faculty, course=locked.course)
    if not locked.centre.is_active:
        raise ValidationError({"centre": "Cannot activate for an inactive centre."})
    assert_no_active_overlap(
        faculty_id=locked.faculty_id,
        centre_id=locked.centre_id,
        course_id=locked.course_id,
        effective_from=locked.effective_from,
        effective_to=locked.effective_to,
        exclude_pk=locked.pk,
    )
    before = _snapshot_dict(locked)
    if not locked.agreement_number:
        locked.agreement_number = allocate_agreement_number()
    locked.status = FacultyCompensationAgreement.Status.ACTIVE
    locked.activated_at = timezone.now()
    locked.activated_by = actor
    locked.updated_by = actor
    locked.save(
        update_fields=[
            "agreement_number",
            "status",
            "activated_at",
            "activated_by",
            "updated_by",
            "updated_at",
        ]
    )
    _record_history(
        agreement=locked,
        event_type=FacultyCompensationAgreementChangeHistory.EventType.ACTIVATED,
        actor=actor,
        reason=_normalize_reason(reason, required=False),
        from_status=before["status"],
        to_status=locked.status,
        before=before,
        after=_snapshot_dict(locked),
    )
    return locked


@transaction.atomic
def deactivate_agreement(
    *, actor, agreement: FacultyCompensationAgreement, reason: str
) -> FacultyCompensationAgreement:
    _require_manage_actor(actor)
    locked = (
        FacultyCompensationAgreement.objects.select_for_update(of=("self",))
        .select_related("centre")
        .get(pk=agreement.pk)
    )
    if not can_access_centre(actor, locked.centre, allow_inactive_historical=True):
        raise ValidationError("You are not authorized for this centre.")
    if locked.status == FacultyCompensationAgreement.Status.CANCELLED:
        return locked
    if locked.status not in (
        FacultyCompensationAgreement.Status.DRAFT,
        FacultyCompensationAgreement.Status.ACTIVE,
    ):
        raise ValidationError("Only draft or active configurations can be deactivated.")
    reason_text = _normalize_reason(reason, required=True)
    before = _snapshot_dict(locked)
    locked.status = FacultyCompensationAgreement.Status.CANCELLED
    locked.cancelled_at = timezone.now()
    locked.cancelled_by = actor
    locked.cancellation_reason = reason_text
    locked.updated_by = actor
    locked.save(
        update_fields=[
            "status",
            "cancelled_at",
            "cancelled_by",
            "cancellation_reason",
            "updated_by",
            "updated_at",
        ]
    )
    _record_history(
        agreement=locked,
        event_type=FacultyCompensationAgreementChangeHistory.EventType.DEACTIVATED,
        actor=actor,
        reason=reason_text,
        from_status=before["status"],
        to_status=locked.status,
        before=before,
        after=_snapshot_dict(locked),
    )
    return locked


def resolve_applicable_agreement(
    *,
    faculty_id: int,
    course_id: int,
    centre_id: int,
    on_date: date | None = None,
) -> FacultyCompensationAgreement | None:
    """Read-only helper for B2 contract — returns at most one ACTIVE row."""
    day = on_date or business_today()
    qs = FacultyCompensationAgreement.objects.filter(
        faculty_id=faculty_id,
        course_id=course_id,
        centre_id=centre_id,
        status=FacultyCompensationAgreement.Status.ACTIVE,
        effective_from__lte=day,
    ).filter(Q(effective_to__isnull=True) | Q(effective_to__gte=day))
    return qs.order_by("-effective_from", "-id").first()
