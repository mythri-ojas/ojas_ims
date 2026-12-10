"""Reproducible synthetic UAT fixture builder (P022-A).

Creates disposable business data for isolated UAT only. Does not expand
permissions or change approved financial calculations.
"""

from __future__ import annotations

import secrets
import string
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.batches.models import Batch
from apps.batches.services import save_new_batch
from apps.core.centre_memberships import assign_user_to_centre, revoke_centre_membership
from apps.core.centres import create_centre
from apps.core.models import Centre, UserCentreMembership
from apps.courses.models import Course
from apps.enquiries.models import Enquiry, EnquiryFollowUp
from apps.faculty.models import Faculty
from apps.finance.expense_categories import create_expense_category
from apps.finance.expenses import create_expense_draft
from apps.finance.models import Expense, ExpenseAttachment, ExpenseCategory, Payment, Receipt
from apps.finance.services import record_payment
from common.choices import (
    AdmissionStatus,
    BatchStatus,
    EnquirySource,
    EnquiryStatus,
    FacultyType,
    PaymentMode,
    PaymentStatus,
)
from common.uat_safety import assert_isolated_uat_environment

UserModel = get_user_model()

UAT_USERNAME_PREFIX = "uat_"
SYNTHETIC_FEE_NOTE = "SYNTHETIC UAT FEE — NOT OPERATIONAL PRICING"

COURSE_SPECS = (
    ("UAT MS Office", "MO", "8500.00", True),
    ("UAT Spoken English", "SE", "7500.00", True),
    ("UAT Spanish", "SP", "12000.00", True),
    ("UAT C Programming", "CP", "9000.00", True),
    ("UAT Python with AI", "PA", "18000.00", True),
    ("UAT Java with AI", "JA", "18500.00", True),
    ("UAT Data Analytics", "DA", "22000.00", True),
    ("UAT Python Full Stack", "PF", "25000.00", True),
    ("UAT Java Full Stack", "JF", "25500.00", True),
    ("UAT Legacy Typing", "LT", "3000.00", False),
)

CATEGORY_SPECS = (
    ("UAT Rent", "UATR"),
    ("UAT Electricity", "UATE"),
    ("UAT Internet", "UATI"),
    ("UAT Office Supplies", "UATO"),
    ("UAT Maintenance", "UATM"),
    ("UAT Marketing", "UATK"),
    ("UAT Other", "UATX"),
)

ACTIVE_COURSE_CODES = ("MO", "SE", "PA", "JA", "DA", "PF", "JF", "CP", "SP")


@dataclass
class UatSeedResult:
    users: dict = field(default_factory=dict)
    passwords: dict = field(default_factory=dict)
    centres: dict = field(default_factory=dict)
    courses: dict = field(default_factory=dict)
    faculty: dict = field(default_factory=dict)
    batches: dict = field(default_factory=dict)
    enquiries: list = field(default_factory=list)
    admissions: dict = field(default_factory=dict)
    payments: list = field(default_factory=list)
    categories: dict = field(default_factory=dict)
    expenses: list = field(default_factory=list)
    reference_date: date | None = None


def generate_temporary_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def write_credentials_file(passwords: dict[str, str], path: Path | None = None) -> Path:
    target = Path(path or getattr(settings, "UAT_CREDENTIALS_PATH"))
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# OjasIMS synthetic UAT credentials — LOCAL ONLY",
        "# DO NOT COMMIT. DO NOT USE IN PRODUCTION.",
        f"# Generated: {timezone.now().isoformat()}",
        "# Obtain by authorized local procedure only:",
        "#   python manage.py seed_uat_synthetic --settings=config.settings.uat",
        "# Credentials are written only to .uat/credentials.local.txt (gitignored).",
        "",
    ]
    for username, password in sorted(passwords.items()):
        lines.append(f"{username}={password}")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    return target


