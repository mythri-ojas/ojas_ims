"""Centre master services (P018-CF-B1).

Log-only audit hooks are not durable transactional history (B19 / P021).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.db.models.functions import Lower

from .models import Centre

logger = logging.getLogger(__name__)

CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{2,16}$")
NAME_MAX_LENGTH = 120
CODE_MAX_LENGTH = 16
ADDRESS_MAX_LENGTH = 255
CITY_MAX_LENGTH = 80
STATE_MAX_LENGTH = 80
POSTAL_MAX_LENGTH = 16
PHONE_MAX_LENGTH = 20
SEARCH_MAX_LENGTH = 100


@dataclass(frozen=True)
class NormalizedCentreInput:
    code: str
    name: str
    address: str
    city: str
    state: str
    postal_code: str
    phone: str
    email: str


def normalize_centre_name(raw: str) -> str:
    name = (raw or "").strip()
    if not name:
        raise ValidationError({"name": "Centre name is required."})
    if len(name) > NAME_MAX_LENGTH:
        raise ValidationError(
            {"name": f"Centre name cannot exceed {NAME_MAX_LENGTH} characters."}
        )
    return name


def normalize_centre_code(raw: str) -> str:
    trimmed = (raw or "").strip()
    if not trimmed:
        raise ValidationError({"code": "Centre code is required."})
    code = trimmed.upper()
    if not CODE_PATTERN.fullmatch(code):
        raise ValidationError(
            {
                "code": (
                    "Enter a code using A–Z, 0–9, underscore, or hyphen "
                    "(2–16 characters; no spaces)."
                )
            }
        )
    return code


def _trim_optional(raw, *, max_length: int, field: str) -> str:
    value = "" if raw is None else str(raw).strip()
    if len(value) > max_length:
        raise ValidationError(
            {field: f"Cannot exceed {max_length} characters."}
        )
    return value


def normalize_centre_fields(
    *,
    code,
    name,
    address="",
    city="",
    state="",
    postal_code="",
    phone="",
    email="",
) -> NormalizedCentreInput:
    email_value = _trim_optional(email, max_length=254, field="email")
    if email_value:
        from django.core.validators import validate_email

        try:
            validate_email(email_value)
        except ValidationError as exc:
            raise ValidationError({"email": "Enter a valid email address."}) from exc
    return NormalizedCentreInput(
        code=normalize_centre_code(code),
        name=normalize_centre_name(name),
        address=_trim_optional(address, max_length=ADDRESS_MAX_LENGTH, field="address"),
        city=_trim_optional(city, max_length=CITY_MAX_LENGTH, field="city"),
        state=_trim_optional(state, max_length=STATE_MAX_LENGTH, field="state"),
        postal_code=_trim_optional(
            postal_code, max_length=POSTAL_MAX_LENGTH, field="postal_code"
        ),
        phone=_trim_optional(phone, max_length=PHONE_MAX_LENGTH, field="phone"),
        email=email_value,
    )


def _duplicate_name_exists(name: str, *, exclude_pk=None) -> bool:
    qs = Centre.objects.annotate(name_lower=Lower("name")).filter(
        name_lower=name.lower()
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.exists()


def _duplicate_code_exists(code: str, *, exclude_pk=None) -> bool:
    qs = Centre.objects.filter(code=code)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.exists()


def _validate_uniqueness(normalized: NormalizedCentreInput, *, exclude_pk=None) -> None:
    errors = {}
    if _duplicate_name_exists(normalized.name, exclude_pk=exclude_pk):
        errors["name"] = "A centre with this name already exists."
    if _duplicate_code_exists(normalized.code, exclude_pk=exclude_pk):
        errors["code"] = "A centre with this code already exists."
    if errors:
        raise ValidationError(errors)


def _integrity_to_validation(exc: IntegrityError) -> ValidationError:
    message = str(exc).lower()
    if "core_centre_code_uniq" in message or "code" in message:
        return ValidationError({"code": "A centre with this code already exists."})
    return ValidationError({"name": "A centre with this name already exists."})


def emit_centre_audit(action: str, centre: Centre, actor, **extra) -> None:
    """Log-only audit hook — not a durable transactional audit table."""
    logger.info(
        "centre_%s centre_id=%s code=%r name=%r is_active=%s actor_id=%s extras=%s",
        action,
        centre.pk,
        centre.code,
        centre.name,
        centre.is_active,
        getattr(actor, "pk", None),
        extra,
    )


def centre_has_financial_references(centre: Centre) -> bool:
    """True when future Expense (or other) FKs exist. Always False until P018-B2."""
    return False


@transaction.atomic
def create_centre(
    *,
    actor,
    code,
    name,
    address="",
    city="",
    state="",
    postal_code="",
    phone="",
    email="",
) -> Centre:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    normalized = normalize_centre_fields(
        code=code,
        name=name,
        address=address,
        city=city,
        state=state,
        postal_code=postal_code,
        phone=phone,
        email=email,
    )
    _validate_uniqueness(normalized)
    centre = Centre(
        code=normalized.code,
        name=normalized.name,
        address=normalized.address,
        city=normalized.city,
        state=normalized.state,
        postal_code=normalized.postal_code,
        phone=normalized.phone,
        email=normalized.email,
        is_active=True,
        created_by=actor,
        updated_by=actor,
    )
    try:
        centre.save()
    except IntegrityError as exc:
        raise _integrity_to_validation(exc) from exc
    emit_centre_audit("created", centre, actor)
    return centre


@transaction.atomic
def update_centre(
    centre: Centre,
    *,
    actor,
    code,
    name,
    address="",
    city="",
    state="",
    postal_code="",
    phone="",
    email="",
) -> Centre:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    locked = Centre.objects.select_for_update().get(pk=centre.pk)
    normalized = normalize_centre_fields(
        code=code,
        name=name,
        address=address,
        city=city,
        state=state,
        postal_code=postal_code,
        phone=phone,
        email=email,
    )
    if normalized.code != locked.code and centre_has_financial_references(locked):
        raise ValidationError(
            {"code": "Centre code cannot change after financial references exist."}
        )
    _validate_uniqueness(normalized, exclude_pk=locked.pk)
    if (
        locked.code == normalized.code
        and locked.name == normalized.name
        and locked.address == normalized.address
        and locked.city == normalized.city
        and locked.state == normalized.state
        and locked.postal_code == normalized.postal_code
        and locked.phone == normalized.phone
        and locked.email == normalized.email
    ):
        return locked
    previous = {
        "code": locked.code,
        "name": locked.name,
    }
    locked.code = normalized.code
    locked.name = normalized.name
    locked.address = normalized.address
    locked.city = normalized.city
    locked.state = normalized.state
    locked.postal_code = normalized.postal_code
    locked.phone = normalized.phone
    locked.email = normalized.email
    locked.updated_by = actor
    try:
        locked.save(
            update_fields=[
                "code",
                "name",
                "address",
                "city",
                "state",
                "postal_code",
                "phone",
                "email",
                "updated_by",
                "updated_at",
            ]
        )
    except IntegrityError as exc:
        raise _integrity_to_validation(exc) from exc
    emit_centre_audit("updated", locked, actor, previous=previous)
    return locked


@transaction.atomic
def deactivate_centre(centre: Centre, *, actor) -> Centre:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    locked = Centre.objects.select_for_update().get(pk=centre.pk)
    if not locked.is_active:
        return locked
    locked.is_active = False
    locked.updated_by = actor
    locked.save(update_fields=["is_active", "updated_by", "updated_at"])
    emit_centre_audit("deactivated", locked, actor)
    return locked


@transaction.atomic
def reactivate_centre(centre: Centre, *, actor) -> Centre:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    locked = Centre.objects.select_for_update().get(pk=centre.pk)
    if locked.is_active:
        return locked
    locked.is_active = True
    locked.updated_by = actor
    locked.save(update_fields=["is_active", "updated_by", "updated_at"])
    emit_centre_audit("reactivated", locked, actor)
    return locked


def centre_summary_stats():
    return Centre.objects.aggregate(
        total=Count("id"),
        active_count=Count("id", filter=Q(is_active=True)),
        inactive_count=Count("id", filter=Q(is_active=False)),
    )


def centre_queryset():
    return Centre.objects.select_related("updated_by").order_by(Lower("name"), "id")
