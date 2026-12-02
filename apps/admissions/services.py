"""Admission number allocation, eligibility, conversion, and cancel helpers."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from apps.enquiries.models import Enquiry
from common.choices import AdmissionStatus, BatchStatus, EnquiryStatus

from .models import Admission

# Lock order for create+payment (document for P015-B2):
# 1) Validate batch capacity without holding long locks (assert_batch_eligible).
# 2) Insert admission (number allocation retry).
# 3) select_for_update(admission) inside record_payment.
# Do not lock Batch after locking Admission in the same flow.

ELIGIBLE_BATCH_STATUSES = {BatchStatus.SCHEDULED, BatchStatus.ONGOING}


def allocate_admission_number(*, admission_date=None) -> str:
    """Return next ADM-YYYY-#### for the admission date's calendar year."""
    day = admission_date or timezone.localdate()
    year = day.year
    prefix = f"ADM-{year}-"
    latest = (
        Admission.objects.filter(admission_number__startswith=prefix)
        .aggregate(Max("admission_number"))
        .get("admission_number__max")
    )
    next_number = 1
    if latest:
        try:
            next_number = int(latest.rsplit("-", 1)[-1]) + 1
        except ValueError:
            next_number = (
                Admission.objects.filter(admission_number__startswith=prefix).count() + 1
            )
    return f"{prefix}{next_number:04d}"


def active_enrolment_count(batch, *, exclude_pk=None) -> int:
    qs = Admission.objects.filter(batch=batch, status=AdmissionStatus.ACTIVE)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.count()


def assert_batch_eligible(
    batch,
    *,
    exclude_admission_pk=None,
    allow_historical=False,
) -> None:
    """Validate batch for new enrolment or a move onto a different batch.

    ``allow_historical=True`` keeps an existing admission on its current batch
    after that batch is completed or cancelled (edit without reassignment).
    """
    if not allow_historical and batch.status not in ELIGIBLE_BATCH_STATUSES:
        raise ValidationError(
            {
                "batch": (
                    f"Select a scheduled or ongoing batch "
                    f"(current status: {batch.get_status_display()})."
                )
            }
        )
    if batch.max_capacity is not None:
        enrolled = active_enrolment_count(batch, exclude_pk=exclude_admission_pk)
        if enrolled >= batch.max_capacity:
            raise ValidationError(
                {
                    "batch": (
                        f"Batch {batch.batch_number} is at capacity "
                        f"({enrolled}/{batch.max_capacity})."
                    )
                }
            )


def save_new_admission(admission: Admission) -> Admission:
    """Persist a new admission with concurrency-tolerant number assignment."""
    if admission.pk:
        raise ValidationError("save_new_admission is only for new admissions.")
    assert_batch_eligible(admission.batch)
    if admission.course_id != admission.batch.course_id:
        raise ValidationError({"course": "Course must match the selected batch course."})

    # Snapshot catalogue fee at create only; never invent or backfill later.
    if admission.standard_fee_at_admission is None and admission.course_id:
        course = admission.course
        if course.standard_fee is not None:
            admission.standard_fee_at_admission = course.standard_fee

    last_error = None
    for _ in range(1, 100):
        admission.admission_number = allocate_admission_number(
            admission_date=admission.admission_date
        )
        try:
            with transaction.atomic():
                admission.save()
            return admission
        except IntegrityError as exc:
            last_error = exc
            admission.pk = None
            admission.admission_number = ""
            continue
    raise ValidationError(
        f"Could not save admission with a unique number ({last_error})."
    )


def convert_enquiry_to_admission(
    *,
    enquiry: Enquiry,
    batch,
    agreed_fee,
    admission_date=None,
    student_name="",
    mobile="",
    email="",
    qualification="",
    remarks="",
    user=None,
) -> Admission:
    """Create admission from enquiry and mark enquiry CONVERTED atomically."""
    if enquiry.status == EnquiryStatus.CONVERTED and enquiry.admissions.exists():
        raise ValidationError("This enquiry is already converted to an admission.")
    if Admission.objects.filter(enquiry=enquiry).exists():
        raise ValidationError("This enquiry is already linked to an admission.")
    if batch.course_id != enquiry.course_id:
        raise ValidationError(
            {"batch": "Selected batch course must match the enquiry course."}
        )

    admission = Admission(
        student_name=(student_name or enquiry.candidate_name).strip(),
        mobile=(mobile or enquiry.mobile).strip(),
        email=(email or "").strip(),
        qualification=(qualification or "").strip(),
        course=enquiry.course,
        batch=batch,
        enquiry=enquiry,
        admission_date=admission_date or timezone.localdate(),
        agreed_fee=agreed_fee,
        status=AdmissionStatus.ACTIVE,
        remarks=(remarks or "").strip(),
        created_by=user,
        updated_by=user,
    )
    with transaction.atomic():
        admission = save_new_admission(admission)
        enquiry.status = EnquiryStatus.CONVERTED
        enquiry.next_follow_up_at = None
        enquiry.next_follow_up_action = ""
        enquiry.save(
            update_fields=[
                "status",
                "next_follow_up_at",
                "next_follow_up_action",
                "updated_at",
            ]
        )
    return admission


def create_admission_with_optional_payment(
    *,
    admission: Admission | None = None,
    enquiry: Enquiry | None = None,
    batch=None,
    agreed_fee=None,
    admission_date=None,
    student_name="",
    mobile="",
    email="",
    qualification="",
    remarks="",
    user=None,
    initial_payment: dict | None = None,
) -> tuple[Admission, object | None]:
    """Create (or convert) an admission and optionally record the first payment.

    Outer atomic wraps admission + enquiry conversion + payment so a failed
    payment rolls back the admission and any enquiry CONVERTED update.
    """
    from apps.finance.services import record_payment

    with transaction.atomic():
        if enquiry is not None:
            created = convert_enquiry_to_admission(
                enquiry=enquiry,
                batch=batch,
                agreed_fee=agreed_fee,
                admission_date=admission_date,
                student_name=student_name,
                mobile=mobile,
                email=email,
                qualification=qualification,
                remarks=remarks,
                user=user,
            )
        else:
            if admission is None:
                raise ValidationError("Admission instance is required for direct create.")
            created = save_new_admission(admission)

        payment = None
        if initial_payment:
            payment = record_payment(
                admission=created,
                amount=initial_payment["amount"],
                mode=initial_payment["mode"],
                payment_date=initial_payment.get("payment_date"),
                external_reference=initial_payment.get("external_reference") or "",
                remarks=initial_payment.get("remarks") or "",
                user=user,
                idempotency_key=initial_payment.get("idempotency_key"),
            )
        return created, payment


def cancel_admission(admission: Admission, *, user) -> Admission:
    if admission.status == AdmissionStatus.CANCELLED:
        raise ValidationError("Admission is already cancelled.")
    # P015-B1 safeguard until cancellation/reversal workflow (P015-B3) lands.
    from apps.finance.services import admission_has_financial_history

    if admission_has_financial_history(admission):
        raise ValidationError(
            "Admissions with payment history cannot be cancelled until the "
            "financial cancellation workflow is approved."
        )
    admission.status = AdmissionStatus.CANCELLED
    admission.updated_by = user
    admission.save(update_fields=["status", "updated_at", "updated_by"])
    return admission