def seed_synthetic_uat(*, reset: bool = False, reference_date: date | None = None) -> UatSeedResult:
    assert_isolated_uat_environment(operation="seed_uat_synthetic")
    if reset:
        reset_synthetic_uat(preserve_schema=True)

    ref = reference_date or timezone.localdate()
    result = UatSeedResult(reference_date=ref)

    with transaction.atomic():
        director = _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}director",
            role=User.Role.DIRECTOR,
            is_staff=True,
            first_name="UAT",
            last_name="Director",
        )
        admin = _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}admin",
            role=User.Role.ADMIN,
            is_staff=True,
            first_name="UAT",
            last_name="Admin",
        )
        manager = _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}manager",
            role=User.Role.MANAGER,
            is_staff=True,
            first_name="UAT",
            last_name="Manager",
        )
        counsellor = _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}counsellor",
            role=User.Role.COUNSELLOR,
            first_name="UAT",
            last_name="Counsellor",
        )
        finance = _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}finance",
            role=User.Role.FINANCE,
            is_staff=True,
            first_name="UAT",
            last_name="Finance",
        )
        multi = _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}manager_multi",
            role=User.Role.MANAGER,
            is_staff=True,
            first_name="UAT",
            last_name="MultiCentre",
        )
        single = _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}counsellor_a",
            role=User.Role.COUNSELLOR,
            first_name="UAT",
            last_name="CentreA",
        )
        _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}no_centre",
            role=User.Role.COUNSELLOR,
            first_name="UAT",
            last_name="NoCentre",
        )
        _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}inactive",
            role=User.Role.COUNSELLOR,
            is_active=False,
            first_name="UAT",
            last_name="Inactive",
        )
        revoked = _ensure_user(
            result,
            username=f"{UAT_USERNAME_PREFIX}revoked",
            role=User.Role.COUNSELLOR,
            first_name="UAT",
            last_name="Revoked",
        )

        centre_a = _ensure_centre(
            result,
            actor=director,
            key="A",
            code="UATA",
            name="UAT Centre A",
            city="Uatnagar",
        )
        centre_b = _ensure_centre(
            result,
            actor=director,
            key="B",
            code="UATB",
            name="UAT Centre B",
            city="Uatpur",
        )
        _ensure_centre(
            result,
            actor=director,
            key="C",
            code="UATC",
            name="UAT Centre C — inactive",
            city="Uatville",
            active=False,
        )

        _assign_if_needed(director, manager, centre_a, make_default=True)
        _assign_if_needed(director, counsellor, centre_a, make_default=True)
        _assign_if_needed(director, finance, centre_a, make_default=True)
        _assign_if_needed(director, single, centre_a, make_default=True)
        _assign_if_needed(director, multi, centre_a, make_default=True)
        _assign_if_needed(director, multi, centre_b, make_default=False)
        membership = _assign_if_needed(director, revoked, centre_b, make_default=True)
        if membership is not None and membership.is_active:
            revoke_centre_membership(membership, actor=director)

        for name, code, fee, active in COURSE_SPECS:
            course = Course.objects.filter(course_code=code).first()
            if course is None:
                course = Course.objects.create(
                    name=name,
                    course_code=code,
                    standard_fee=Decimal(fee),
                    is_active=active,
                )
            else:
                course.name = name
                course.standard_fee = Decimal(fee)
                course.is_active = active
                course.save(update_fields=["name", "standard_fee", "is_active", "updated_at"])
            result.courses[code] = course

        active_courses = [result.courses[code] for code in ACTIVE_COURSE_CODES]

        fac_active = _ensure_faculty(
            result,
            key="active",
            name="UAT Faculty Active",
            mobile="9000111001",
            actor=admin,
            courses=active_courses[:3],
            faculty_type=FacultyType.FULL_TIME,
        )
        fac_multi = _ensure_faculty(
            result,
            key="multi",
            name="UAT Faculty Multi",
            mobile="9000111002",
            actor=admin,
            courses=active_courses,
            faculty_type=FacultyType.VISITING,
        )
        _ensure_faculty(
            result,
            key="inactive",
            name="UAT Faculty Inactive",
            mobile="9000111003",
            actor=admin,
            courses=[result.courses["MO"]],
            is_active=False,
            faculty_type=FacultyType.PART_TIME,
        )

        result.batches["scheduled"] = _ensure_batch(
            course=result.courses["PA"],
            faculty=fac_active,
            actor=manager,
            start=ref + timedelta(days=14),
            end=ref + timedelta(days=74),
            status=BatchStatus.SCHEDULED,
            capacity=20,
            start_hour=9,
        )
        result.batches["ongoing"] = _ensure_batch(
            course=result.courses["PF"],
            faculty=fac_multi,
            actor=manager,
            start=ref - timedelta(days=10),
            end=ref + timedelta(days=50),
            status=BatchStatus.ONGOING,
            capacity=15,
            start_hour=10,
        )
        result.batches["completed"] = _ensure_batch(
            course=result.courses["MO"],
            faculty=fac_active,
            actor=manager,
            start=ref - timedelta(days=90),
            end=ref - timedelta(days=30),
            status=BatchStatus.COMPLETED,
            capacity=12,
            start_hour=11,
        )
        result.batches["cancelled"] = _ensure_batch(
            course=result.courses["SE"],
            faculty=fac_multi,
            actor=manager,
            start=ref + timedelta(days=7),
            end=ref + timedelta(days=37),
            status=BatchStatus.CANCELLED,
            capacity=10,
            start_hour=14,
        )
        result.batches["full"] = _ensure_batch(
            course=result.courses["JA"],
            faculty=fac_multi,
            actor=manager,
            start=ref - timedelta(days=5),
            end=ref + timedelta(days=55),
            status=BatchStatus.ONGOING,
            capacity=1,
            start_hour=16,
        )

        enquiry_specs = (
            ("UAT Candidate New", "9000222001", EnquiryStatus.NEW, ref + timedelta(days=1)),
            ("UAT Candidate Interested", "9000222002", EnquiryStatus.INTERESTED, ref + timedelta(days=2)),
            ("UAT Candidate Followup", "9000222003", EnquiryStatus.FOLLOW_UP, ref),
            ("UAT Candidate Overdue", "9000222004", EnquiryStatus.FOLLOW_UP, ref - timedelta(days=3)),
            ("UAT Candidate Converted", "9000222005", EnquiryStatus.CONVERTED, None),
        )
        for idx, (name, mobile, status, follow_up) in enumerate(enquiry_specs):
            course = active_courses[idx % len(active_courses)]
            enquiry = Enquiry.objects.filter(mobile=mobile).first()
            follow_dt = None
            if follow_up is not None:
                follow_dt = timezone.make_aware(datetime.combine(follow_up, time(11, 0)))
            if enquiry is None:
                enquiry = Enquiry.objects.create(
                    candidate_name=name,
                    mobile=mobile,
                    course=course,
                    source=EnquirySource.WALK_IN,
                    status=status,
                    remarks=f"{SYNTHETIC_FEE_NOTE}; fixture enquiry",
                    next_follow_up_at=follow_dt,
                    created_by=counsellor,
                    assigned_to=counsellor,
                )
            result.enquiries.append(enquiry)

        # Course must match batch.course (admission service invariant).
        # Settled student uses a dedicated ongoing/settlement-eligible batch
        # because completed/cancelled batches reject new enrolment.
        result.batches["settlement"] = _ensure_batch(
            course=result.courses["MO"],
            faculty=fac_active,
            actor=manager,
            start=ref - timedelta(days=20),
            end=ref + timedelta(days=40),
            status=BatchStatus.ONGOING,
            capacity=12,
            start_hour=12,
        )
        result.admissions["unpaid"] = _ensure_admission(
            student_name="UAT Student Unpaid",
            mobile="9000333001",
            course=result.batches["ongoing"].course,
            batch=result.batches["ongoing"],
            agreed_fee="25000.00",
            actor=admin,
            admission_date=ref - timedelta(days=2),
        )
        result.admissions["partial"] = _ensure_admission(
            student_name="UAT Student Partial",
            mobile="9000333002",
            course=result.batches["ongoing"].course,
            batch=result.batches["ongoing"],
            agreed_fee="25000.00",
            actor=admin,
            admission_date=ref - timedelta(days=5),
        )
        result.admissions["settled"] = _ensure_admission(
            student_name="UAT Student Settled",
            mobile="9000333003",
            course=result.batches["settlement"].course,
            batch=result.batches["settlement"],
            agreed_fee="8500.00",
            actor=admin,
            admission_date=ref - timedelta(days=40),
        )
        result.admissions["capacity"] = _ensure_admission(
            student_name="UAT Student Capacity",
            mobile="9000333004",
            course=result.batches["full"].course,
            batch=result.batches["full"],
            agreed_fee="18500.00",
            actor=admin,
            admission_date=ref - timedelta(days=1),
        )

        if not Payment.objects.filter(
            admission=result.admissions["partial"],
            status=PaymentStatus.POSTED,
        ).exists():
            # Payment date must be business today until backdated rules are approved.
            payment = record_payment(
                admission=result.admissions["partial"],
                amount=Decimal("10000.00"),
                mode=PaymentMode.UPI,
                payment_date=ref,
                user=finance,
                remarks=SYNTHETIC_FEE_NOTE,
                external_reference="UAT-UPI-PARTIAL-001",
                idempotency_key="uat-partial-10000",
            )
            result.payments.append(payment)

        if not Payment.objects.filter(
            admission=result.admissions["settled"],
            status=PaymentStatus.POSTED,
        ).exists():
            payment = record_payment(
                admission=result.admissions["settled"],
                amount=Decimal("8500.00"),
                mode=PaymentMode.CASH,
                payment_date=ref,
                user=finance,
                remarks=SYNTHETIC_FEE_NOTE,
                idempotency_key="uat-settled-8500",
            )
            result.payments.append(payment)

        for name, code in CATEGORY_SPECS:
            existing = ExpenseCategory.objects.filter(code=code).first()
            if existing is None:
                cat = create_expense_category(actor=director, name=name, code=code)
            else:
                cat = existing
            result.categories[code] = cat

        if not Expense.objects.filter(title="UAT Rent Draft").exists():
            draft = create_expense_draft(
                actor=admin,
                centre=centre_a,
                category=result.categories["UATR"],
                title="UAT Rent Draft",
                amount=Decimal("15000.00"),
                expense_date=ref,
                vendor_name="UAT Synthetic Landlord",
                funding_classification=Expense.FundingClassification.ORG_OBLIGATION,
                description=SYNTHETIC_FEE_NOTE,
            )
            result.expenses.append(draft)
        else:
            result.expenses.extend(list(Expense.objects.filter(title="UAT Rent Draft")))

        _ensure_private_attachment_samples()

    write_credentials_file(result.passwords)
    return result


