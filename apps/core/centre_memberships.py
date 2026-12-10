"""User–centre membership services (P018-CF-B2)."""

from __future__ import annotations

import logging

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from common.permissions import can_manage_centre_memberships, user_has_org_wide_centre_access

from .models import Centre, UserCentreMembership

logger = logging.getLogger(__name__)

SESSION_SELECTED_CENTRE_ID = "ojasims.selected_centre_id"


def emit_membership_audit(action: str, membership: UserCentreMembership, actor, **extra):
    logger.info(
        "centre_membership_%s membership_id=%s user_id=%s centre_id=%s "
        "is_active=%s is_default=%s actor_id=%s extras=%s",
        action,
        membership.pk,
        membership.user_id,
        membership.centre_id,
        membership.is_active,
        membership.is_default,
        getattr(actor, "pk", None),
        extra,
    )


def get_authorized_centre_ids(user) -> set[int]:
    """Active centres the user may operate in (org-wide or active membership)."""
    if user is None or not getattr(user, "is_authenticated", False):
        return set()
    if user_has_org_wide_centre_access(user):
        return set(
            Centre.objects.filter(is_active=True).values_list("id", flat=True)
        )
    return set(
        UserCentreMembership.objects.filter(
            user=user,
            is_active=True,
            centre__is_active=True,
        ).values_list("centre_id", flat=True)
    )


def get_authorized_centres(user):
    ids = get_authorized_centre_ids(user)
    if not ids:
        return Centre.objects.none()
    return Centre.objects.filter(pk__in=ids, is_active=True).order_by("name", "id")


def can_access_centre(user, centre, *, allow_inactive_historical=False) -> bool:
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if centre is None:
        return False
    if user_has_org_wide_centre_access(user):
        if centre.is_active or allow_inactive_historical:
            return True
        return False
    qs = UserCentreMembership.objects.filter(user=user, centre=centre, is_active=True)
    if not allow_inactive_historical and not centre.is_active:
        return False
    return qs.exists()


def require_centre_access(user, centre, *, allow_inactive_historical=False):
    if not can_access_centre(
        user, centre, allow_inactive_historical=allow_inactive_historical
    ):
        raise ValidationError("You are not authorized for this centre.")


def scope_queryset_by_centre(queryset, user, *, field="centre_id"):
    """Fail-closed filter for future centre-dependent querysets."""
    ids = get_authorized_centre_ids(user)
    if not ids:
        return queryset.none()
    return queryset.filter(**{f"{field}__in": ids})


@transaction.atomic
def assign_user_to_centre(*, actor, user, centre, make_default=False) -> UserCentreMembership:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_manage_centre_memberships(actor):
        raise ValidationError("You do not have permission to assign centre memberships.")
    if not user_has_org_wide_centre_access(actor):
        raise ValidationError("Only organization-wide managers may assign memberships.")
    if user is None or centre is None:
        raise ValidationError("User and centre are required.")
    locked_centre = Centre.objects.select_for_update().get(pk=centre.pk)
    if not locked_centre.is_active:
        raise ValidationError({"centre": "Cannot assign memberships to an inactive centre."})
    if not user.is_active:
        raise ValidationError({"user": "Cannot assign an inactive user."})

    existing = (
        UserCentreMembership.objects.select_for_update()
        .filter(user=user, centre=locked_centre)
        .first()
    )
    if existing:
        if existing.is_active:
            raise ValidationError("This user is already assigned to this centre.")
        existing.is_active = True
        existing.updated_by = actor
        if make_default:
            _clear_default_for_user(user, except_pk=existing.pk)
            existing.is_default = True
        existing.save(
            update_fields=["is_active", "is_default", "updated_by", "updated_at"]
        )
        emit_membership_audit("reactivated_via_assign", existing, actor)
        return existing

    membership = UserCentreMembership(
        user=user,
        centre=locked_centre,
        is_active=True,
        is_default=False,
        assigned_by=actor,
        updated_by=actor,
    )
    try:
        membership.save()
    except IntegrityError as exc:
        raise ValidationError("This user is already assigned to this centre.") from exc
    if make_default or not UserCentreMembership.objects.filter(
        user=user, is_active=True, is_default=True
    ).exclude(pk=membership.pk).exists():
        _clear_default_for_user(user, except_pk=membership.pk)
        membership.is_default = True
        membership.save(update_fields=["is_default", "updated_at"])
    emit_membership_audit("assigned", membership, actor)
    return membership


