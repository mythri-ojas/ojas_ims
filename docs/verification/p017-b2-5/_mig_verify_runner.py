"""Isolated migration 0009 fresh/upgrade verification (synthetic only)."""

from __future__ import annotations

import json
import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import django
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
django.setup()

from apps.accounts.models import User  # noqa: E402
from apps.admissions.models import Admission  # noqa: E402
from apps.admissions.services import save_new_admission  # noqa: E402
from apps.admissions.tests.test_admission_management import make_batch_for_course  # noqa: E402
from apps.enquiries.tests.factories import make_course  # noqa: E402
from apps.finance.fee_schedules import create_draft_fee_schedule, draft_is_stale  # noqa: E402
from apps.finance.models import (  # noqa: E402
    FeeChangeRequest,
    FeeInstallment,
    FeeSchedule,
    FeeScheduleBaselinePayment,
    FeeScheduleReviewEvent,
    Payment,
    PaymentAllocation,
    Receipt,
    ReceiptSequence,
)
from apps.finance.services import (  # noqa: E402
    net_paid,
    outstanding_balance,
    record_payment,
    reverse_payment,
)
from common.choices import (  # noqa: E402
    AdmissionStatus,
    FeeScheduleStatus,
    PaymentMode,
    PaymentStatus,
)


def _money(v) -> Decimal:
    return Decimal(v)


def counts() -> dict:
    return {
        "admissions": Admission.objects.count(),
        "payments": Payment.objects.count(),
        "posted_payments": Payment.objects.filter(status=PaymentStatus.POSTED).count(),
        "reversed_payments": Payment.objects.filter(
            status=PaymentStatus.REVERSED
        ).count(),
        "receipts": Receipt.objects.count(),
        "receipt_sequences": ReceiptSequence.objects.count(),
        "schedules": FeeSchedule.objects.count(),
        "drafts": FeeSchedule.objects.filter(status=FeeScheduleStatus.DRAFT).count(),
        "installments": FeeInstallment.objects.count(),
        "baselines": FeeScheduleBaselinePayment.objects.count(),
        "allocations": PaymentAllocation.objects.count(),
        "fee_changes": FeeChangeRequest.objects.count(),
        "review_events": FeeScheduleReviewEvent.objects.count(),
    }


def write_report(name: str, payload: dict) -> None:
    path = OUT / name
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(path)


