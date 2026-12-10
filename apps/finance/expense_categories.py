"""Expense category master services (P018-B1).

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

from .models import ExpenseCategory

logger = logging.getLogger(__name__)

CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{1,32}$")
DESCRIPTION_MAX_LENGTH = 2000
NAME_MAX_LENGTH = 120
SEARCH_MAX_LENGTH = 100


@dataclass(frozen=True)
class NormalizedCategoryInput:
    name: str
    code: str | None
    description: str


def normalize_category_name(raw: str) -> str:
    name = (raw or "").strip()
    if not name:
        raise ValidationError({"name": "Category name is required."})
    if len(name) > NAME_MAX_LENGTH:
        raise ValidationError(
            {"name": f"Category name cannot exceed {NAME_MAX_LENGTH} characters."}
        )
    return name


def normalize_category_code(raw: str | None) -> str | None:
    if raw is None:
        return None
    trimmed = str(raw).strip()
    if not trimmed:
        return None
    code = trimmed.upper()
    if not CODE_PATTERN.fullmatch(code):
        raise ValidationError(
            {
                "code": (
                    "Enter a code using A–Z, 0–9, underscore, or hyphen only "
                    "(max 32 characters; no spaces)."
                )
            }
        )
    return code


def normalize_category_description(raw: str | None) -> str:
    description = "" if raw is None else str(raw)
    if len(description) > DESCRIPTION_MAX_LENGTH:
        raise ValidationError(
            {
                "description": (
                    f"Description cannot exceed {DESCRIPTION_MAX_LENGTH} characters."
                )
            }
        )
    return description


def normalize_category_fields(*, name, code=None, description="") -> NormalizedCategoryInput:
    return NormalizedCategoryInput(
        name=normalize_category_name(name),
        code=normalize_category_code(code),
        description=normalize_category_description(description),
    )


def _duplicate_name_exists(name: str, *, exclude_pk=None) -> bool:
    qs = ExpenseCategory.objects.annotate(name_lower=Lower("name")).filter(
        name_lower=name.lower()
    )
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.exists()


def _duplicate_code_exists(code: str | None, *, exclude_pk=None) -> bool:
    if code is None:
        return False
    qs = ExpenseCategory.objects.filter(code=code)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.exists()


def _validate_uniqueness(normalized: NormalizedCategoryInput, *, exclude_pk=None) -> None:
    errors = {}
    if _duplicate_name_exists(normalized.name, exclude_pk=exclude_pk):
        errors["name"] = "A category with this name already exists."
    if _duplicate_code_exists(normalized.code, exclude_pk=exclude_pk):
        errors["code"] = "A category with this code already exists."
    if errors:
        raise ValidationError(errors)


def _integrity_to_validation(exc: IntegrityError) -> ValidationError:
    message = str(exc).lower()
    if "finance_expensecategory_code_uniq" in message or "code" in message:
        return ValidationError({"code": "A category with this code already exists."})
    return ValidationError({"name": "A category with this name already exists."})


def emit_expense_category_audit(action: str, category: ExpenseCategory, actor, **extra) -> None:
    """Log-only audit hook — not a durable transactional audit table."""
    logger.info(
        "expense_category_%s category_id=%s name=%r code=%r is_active=%s actor_id=%s extras=%s",
        action,
        category.pk,
        category.name,
        category.code,
        category.is_active,
        getattr(actor, "pk", None),
        extra,
    )


@transaction.atomic
def create_expense_category(*, actor, name, code=None, description="") -> ExpenseCategory:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    normalized = normalize_category_fields(name=name, code=code, description=description)
    _validate_uniqueness(normalized)
    category = ExpenseCategory(
        name=normalized.name,
        code=normalized.code,
        description=normalized.description,
        is_active=True,
        created_by=actor,
        updated_by=actor,
    )
    try:
        category.save()
    except IntegrityError as exc:
        raise _integrity_to_validation(exc) from exc
    emit_expense_category_audit("created", category, actor)
    return category


@transaction.atomic
def update_expense_category(
    category: ExpenseCategory,
    *,
    actor,
    name,
    code=None,
    description="",
) -> ExpenseCategory:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    locked = ExpenseCategory.objects.select_for_update().get(pk=category.pk)
    normalized = normalize_category_fields(name=name, code=code, description=description)
    _validate_uniqueness(normalized, exclude_pk=locked.pk)
    if (
        locked.name == normalized.name
        and locked.code == normalized.code
        and locked.description == normalized.description
    ):
        return locked
    previous = {
        "name": locked.name,
        "code": locked.code,
        "description": locked.description,
    }
    locked.name = normalized.name
    locked.code = normalized.code
    locked.description = normalized.description
    locked.updated_by = actor
    try:
        locked.save(
            update_fields=["name", "code", "description", "updated_by", "updated_at"]
        )
    except IntegrityError as exc:
        raise _integrity_to_validation(exc) from exc
    emit_expense_category_audit("updated", locked, actor, previous=previous)
    return locked


@transaction.atomic
def deactivate_expense_category(category: ExpenseCategory, *, actor) -> ExpenseCategory:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    locked = ExpenseCategory.objects.select_for_update().get(pk=category.pk)
    if not locked.is_active:
        return locked
    locked.is_active = False
    locked.updated_by = actor
    locked.save(update_fields=["is_active", "updated_by", "updated_at"])
    emit_expense_category_audit("deactivated", locked, actor)
    return locked


@transaction.atomic
def reactivate_expense_category(category: ExpenseCategory, *, actor) -> ExpenseCategory:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    locked = ExpenseCategory.objects.select_for_update().get(pk=category.pk)
    if locked.is_active:
        return locked
    locked.is_active = True
    locked.updated_by = actor
    locked.save(update_fields=["is_active", "updated_by", "updated_at"])
    emit_expense_category_audit("reactivated", locked, actor)
    return locked


def expense_category_summary_stats():
    return ExpenseCategory.objects.aggregate(
        total=Count("id"),
        active_count=Count("id", filter=Q(is_active=True)),
        inactive_count=Count("id", filter=Q(is_active=False)),
    )


def expense_category_queryset():
    return ExpenseCategory.objects.select_related("updated_by").order_by(
        Lower("name"), "id"
    )
