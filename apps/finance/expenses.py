"""Expense draft creation, updates, submit, and attachments (P018-B2)."""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.core.centre_memberships import (
    get_authorized_centres,
    require_centre_access,
    scope_queryset_by_centre,
)
from apps.core.models import Centre
from common.permissions import (
    can_access_expense,
    can_create_expenses,
    can_edit_expense_draft,
    can_submit_expenses,
    can_view_expenses,
)

from .confidential_delivery import extension_matches_kind
from .fee_followups import business_today
from .models import Expense, ExpenseAttachment, ExpenseCategory, ExpenseSequence

logger = logging.getLogger(__name__)

GSTIN_RE = re.compile(
    r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
)
_FILENAME_UNSAFE = re.compile(r"[^\w.\- ]", re.ASCII)

ZERO = Decimal("0.00")
EXPENSE_DATE_FUTURE_DAYS = 7


def emit_expense_audit(*, event: str, expense: Expense, user, metadata: dict | None = None):
    meta = metadata or {}
    logger.info(
        "expense_audit event=%s expense_id=%s number=%s centre_id=%s "
        "actor_id=%s meta_keys=%s",
        event,
        expense.pk,
        expense.expense_number,
        expense.centre_id,
        getattr(user, "pk", None),
        sorted(meta.keys()),
    )


def allocate_expense_number(*, when: date | None = None) -> str:
    """Allocate next EXP-YYYY-#### under row lock. Call inside an open transaction."""
    day = when or business_today()
    year = day.year
    seq = (
        ExpenseSequence.objects.select_for_update(of=("self",))
        .filter(year=year)
        .first()
    )
    if seq is None:
        try:
            ExpenseSequence.objects.create(year=year, next_value=1)
        except IntegrityError:
            pass
        seq = ExpenseSequence.objects.select_for_update(of=("self",)).get(year=year)
    if seq.next_value < 1:
        raise ValidationError("Expense sequence next_value is invalid.")
    value = int(seq.next_value)
    width = 4 if value <= 9999 else len(str(value))
    number = f"EXP-{year}-{value:0{width}d}"
    if Expense.objects.filter(expense_number=number).exists():
        raise ValidationError(
            f"Expense number {number} already exists; refusing allocation."
        )
    seq.next_value = value + 1
    seq.save(update_fields=["next_value", "updated_at"])
    return number


def _snapshot_centre(centre: Centre) -> dict:
    return {
        "centre_code_snapshot": centre.code,
        "centre_name_snapshot": centre.name,
    }


def _snapshot_category(category: ExpenseCategory) -> dict:
    return {
        "category_name_snapshot": category.name,
        "category_code_snapshot": category.code or "",
    }


def _validate_gstin(gstin: str) -> str:
    value = (gstin or "").strip().upper()
    if not value:
        return ""
    if not GSTIN_RE.match(value):
        raise ValidationError({"supplier_gstin": "Enter a valid 15-character GSTIN."})
    return value


def _validate_expense_date(
    expense_date: date,
    *,
    backdated_reason: str,
    today: date | None = None,
) -> None:
    today = today or business_today()
    max_future = today + timedelta(days=EXPENSE_DATE_FUTURE_DAYS)
    if expense_date > max_future:
        raise ValidationError(
            {
                "expense_date": (
                    f"Expense date cannot be more than {EXPENSE_DATE_FUTURE_DAYS} "
                    "days in the future."
                )
            }
        )
    if expense_date < today and not (backdated_reason or "").strip():
        raise ValidationError(
            {
                "backdated_reason": (
                    "Provide a reason when the expense date is before today."
                )
            }
        )


def _require_active_category(category: ExpenseCategory) -> ExpenseCategory:
    if not category.is_active:
        raise ValidationError({"category": "Select an active expense category."})
    return category


def _require_active_centre(centre: Centre) -> Centre:
    if not centre.is_active:
        raise ValidationError({"centre": "Select an active centre."})
    return centre