def seed_full_latest() -> dict:
    admin = User.objects.create_user(
        username="mig_admin", password="MigOnly25A", role=User.Role.ADMIN
    )
    director = User.objects.create_user(
        username="mig_dir", password="MigOnly25A", role=User.Role.DIRECTOR
    )
    mgr = User.objects.create_user(
        username="mig_mgr", password="MigOnly25A", role=User.Role.MANAGER
    )
    course = make_course(name="Mig Course B25A", course_code="M9")
    batch = make_batch_for_course(course, user=mgr, mobile="9000700299")
    batch.max_capacity = 40
    batch.save(update_fields=["max_capacity"])

    def make_adm(name, mobile, fee):
        adm = Admission(
            student_name=name,
            mobile=mobile,
            course=course,
            batch=batch,
            admission_date=timezone.localdate(),
            agreed_fee=_money(fee),
            status=AdmissionStatus.ACTIVE,
            created_by=mgr,
            updated_by=mgr,
        )
        return save_new_admission(adm)

    a0 = make_adm("No Pay", "9876651001", "10000.00")
    a1 = make_adm("Posted", "9876651002", "15000.00")
    p1 = record_payment(
        admission=a1,
        amount=_money("5000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key="mig-b25a-p1",
    )
    a2 = make_adm("Reversed", "9876651003", "12000.00")
    p2 = record_payment(
        admission=a2,
        amount=_money("2000.00"),
        mode=PaymentMode.CASH,
        user=admin,
        idempotency_key="mig-b25a-p2",
    )
    reverse_payment(payment=p2, user=director, reason="mig reverse seed")
    draft = create_draft_fee_schedule(
        admission=a1,
        user=admin,
        installments=[
            {
                "amount": _money("5000.00"),
                "due_date": timezone.localdate() + timedelta(days=7),
            }
        ],
    )
    review_active = FeeSchedule.objects.create(
        admission=a2,
        version=1,
        status=FeeScheduleStatus.ACTIVE,
        agreed_fee_snapshot=_money("12000.00"),
        valid_paid_baseline_snapshot=_money("0.00"),
        outstanding_baseline_snapshot=_money("12000.00"),
        total_scheduled_amount=_money("0.00"),
        created_by=admin,
        updated_by=admin,
        activated_at=timezone.now(),
        activated_by=admin,
        review_required=True,
        review_reason="mig review seed",
    )
    hist = FeeSchedule.objects.create(
        admission=a0,
        version=1,
        status=FeeScheduleStatus.SUPERSEDED,
        agreed_fee_snapshot=_money("10000.00"),
        valid_paid_baseline_snapshot=_money("0.00"),
        outstanding_baseline_snapshot=_money("10000.00"),
        total_scheduled_amount=_money("0.00"),
        created_by=admin,
        updated_by=admin,
    )
    return {
        "a0": a0.pk,
        "a1": a1.pk,
        "a2": a2.pk,
        "p1": p1.pk,
        "draft": draft.pk,
        "review_active": review_active.pk,
        "hist": hist.pk,
        "agreed_a1": str(a1.agreed_fee),
        "paid_a1": str(net_paid(a1)),
        "out_a1": str(outstanding_balance(a1)),
        "draft_fcr": draft.draft_basis_max_fee_change_request_id,
        "draft_review": draft.draft_basis_max_review_event_id,
        "draft_pay": draft.draft_basis_max_payment_id,
        "draft_stale": draft_is_stale(draft),
    }


def cmd_fresh() -> None:
    call_command("migrate", verbosity=0, interactive=False)
    meta = seed_full_latest()
    write_report(
        "migration-fresh-0009.json",
        {"phase": "fresh", "counts": counts(), "meta": meta},
    )


def _pragma_cols() -> set[str]:
    with connection.cursor() as cursor:
        return {
            row[1]
            for row in cursor.execute("PRAGMA table_info(finance_feeschedule)").fetchall()
        }


def cmd_seed_pre0009() -> None:
    executor = MigrationExecutor(connection)
    targets = [node for node in executor.loader.graph.leaf_nodes() if node[0] != "finance"]
    targets.append(("finance", "0008_fee_schedule_review_event_and_activation_snapshots"))
    executor.migrate(targets)
    cols = _pragma_cols()
    if "draft_basis_max_fee_change_request_id" in cols:
        raise SystemExit("Expected finance at 0008 without watermark columns.")

    state = executor.loader.project_state(targets)
    apps = state.apps
    HUser = apps.get_model("accounts", "User")
    HCourse = apps.get_model("courses", "Course")
    HBatch = apps.get_model("batches", "Batch")
    HAdmission = apps.get_model("admissions", "Admission")
    HPayment = apps.get_model("finance", "Payment")
    HSchedule = apps.get_model("finance", "FeeSchedule")
    HInstallment = apps.get_model("finance", "FeeInstallment")
    from django.contrib.auth.hashers import make_password

    pwd_hash = make_password("MigOnly25A")
    admin = HUser.objects.create(
        username="mig_admin_u",
        role="ADMIN",
        is_staff=True,
        is_active=True,
        password=pwd_hash,
    )
    director = HUser.objects.create(
        username="mig_dir_u",
        role="DIRECTOR",
        is_staff=True,
        is_active=True,
        password=pwd_hash,
    )
    mgr = HUser.objects.create(
        username="mig_mgr_u",
        role="MANAGER",
        is_staff=True,
        is_active=True,
        password=pwd_hash,
    )

    course = HCourse.objects.create(name="Mig Course U", course_code="MU", is_active=True)
    HFaculty = apps.get_model("faculty", "Faculty")
    faculty = HFaculty.objects.create(
        name="Mig Faculty U",
        mobile="9000700499",
        is_active=True,
        created_by_id=mgr.pk,
        updated_by_id=mgr.pk,
    )
    batch_fields = {f.name for f in HBatch._meta.fields}
    from datetime import time

    batch_kwargs = {
        "batch_number": "MIGU03122610AM",
        "course_id": course.pk,
        "faculty_id": faculty.pk,
        "start_date": timezone.localdate(),
        "end_date": timezone.localdate() + timedelta(days=60),
        "created_by_id": mgr.pk,
        "updated_by_id": mgr.pk,
    }
    if "max_capacity" in batch_fields:
        batch_kwargs["max_capacity"] = 40
    if "status" in batch_fields:
        batch_kwargs["status"] = "SCHEDULED"
    if "start_time" in batch_fields:
        batch_kwargs["start_time"] = time(10, 0)
    if "end_time" in batch_fields:
        batch_kwargs["end_time"] = time(12, 0)
    batch = HBatch.objects.create(**batch_kwargs)

    today = timezone.localdate()

    def hadm(name, mobile, fee, number):
        return HAdmission.objects.create(
            student_name=name,
            mobile=mobile,
            course_id=course.pk,
            batch_id=batch.pk,
            admission_date=today,
            agreed_fee=_money(fee),
            status="ACTIVE",
            admission_number=number,
            created_by_id=mgr.pk,
            updated_by_id=mgr.pk,
        )

    a0 = hadm("No Pay U", "9876652001", "10000.00", "ADM-MIG-0001")
    a1 = hadm("Posted U", "9876652002", "15000.00", "ADM-MIG-0002")
    a2 = hadm("Reversed U", "9876652003", "12000.00", "ADM-MIG-0003")

    pay_fields = {f.name for f in HPayment._meta.fields}
    p1_kwargs = dict(
        admission_id=a1.pk,
        amount=_money("5000.00"),
        mode="CASH",
        status="POSTED",
        payment_date=today,
        collected_by_id=admin.pk,
        payment_number="PAY-MIG-0001",
        idempotency_key="mig-u-p1",
        batch_at_payment_id=batch.pk,
    )
    p1 = HPayment.objects.create(**p1_kwargs)
    p2_kwargs = dict(
        admission_id=a2.pk,
        amount=_money("2000.00"),
        mode="CASH",
        status="REVERSED",
        payment_date=today,
        collected_by_id=admin.pk,
        payment_number="PAY-MIG-0002",
        idempotency_key="mig-u-p2",
        batch_at_payment_id=batch.pk,
        reversed_at=timezone.now(),
        reversed_by_id=director.pk,
        reversal_reason="mig reverse seed",
    )
    p2 = HPayment.objects.create(**p2_kwargs)

    draft = HSchedule.objects.create(
        admission_id=a1.pk,
        version=1,
        status="DRAFT",
        agreed_fee_snapshot=_money("15000.00"),
        valid_paid_baseline_snapshot=_money("5000.00"),
        outstanding_baseline_snapshot=_money("10000.00"),
        total_scheduled_amount=_money("5000.00"),
        draft_basis_max_payment_id=p1.pk,
        created_by_id=admin.pk,
        updated_by_id=admin.pk,
    )
    HInstallment.objects.create(
        schedule_id=draft.pk,
        sequence=1,
        amount=_money("5000.00"),
        due_date=today + timedelta(days=7),
        created_by_id=admin.pk,
    )
    review_active = HSchedule.objects.create(
        admission_id=a2.pk,
        version=1,
        status="ACTIVE",
        agreed_fee_snapshot=_money("12000.00"),
        valid_paid_baseline_snapshot=_money("0.00"),
        outstanding_baseline_snapshot=_money("12000.00"),
        total_scheduled_amount=_money("0.00"),
        created_by_id=admin.pk,
        updated_by_id=admin.pk,
        activated_at=timezone.now(),
        activated_by_id=admin.pk,
        review_required=True,
        review_reason="mig review seed",
    )
    hist = HSchedule.objects.create(
        admission_id=a0.pk,
        version=1,
        status="SUPERSEDED",
        agreed_fee_snapshot=_money("10000.00"),
        valid_paid_baseline_snapshot=_money("0.00"),
        outstanding_baseline_snapshot=_money("10000.00"),
        total_scheduled_amount=_money("0.00"),
        created_by_id=admin.pk,
        updated_by_id=admin.pk,
    )
    write_report(
        "migration-upgrade-pre-0009.json",
        {
            "phase": "pre_0009",
            "counts": {
                "admissions": HAdmission.objects.count(),
                "payments": HPayment.objects.count(),
                "schedules": HSchedule.objects.count(),
                "installments": HInstallment.objects.count(),
            },
            "meta": {
                "a0": a0.pk,
                "a1": a1.pk,
                "a2": a2.pk,
                "p1": p1.pk,
                "p2": p2.pk,
                "draft": draft.pk,
                "review_active": review_active.pk,
                "hist": hist.pk,
                "agreed_a1": str(a1.agreed_fee),
                "paid_a1": "5000.00",
                "out_a1": "10000.00",
                "draft_pay": draft.draft_basis_max_payment_id,
            },
            "columns": sorted(cols),
        },
    )


def cmd_upgrade() -> None:
    pre = json.loads((OUT / "migration-upgrade-pre-0009.json").read_text(encoding="utf-8"))
    # Count via SQL before migrate to avoid ORM column mismatch.
    with connection.cursor() as cursor:
        before = {
            "admissions": cursor.execute("select count(*) from admissions_admission").fetchone()[0],
            "payments": cursor.execute("select count(*) from finance_payment").fetchone()[0],
            "schedules": cursor.execute("select count(*) from finance_feeschedule").fetchone()[0],
            "installments": cursor.execute(
                "select count(*) from finance_feeinstallment"
            ).fetchone()[0],
        }
    call_command("migrate", "finance", "0009_fee_schedule_draft_basis_watermarks", verbosity=0)
    cols = _pragma_cols()
    after = counts()
    draft = FeeSchedule.objects.get(pk=pre["meta"]["draft"])
    a1 = Admission.objects.get(pk=pre["meta"]["a1"])
    assert draft.draft_basis_max_fee_change_request_id is None
    assert draft.draft_basis_max_review_event_id is None
    assert draft_is_stale(draft) is True
    write_report(
        "migration-upgrade-0009.json",
        {
            "phase": "post_0009",
            "before_counts": before,
            "after_counts": {
                "admissions": after["admissions"],
                "payments": after["payments"],
                "schedules": after["schedules"],
                "installments": after["installments"],
            },
            "row_counts_preserved": before
            == {
                "admissions": after["admissions"],
                "payments": after["payments"],
                "schedules": after["schedules"],
                "installments": after["installments"],
            },
            "columns_include_watermarks": {
                "draft_basis_max_fee_change_request_id": (
                    "draft_basis_max_fee_change_request_id" in cols
                ),
                "draft_basis_max_review_event_id": (
                    "draft_basis_max_review_event_id" in cols
                ),
            },
            "legacy_draft": {
                "pk": draft.pk,
                "fcr": draft.draft_basis_max_fee_change_request_id,
                "review": draft.draft_basis_max_review_event_id,
                "pay": draft.draft_basis_max_payment_id,
                "stale": True,
            },
            "financial_preservation": {
                "agreed_a1": str(a1.agreed_fee),
                "paid_a1": str(net_paid(a1)),
                "out_a1": str(outstanding_balance(a1)),
                "matches_pre": (
                    str(a1.agreed_fee) == pre["meta"]["agreed_a1"]
                    and str(net_paid(a1)) == pre["meta"]["paid_a1"]
                    and str(outstanding_balance(a1)) == pre["meta"]["out_a1"]
                ),
            },
        },
    )


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "fresh":
        cmd_fresh()
    elif cmd == "seed_pre0009":
        cmd_seed_pre0009()
    elif cmd == "upgrade":
        cmd_upgrade()
    else:
        raise SystemExit("Usage: fresh | seed_pre0009 | upgrade")
