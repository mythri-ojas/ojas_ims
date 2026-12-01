"""Batch number generation and status transition helpers."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from common.choices import BatchStatus

from .models import Batch

_LETTER_RE = re.compile(r"[A-Za-z]")

# Explicit lifecycle (manual actions only; not date-derived).
ALLOWED_TRANSITIONS = {
    BatchStatus.SCHEDULED: {BatchStatus.ONGOING, BatchStatus.CANCELLED},
    BatchStatus.ONGOING: {BatchStatus.COMPLETED, BatchStatus.CANCELLED},
    BatchStatus.COMPLETED: set(),
    BatchStatus.CANCELLED: set(),
}

CANCEL_ROLES_STRICT = True  # enforced in views via can_cancel_batches


def faculty_initial(name: str) -> str:
    for char in (name or "").strip():
        if _LETTER_RE.match(char):
            return char.upper()
    return "X"


def format_time_token(value) -> str:
    """Identifier token only; schedule remains TimeField."""
    hour_24 = value.hour
    minute = value.minute
    suffix = "AM" if hour_24 < 12 else "PM"
    hour_12 = hour_24 % 12 or 12
    hour = f"{hour_12:02d}"
    if minute == 0:
        return f"{hour}{suffix}"
    return f"{hour}{minute:02d}{suffix}"


def build_base_batch_number(*, faculty, course, start_date, start_time) -> str:
    code = (getattr(course, "course_code", None) or "").strip().upper()
    if len(code) != 2 or not code.isalpha():
        raise ValidationError("Course must have a valid two-letter course code.")
    return (
        f"{faculty_initial(faculty.name)}"
        f"{code}"
        f"{start_date.strftime('%d%m%y')}"
        f"{format_time_token(start_time)}"
    )


def allocate_unique_batch_number(*, faculty, course, start_date, start_time) -> str:
    """Return a unique batch_number; suffix -02, -03… on collision."""
    base = build_base_batch_number(
        faculty=faculty,
        course=course,
        start_date=start_date,
        start_time=start_time,
    )
    for attempt in range(1, 100):
        candidate = base if attempt == 1 else f"{base}-{attempt:02d}"
        if not Batch.objects.filter(batch_number=candidate).exists():
            return candidate
    raise ValidationError("Unable to allocate a unique batch number. Try again.")


def save_new_batch(batch: Batch) -> Batch:
    """Persist a new batch with concurrency-tolerant unique number assignment."""
    if batch.pk:
        raise ValidationError("save_new_batch is only for new batches.")
    last_error = None
    for attempt in range(1, 100):
        batch.batch_number = allocate_unique_batch_number(
            faculty=batch.faculty,
            course=batch.course,
            start_date=batch.start_date,
            start_time=batch.start_time,
        )
        try:
            with transaction.atomic():
                batch.save()
            return batch
        except IntegrityError as exc:
            last_error = exc
            batch.pk = None
            batch.batch_number = ""
            continue
    raise ValidationError(
        f"Could not save batch with a unique number ({last_error})."
    )


def can_transition(current: str, new_status: str) -> bool:
    return new_status in ALLOWED_TRANSITIONS.get(current, set())