def _normalize_expense_fields(data: dict) -> dict:
    """Apply shared field normalization from service payload."""
    out = dict(data)
    out["supplier_gstin"] = _validate_gstin(out.get("supplier_gstin", ""))
    out["title"] = (out.get("title") or "").strip()
    out["vendor_name"] = (out.get("vendor_name") or "").strip()
    out["description"] = (out.get("description") or "").strip()
    out["vendor_contact"] = (out.get("vendor_contact") or "").strip()
    out["vendor_phone"] = (out.get("vendor_phone") or "").strip()
    out["vendor_email"] = (out.get("vendor_email") or "").strip()
    out["invoice_number"] = (out.get("invoice_number") or "").strip()
    out["missing_document_reason"] = (out.get("missing_document_reason") or "").strip()
    out["backdated_reason"] = (out.get("backdated_reason") or "").strip()
    if not out["title"]:
        raise ValidationError({"title": "Title is required."})
    if not out["vendor_name"]:
        raise ValidationError({"vendor_name": "Vendor name is required."})
    return out


def get_scoped_expenses(user):
    if not can_view_expenses(user):
        return Expense.objects.none()
    qs = Expense.objects.select_related(
        "centre",
        "category",
        "created_by",
        "submitted_by",
    ).prefetch_related("attachments")
    return scope_queryset_by_centre(qs, user, field="centre_id")


def expense_summary_stats(user):
    qs = get_scoped_expenses(user)
    agg = qs.aggregate(
        total=Count("id"),
        draft_count=Count("id", filter=Q(approval_status=Expense.ApprovalStatus.DRAFT)),
        pending_count=Count(
            "id", filter=Q(approval_status=Expense.ApprovalStatus.PENDING_APPROVAL)
        ),
        pending_amount=Sum(
            "amount",
            filter=Q(approval_status=Expense.ApprovalStatus.PENDING_APPROVAL),
        ),
    )
    pending_amount = agg.get("pending_amount")
    if pending_amount is None:
        pending_amount = ZERO
    return {
        "total": agg["total"] or 0,
        "draft_count": agg["draft_count"] or 0,
        "pending_count": agg["pending_count"] or 0,
        "pending_amount": pending_amount,
    }


def centres_for_expense_form(user):
    return get_authorized_centres(user).filter(is_active=True)


def categories_for_expense_form():
    return ExpenseCategory.objects.filter(is_active=True).order_by("name", "id")


@transaction.atomic
def create_expense_draft(*, actor, centre: Centre, category: ExpenseCategory, **fields) -> Expense:
    if not can_create_expenses(actor):
        raise ValidationError("You do not have permission to create expenses.")
    business_date = fields.pop("business_date", None)
    normalized = _normalize_expense_fields(fields)
    locked_centre = Centre.objects.select_for_update().get(pk=centre.pk)
    require_centre_access(actor, locked_centre)
    _require_active_centre(locked_centre)
    locked_category = _require_active_category(category)
    today = business_today(as_of=business_date)
    _validate_expense_date(
        normalized["expense_date"],
        backdated_reason=normalized.get("backdated_reason", ""),
        today=today,
    )

    expense = Expense(
        centre=locked_centre,
        category=locked_category,
        approval_status=Expense.ApprovalStatus.DRAFT,
        created_by=actor,
        updated_by=actor,
        **_snapshot_centre(locked_centre),
        **_snapshot_category(locked_category),
        **normalized,
    )
    expense.full_clean()
    expense.save()
    emit_expense_audit(event="draft_created", expense=expense, user=actor)
    return expense


@transaction.atomic
def update_expense_draft(*, actor, expense: Expense, centre: Centre | None = None, category: ExpenseCategory | None = None, **fields) -> Expense:
    if not can_edit_expense_draft(actor, expense):
        raise ValidationError("You cannot edit this expense draft.")
    locked = (
        Expense.objects.select_for_update()
        .select_related("centre", "category")
        .get(pk=expense.pk)
    )
    if locked.approval_status != Expense.ApprovalStatus.DRAFT:
        raise ValidationError("Only draft expenses can be edited.")
    locked_centre = Centre.objects.select_for_update().get(
        pk=(centre.pk if centre is not None else locked.centre_id)
    )
    require_centre_access(actor, locked_centre)
    _require_active_centre(locked_centre)
    locked_category = locked.category
    if category is not None:
        locked_category = _require_active_category(category)

    business_date = fields.pop("business_date", None)
    normalized = _normalize_expense_fields({**fields})
    today = business_today(as_of=business_date)
    _validate_expense_date(
        normalized["expense_date"],
        backdated_reason=normalized.get("backdated_reason", ""),
        today=today,
    )

    for key, value in normalized.items():
        setattr(locked, key, value)
    locked.centre = locked_centre
    locked.category = locked_category
    locked.updated_by = actor
    locked.centre_code_snapshot = locked_centre.code
    locked.centre_name_snapshot = locked_centre.name
    locked.category_name_snapshot = locked_category.name
    locked.category_code_snapshot = locked_category.code or ""
    locked.full_clean()
    locked.save()
    emit_expense_audit(event="draft_updated", expense=locked, user=actor)
    return locked


