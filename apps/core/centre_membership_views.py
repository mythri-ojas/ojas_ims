"""Centre membership and selection views (P018-CF-B2/B3 / P021-B3)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from common.permissions import (
    can_manage_centre_memberships,
    can_use_centre_selector,
    centre_permission_flags,
    role_required,
    user_has_org_wide_centre_access,
)

from .centre_memberships import (
    assign_user_to_centre,
    clear_selected_centre,
    get_authorized_centres,
    reactivate_centre_membership,
    resolve_selected_centre_id,
    revoke_centre_membership,
    set_default_centre_membership,
    set_selected_centre,
)
from .forms_centre_memberships import CentreMembershipAssignForm, CentreSelectForm
from .models import Centre, UserCentreMembership


def _membership_for_default_or_404(actor, pk: int) -> UserCentreMembership:
    """Resolve set-default targets without leaking unauthorized memberships (P021-B3)."""
    membership = get_object_or_404(
        UserCentreMembership.objects.select_related("centre", "user"), pk=pk
    )
    if membership.user_id == actor.pk:
        if not membership.is_active:
            raise Http404("Membership not found.")
        return membership
    if can_manage_centre_memberships(actor):
        return membership
    raise Http404("Membership not found.")


@login_required
@role_required(
    can_manage_centre_memberships,
    message="You do not have permission to assign centre memberships.",
)
@require_http_methods(["GET", "POST"])
def centre_membership_assign(request, pk):
    centre = get_object_or_404(Centre, pk=pk)
    if not centre.is_active:
        messages.error(request, "Cannot assign memberships to an inactive centre.")
        return redirect("centre_detail", pk=centre.pk)
    if request.method == "POST":
        form = CentreMembershipAssignForm(request.POST, centre=centre)
        if form.is_valid():
            try:
                membership = assign_user_to_centre(
                    actor=request.user,
                    user=form.cleaned_data["user"],
                    centre=centre,
                    make_default=form.cleaned_data.get("make_default", False),
                )
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(
                    request,
                    f"Assigned {membership.user.get_username()} to {centre.name}.",
                )
                return redirect("centre_detail", pk=centre.pk)
    else:
        form = CentreMembershipAssignForm(centre=centre)
    context = {
        "page_title": f"Assign user — {centre.name}",
        "centre": centre,
        "form": form,
    }
    context.update(centre_permission_flags(request.user))
    return render(
        request,
        "core/centre_membership_assign.html",
        context,
        status=400 if request.method == "POST" and form.errors else 200,
    )


@login_required
@role_required(
    can_manage_centre_memberships,
    message="You do not have permission to revoke memberships.",
)
@require_POST
def centre_membership_revoke(request, pk):
    membership = get_object_or_404(
        UserCentreMembership.objects.select_related("centre", "user"), pk=pk
    )
    try:
        revoke_centre_membership(membership, actor=request.user)
    except ValidationError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Membership revoked.")
        if request.user.pk == membership.user_id:
            clear_selected_centre(request)
    return redirect("centre_detail", pk=membership.centre_id)


@login_required
@role_required(
    can_manage_centre_memberships,
    message="You do not have permission to reactivate memberships.",
)
@require_POST
def centre_membership_reactivate(request, pk):
    membership = get_object_or_404(
        UserCentreMembership.objects.select_related("centre"), pk=pk
    )
    try:
        reactivate_centre_membership(membership, actor=request.user)
    except ValidationError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Membership reactivated.")
    return redirect("centre_detail", pk=membership.centre_id)


@login_required
@role_required(
    can_use_centre_selector,
    message="You do not have permission to set a default centre.",
)
@require_POST
def centre_membership_set_default(request, pk):
    membership = _membership_for_default_or_404(request.user, pk)
    try:
        set_default_centre_membership(membership, actor=request.user)
    except ValidationError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Default centre updated.")
        if request.user.pk == membership.user_id:
            set_selected_centre(request, membership.centre_id)
    return redirect("centre_detail", pk=membership.centre_id)


@login_required
@role_required(
    can_use_centre_selector,
    message="You do not have permission to select a centre.",
)
@require_http_methods(["GET", "POST"])
def centre_select(request):
    """Explicit centre switcher — session convenience only; revalidated each request."""
    if user_has_org_wide_centre_access(request.user):
        centres = Centre.objects.filter(is_active=True).order_by("name", "id")
    else:
        centres = get_authorized_centres(request.user)
    if request.method == "POST":
        form = CentreSelectForm(request.POST, centres=centres)
        if form.is_valid():
            try:
                set_selected_centre(request, form.cleaned_data["centre"].pk)
            except ValidationError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, "Centre selection updated.")
                next_url = request.POST.get("next") or request.GET.get("next") or "/"
                if not str(next_url).startswith("/"):
                    next_url = "/"
                return redirect(next_url)
    else:
        selected_id = resolve_selected_centre_id(request)
        initial = {"centre": selected_id} if selected_id else None
        form = CentreSelectForm(centres=centres, initial=initial)
    context = {
        "page_title": "Select Centre",
        "form": form,
        "centres": centres,
        "selected_centre_id": resolve_selected_centre_id(request),
        "is_org_wide": user_has_org_wide_centre_access(request.user),
    }
    context.update(centre_permission_flags(request.user))
    return render(request, "core/centre_select.html", context)