def _clear_default_for_user(user, *, except_pk=None):
    qs = UserCentreMembership.objects.filter(user=user, is_default=True)
    if except_pk:
        qs = qs.exclude(pk=except_pk)
    qs.update(is_default=False, updated_at=timezone.now())


@transaction.atomic
def revoke_centre_membership(membership: UserCentreMembership, *, actor) -> UserCentreMembership:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_manage_centre_memberships(actor):
        raise ValidationError("You do not have permission to revoke memberships.")
    locked = UserCentreMembership.objects.select_for_update().get(pk=membership.pk)
    if not locked.is_active:
        return locked
    locked.is_active = False
    locked.is_default = False
    locked.updated_by = actor
    locked.save(update_fields=["is_active", "is_default", "updated_by", "updated_at"])
    emit_membership_audit("revoked", locked, actor)
    return locked


@transaction.atomic
def reactivate_centre_membership(
    membership: UserCentreMembership, *, actor
) -> UserCentreMembership:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    if not can_manage_centre_memberships(actor):
        raise ValidationError("You do not have permission to reactivate memberships.")
    locked = UserCentreMembership.objects.select_for_update().get(pk=membership.pk)
    centre = Centre.objects.select_for_update().get(pk=locked.centre_id)
    if not centre.is_active:
        raise ValidationError("Cannot reactivate membership on an inactive centre.")
    if not locked.user.is_active:
        raise ValidationError("Cannot reactivate membership for an inactive user.")
    if locked.is_active:
        return locked
    locked.is_active = True
    locked.updated_by = actor
    locked.save(update_fields=["is_active", "updated_by", "updated_at"])
    emit_membership_audit("reactivated", locked, actor)
    return locked


@transaction.atomic
def set_default_centre_membership(
    membership: UserCentreMembership, *, actor
) -> UserCentreMembership:
    if actor is None or not getattr(actor, "is_authenticated", False):
        raise ValidationError("Authenticated actor required.")
    locked = UserCentreMembership.objects.select_for_update().get(pk=membership.pk)
    # Managers may set default for others; users may set their own default among active memberships.
    if locked.user_id != actor.pk and not can_manage_centre_memberships(actor):
        raise ValidationError("You do not have permission to set this default centre.")
    if not locked.is_active:
        raise ValidationError("Cannot set an inactive membership as default.")
    if not locked.centre.is_active:
        raise ValidationError("Cannot set an inactive centre as default.")
    _clear_default_for_user(locked.user, except_pk=locked.pk)
    locked.is_default = True
    locked.updated_by = actor
    locked.save(update_fields=["is_default", "updated_by", "updated_at"])
    emit_membership_audit("set_default", locked, actor)
    return locked


def resolve_selected_centre_id(request) -> int | None:
    """Session convenience only — always re-check authorization."""
    raw = request.session.get(SESSION_SELECTED_CENTRE_ID)
    if raw is None:
        # Fall back to default membership
        membership = (
            UserCentreMembership.objects.filter(
                user=request.user, is_active=True, is_default=True, centre__is_active=True
            )
            .values_list("centre_id", flat=True)
            .first()
        )
        if membership:
            return membership
        ids = sorted(get_authorized_centre_ids(request.user))
        return ids[0] if len(ids) == 1 else None
    try:
        centre_id = int(raw)
    except (TypeError, ValueError):
        request.session.pop(SESSION_SELECTED_CENTRE_ID, None)
        return None
    centre = Centre.objects.filter(pk=centre_id).first()
    if centre is None or not can_access_centre(request.user, centre):
        request.session.pop(SESSION_SELECTED_CENTRE_ID, None)
        return None
    return centre_id


def set_selected_centre(request, centre_id) -> int:
    centre = Centre.objects.filter(pk=centre_id).first()
    if centre is None or not can_access_centre(request.user, centre):
        raise ValidationError("You are not authorized for this centre.")
    request.session[SESSION_SELECTED_CENTRE_ID] = centre.pk
    return centre.pk


def clear_selected_centre(request) -> None:
    request.session.pop(SESSION_SELECTED_CENTRE_ID, None)