def _active_attachment_count(expense: Expense) -> int:
    return expense.attachments.filter(is_active=True).count()


def _validate_submit_readiness(expense: Expense) -> None:
    errors = {}
    active_count = _active_attachment_count(expense)
    # EX11: supporting docs optional; when none are attached, a non-blank reason is mandatory.
    if active_count == 0 and not (expense.missing_document_reason or "").strip():
        errors["missing_document_reason"] = (
            "Provide a reason when supporting documents are not available."
        )
    if expense.funding_classification == Expense.FundingClassification.ORG_ALREADY_PAID:
        has_proof = expense.attachments.filter(
            is_active=True,
            document_type=ExpenseAttachment.DocumentType.PAYMENT_PROOF,
        ).exists()
        if not has_proof:
            if not getattr(settings, "PRIVATE_UPLOADS_ENABLED", True):
                errors["funding_classification"] = (
                    "Already-paid organization expenses require a payment proof "
                    "attachment. Uploads remain unavailable until durable private "
                    "storage is configured."
                )
            else:
                errors["funding_classification"] = (
                    "At least one payment proof attachment is required when marking "
                    "the expense as already paid."
                )
    if errors:
        raise ValidationError(errors)


@transaction.atomic
def submit_expense(*, actor, expense: Expense, business_date: date | None = None) -> Expense:
    if not can_submit_expenses(actor):
        raise ValidationError("You do not have permission to submit expenses.")
    locked_centre = Centre.objects.select_for_update().get(pk=expense.centre_id)
    require_centre_access(actor, locked_centre)
    locked = (
        Expense.objects.select_for_update()
        .prefetch_related("attachments")
        .get(pk=expense.pk)
    )
    if not can_access_expense(actor, locked):
        raise ValidationError("You cannot access this expense.")
    if locked.approval_status != Expense.ApprovalStatus.DRAFT:
        raise ValidationError("Only draft expenses can be submitted.")
    today = business_today(as_of=business_date)
    _validate_expense_date(
        locked.expense_date,
        backdated_reason=locked.backdated_reason,
        today=today,
    )
    _validate_submit_readiness(locked)
    from_status = locked.approval_status
    locked_number = (locked.expense_number or "").strip()
    if locked_number:
        locked.submission_version = int(locked.submission_version or 0) + 1
        _clear_submit_denorm(locked)
    else:
        locked.expense_number = allocate_expense_number(when=today)
        locked.submission_version = 1
    locked.approval_status = Expense.ApprovalStatus.PENDING_APPROVAL
    locked.submitted_by = actor
    locked.submitted_at = timezone.now()
    locked.updated_by = actor
    locked.full_clean()
    locked.save()
    from .expense_approvals import record_submit_history

    record_submit_history(
        actor=actor,
        expense=locked,
        from_status=from_status,
        submission_version=locked.submission_version,
    )
    emit_expense_audit(event="submitted", expense=locked, user=actor)
    return locked


def _clear_submit_denorm(expense: Expense) -> None:
    """Clear approval/rejection denormalized fields when resubmitting from draft."""
    expense.approved_by = None
    expense.approved_at = None
    expense.rejected_by = None
    expense.rejected_at = None
    expense.rejection_reason = ""
    expense.cancelled_by = None
    expense.cancelled_at = None
    expense.cancellation_reason = ""