def reset_synthetic_uat(*, preserve_schema: bool = True) -> None:
    """Delete synthetic UAT rows only. Does not drop schema or touch operational DBs."""
    assert_isolated_uat_environment(operation="reset_uat_synthetic")
    if not preserve_schema:
        raise ValueError("Schema drop is not supported by reset_synthetic_uat.")

    with transaction.atomic():
        ExpenseAttachment.objects.all().delete()
        Expense.objects.all().delete()
        Receipt.objects.all().delete()
        Payment.objects.all().delete()
        Admission.objects.all().delete()
        EnquiryFollowUp.objects.all().delete()
        Enquiry.objects.all().delete()
        Batch.objects.all().delete()
        Faculty.objects.all().delete()
        Course.objects.filter(course_code__in=[c[1] for c in COURSE_SPECS]).delete()
        ExpenseCategory.objects.filter(code__in=[c[1] for c in CATEGORY_SPECS]).delete()
        UserCentreMembership.objects.all().delete()
        Centre.objects.filter(code__in=["UATA", "UATB", "UATC"]).delete()
        UserModel.objects.filter(username__startswith=UAT_USERNAME_PREFIX).delete()

    media_root = Path(settings.MEDIA_ROOT)
    private = media_root / "private"
    if private.exists():
        for path in private.rglob("*"):
            if path.is_file():
                path.unlink(missing_ok=True)