def _detect_file_kind(head: bytes) -> str | None:
    if head.startswith(b"%PDF"):
        return "application/pdf"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def sanitize_attachment_filename(name: str) -> str:
    base = Path(name or "upload").name
    # Drop absolute/drive prefixes and traversal segments before basename.
    base = base.replace("\\", "/").split("/")[-1]
    base = base.replace("..", "").strip() or "upload"
    # Strip control characters and other unsafe bytes.
    base = "".join(ch for ch in base if ch.isprintable() and ch not in "\r\n\t")
    cleaned = _FILENAME_UNSAFE.sub("_", base)
    return cleaned[:200] or "upload"


def validate_attachment_upload(upload: UploadedFile) -> tuple[str, str, int]:
    max_bytes = settings.EXPENSE_ATTACHMENT_MAX_BYTES
    size = upload.size or 0
    if size <= 0:
        raise ValidationError({"file": "Uploaded file is empty."})
    if size > max_bytes:
        raise ValidationError(
            {"file": f"File size must not exceed {max_bytes // (1024 * 1024)} MB."}
        )
    upload.seek(0)
    head = upload.read(512)
    upload.seek(0)
    kind = _detect_file_kind(head)
    allowed = settings.EXPENSE_ATTACHMENT_ALLOWED_CONTENT_TYPES
    if kind is None or kind not in allowed:
        raise ValidationError(
            {"file": "Only PDF, JPEG, PNG, and WebP files are allowed."}
        )
    filename = sanitize_attachment_filename(upload.name)
    # Extension alone is insufficient; when present it must agree with sniff.
    if not extension_matches_kind(filename, kind):
        raise ValidationError(
            {"file": "File extension does not match the detected file type."}
        )
    # Never trust the client-declared Content-Type.
    return filename, kind, size


@transaction.atomic
def add_expense_attachment(
    *,
    actor,
    expense: Expense,
    upload: UploadedFile,
    document_type: str,
) -> ExpenseAttachment:
    if not getattr(settings, "PRIVATE_UPLOADS_ENABLED", True):
        raise ValidationError(
            "Private attachment uploads are disabled until durable storage is available."
        )
    if not can_edit_expense_draft(actor, expense):
        raise ValidationError("You cannot attach files to this expense.")
    locked_centre = Centre.objects.select_for_update().get(pk=expense.centre_id)
    require_centre_access(actor, locked_centre)
    locked = Expense.objects.select_for_update().get(pk=expense.pk)
    if locked.approval_status != Expense.ApprovalStatus.DRAFT:
        raise ValidationError("Attachments can only be added while the expense is a draft.")
    valid_types = {c.value for c in ExpenseAttachment.DocumentType}
    if document_type not in valid_types:
        raise ValidationError({"document_type": "Select a valid document type."})
    active = locked.attachments.filter(is_active=True).count()
    if active >= settings.EXPENSE_ATTACHMENT_MAX_FILES:
        raise ValidationError(
            {"file": f"At most {settings.EXPENSE_ATTACHMENT_MAX_FILES} attachments allowed."}
        )
    filename, content_type, byte_size = validate_attachment_upload(upload)
    attachment = ExpenseAttachment(
        expense=locked,
        document_type=document_type,
        original_filename=filename,
        content_type=content_type,
        byte_size=byte_size,
        uploaded_by=actor,
        is_active=True,
    )
    attachment.file.save(filename, upload, save=False)
    attachment.full_clean()
    attachment.save()
    emit_expense_audit(
        event="attachment_added",
        expense=locked,
        user=actor,
        metadata={"attachment_id": attachment.pk, "document_type": document_type},
    )
    return attachment


@transaction.atomic
def soft_remove_attachment(*, actor, attachment: ExpenseAttachment) -> ExpenseAttachment:
    locked = (
        ExpenseAttachment.objects.select_for_update()
        .select_related("expense")
        .get(pk=attachment.pk)
    )
    expense = locked.expense
    if not can_edit_expense_draft(actor, expense):
        raise ValidationError("You cannot remove attachments from this expense.")
    Centre.objects.select_for_update().get(pk=expense.centre_id)
    if expense.approval_status != Expense.ApprovalStatus.DRAFT:
        raise ValidationError("Attachments can only be removed while the expense is a draft.")
    if not locked.is_active:
        return locked
    locked.is_active = False
    locked.save(update_fields=["is_active"])
    emit_expense_audit(
        event="attachment_removed",
        expense=expense,
        user=actor,
        metadata={"attachment_id": locked.pk},
    )
    return locked