def cleanup_uat_artifacts(*, remove_database: bool = False) -> list[str]:
    """Remove disposable UAT files. Never deletes project media/ or db.sqlite3."""
    assert_isolated_uat_environment(operation="cleanup_uat_artifacts")
    removed: list[str] = []
    media_root = Path(getattr(settings, "UAT_DISPOSABLE_MEDIA_ROOT"))
    if media_root.exists():
        for path in sorted(media_root.rglob("*"), reverse=True):
            if path.is_file():
                path.unlink(missing_ok=True)
                removed.append(str(path))
            elif path.is_dir():
                try:
                    path.rmdir()
                    removed.append(str(path))
                except OSError:
                    pass

    creds = Path(getattr(settings, "UAT_CREDENTIALS_PATH"))
    if creds.exists():
        creds.unlink()
        removed.append(str(creds))

    if remove_database:
        db_path = Path(getattr(settings, "UAT_DISPOSABLE_DB_PATH"))
        if db_path.exists():
            db_path.unlink()
            removed.append(str(db_path))
        for suffix in ("-wal", "-shm", "-journal"):
            side = Path(str(db_path) + suffix)
            if side.exists():
                side.unlink()
                removed.append(str(side))
    return removed


def _assign_if_needed(actor, user, centre, *, make_default: bool):
    existing = UserCentreMembership.objects.filter(user=user, centre=centre).first()
    if existing and existing.is_active:
        return existing
    if existing and not existing.is_active:
        # reactivate path goes through assign_user_to_centre
        pass
    return assign_user_to_centre(
        actor=actor, user=user, centre=centre, make_default=make_default
    )


def _ensure_user(result: UatSeedResult, *, username: str, role: str, **kwargs):
    password = generate_temporary_password()
    user = UserModel.objects.filter(username=username).first()
    defaults = {
        "role": role,
        "email": f"{username}@uat.ojasims.local",
        "is_staff": kwargs.pop("is_staff", False),
        "is_active": kwargs.pop("is_active", True),
        "first_name": kwargs.pop("first_name", "UAT"),
        "last_name": kwargs.pop("last_name", "User"),
    }
    defaults.update(kwargs)
    if user is None:
        user = UserModel.objects.create_user(username=username, password=password, **defaults)
    else:
        for key, value in defaults.items():
            setattr(user, key, value)
        user.set_password(password)
        user.save()
    result.users[username] = user
    result.passwords[username] = password
    return user


def _ensure_centre(result: UatSeedResult, *, actor, key: str, code: str, name: str, city: str, active: bool = True):
    centre = Centre.objects.filter(code=code).first()
    if centre is None:
        centre = create_centre(
            actor=actor,
            code=code,
            name=name,
            address=f"Synthetic {name} address",
            city=city,
            state="Andhra Pradesh",
            postal_code="515001",
            phone="9000000000",
            email=f"{code.lower()}@uat.ojasims.local",
        )
    else:
        centre.name = name
        centre.city = city
        centre.is_active = active
        centre.updated_by = actor
        centre.save()
    if centre.is_active != active:
        centre.is_active = active
        centre.updated_by = actor
        centre.save(update_fields=["is_active", "updated_by", "updated_at"])
    result.centres[key] = centre
    return centre


def _ensure_faculty(
    result,
    *,
    key,
    name,
    mobile,
    actor,
    courses,
    is_active=True,
    faculty_type="",
):
    faculty = Faculty.objects.filter(mobile=mobile).first()
    if faculty is None:
        faculty = Faculty.objects.create(
            name=name,
            mobile=mobile,
            email=f"{key}@uat.ojasims.local",
            is_active=is_active,
            faculty_type=faculty_type or "",
            created_by=actor,
            updated_by=actor,
        )
    else:
        faculty.name = name
        faculty.is_active = is_active
        faculty.faculty_type = faculty_type or faculty.faculty_type
        faculty.updated_by = actor
        faculty.save()
    faculty.courses.set(courses)
    result.faculty[key] = faculty
    return faculty


def _ensure_batch(*, course, faculty, actor, start, end, status, capacity, start_hour):
    existing = Batch.objects.filter(
        course=course,
        faculty=faculty,
        start_date=start,
        start_time=time(start_hour, 0),
    ).first()
    if existing:
        existing.status = status
        existing.max_capacity = capacity
        existing.end_date = end
        existing.updated_by = actor
        existing.save()
        return existing
    batch = Batch(
        course=course,
        faculty=faculty,
        start_date=start,
        end_date=end,
        start_time=time(start_hour, 0),
        end_time=time(start_hour + 2, 0),
        status=status,
        max_capacity=capacity,
        created_by=actor,
        updated_by=actor,
    )
    return save_new_batch(batch)


def _ensure_admission(*, student_name, mobile, course, batch, agreed_fee, actor, admission_date):
    existing = Admission.objects.filter(mobile=mobile).first()
    if existing:
        return existing
    admission = Admission(
        student_name=student_name,
        mobile=mobile,
        course=course,
        batch=batch,
        admission_date=admission_date,
        agreed_fee=Decimal(agreed_fee),
        status=AdmissionStatus.ACTIVE,
        created_by=actor,
        updated_by=actor,
    )
    return save_new_admission(admission)


def _ensure_private_attachment_samples() -> None:
    private = Path(settings.MEDIA_ROOT) / "private" / "uat_samples"
    private.mkdir(parents=True, exist_ok=True)
    samples = {
        "sample.pdf": b"%PDF-1.4\n%UAT synthetic\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n",
        "sample.jpg": (
            b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
            b"\xff\xd9"
        ),
        "sample.png": (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00"
            b"\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
        ),
        "sample.webp": b"RIFF\x1a\x00\x00\x00WEBPVP8 \x0e\x00\x00\x00\x10\x00\x00\x00",
    }
    for name, content in samples.items():
        path = private / name
        if not path.exists():
            path.write_bytes(content)
    _ = ContentFile(b"uat", name="uat-touch.txt")
