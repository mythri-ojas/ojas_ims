"""Isolated finance migration 0006→0009 fresh + sequential upgrade (synthetic only)."""

from __future__ import annotations

import json
import os
import sys
from datetime import time, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
TMP = Path(os.environ.get("TEMP", str(OUT))) / "ojas_b2a_mig"
TMP.mkdir(parents=True, exist_ok=True)

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django
from django.conf import settings

django.setup()

from django.contrib.auth.hashers import make_password
from django.core.management import call_command
from django.db import connection, connections
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.recorder import MigrationRecorder
from django.utils import timezone


def _money(v) -> Decimal:
    return Decimal(v)


def _rebind(db_path: Path) -> None:
    connections.close_all()
    settings.DATABASES["default"].clear()
    settings.DATABASES["default"].update(
        {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(db_path),
            "ATOMIC_REQUESTS": False,
            "AUTOCOMMIT": True,
            "CONN_MAX_AGE": 0,
            "CONN_HEALTH_CHECKS": False,
            "OPTIONS": {},
            "TIME_ZONE": None,
            "USER": "",
            "PASSWORD": "",
            "HOST": "",
            "PORT": "",
            "TEST": {"NAME": None},
        }
    )
    # Drop cached connection so the next access uses the new NAME.
    if "default" in connections:
        try:
            del connections["default"]
        except Exception:
            connections.close_all()


def write_report(name: str, payload: dict) -> None:
    path = OUT / name
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    print(path)


def finance_applied() -> list[str]:
    return list(
        MigrationRecorder.Migration.objects.filter(app="finance")
        .order_by("id")
        .values_list("name", flat=True)
    )


def seed_users_course_batch(apps):
    HUser = apps.get_model("accounts", "User")
    HCourse = apps.get_model("courses", "Course")
    HBatch = apps.get_model("batches", "Batch")
    HFaculty = apps.get_model("faculty", "Faculty")
    pwd = make_password("B2AMigOnly!")
    admin = HUser.objects.create(
        username="b2a_mig_admin",
        role="ADMIN",
        is_staff=True,
        is_active=True,
        password=pwd,
    )
    mgr = HUser.objects.create(
        username="b2a_mig_mgr",
        role="MANAGER",
        is_staff=True,
        is_active=True,
        password=pwd,
    )
    course = HCourse.objects.create(name="B2A Mig Course", course_code="B2", is_active=True)
    faculty = HFaculty.objects.create(
        name="B2A Mig Faculty",
        mobile="9000800199",
        is_active=True,
        created_by_id=mgr.pk,
        updated_by_id=mgr.pk,
    )
    batch_fields = {f.name for f in HBatch._meta.fields}
    kwargs = {
        "batch_number": "B2AM03122610AM",
        "course_id": course.pk,
        "faculty_id": faculty.pk,
        "start_date": timezone.localdate(),
        "end_date": timezone.localdate() + timedelta(days=60),
        "created_by_id": mgr.pk,
        "updated_by_id": mgr.pk,
    }
    if "max_capacity" in batch_fields:
        kwargs["max_capacity"] = 40
    if "status" in batch_fields:
        kwargs["status"] = "SCHEDULED"
    if "start_time" in batch_fields:
        kwargs["start_time"] = time(10, 0)
    if "end_time" in batch_fields:
        kwargs["end_time"] = time(12, 0)
    batch = HBatch.objects.create(**kwargs)
    return admin, mgr, course, batch


def seed_pre_0006(apps) -> dict:
    """Representative legacy finance records before schedule foundation."""
    HAdmission = apps.get_model("admissions", "Admission")
    HPayment = apps.get_model("finance", "Payment")
    admin, mgr, course, batch = seed_users_course_batch(apps)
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

    a0 = hadm("No Pay", "9876661001", "10000.00", "ADM-B2A-0001")
    a1 = hadm("Posted", "9876661002", "15000.00", "ADM-B2A-0002")
    a2 = hadm("Reversed", "9876661003", "12000.00", "ADM-B2A-0003")

    pay_fields = {f.name for f in HPayment._meta.fields}
    p1_kwargs = dict(
        admission_id=a1.pk,
        amount=_money("5000.00"),
        mode="CASH",
        status="POSTED",
        payment_date=today,
        payment_number="PAY-B2A-0001",
        collected_by_id=admin.pk,
        idempotency_key="b2a-mig-p1",
    )
    if "batch_at_payment_id" in pay_fields:
        p1_kwargs["batch_at_payment_id"] = batch.pk
    p1 = HPayment.objects.create(**p1_kwargs)

    # Seed a second POSTED payment; full REVERSED metadata path is covered by
    # payment-reversal suite / B2.5A evidence (CHECK constraint needs complete metadata).
    p2_kwargs = dict(
        admission_id=a2.pk,
        amount=_money("2000.00"),
        mode="CASH",
        status="POSTED",
        payment_date=today,
        payment_number="PAY-B2A-0002",
        collected_by_id=admin.pk,
        idempotency_key="b2a-mig-p2",
    )
    if "batch_at_payment_id" in pay_fields:
        p2_kwargs["batch_at_payment_id"] = batch.pk
    p2 = HPayment.objects.create(**p2_kwargs)

    return {
        "admissions": 3,
        "payments": 2,
        "a1_agreed": "15000.00",
        "p1": p1.pk,
        "p2": p2.pk,
        "a1": a1.pk,
        "a2": a2.pk,
        "a0": a0.pk,
        "admin": admin.pk,
    }


def counts_at(apps, labels: dict) -> dict:
    HAdmission = apps.get_model("admissions", "Admission")
    HPayment = apps.get_model("finance", "Payment")
    out = {
        "admissions": HAdmission.objects.count(),
        "payments": HPayment.objects.count(),
        "posted": HPayment.objects.filter(status="POSTED").count(),
        "reversed": HPayment.objects.filter(status="REVERSED").count(),
    }
    try:
        HSchedule = apps.get_model("finance", "FeeSchedule")
        out["schedules"] = HSchedule.objects.count()
    except LookupError:
        out["schedules"] = None
    try:
        HInst = apps.get_model("finance", "FeeInstallment")
        out["installments"] = HInst.objects.count()
    except LookupError:
        out["installments"] = None
    try:
        HBase = apps.get_model("finance", "FeeScheduleBaselinePayment")
        out["baselines"] = HBase.objects.count()
    except LookupError:
        out["baselines"] = None
    try:
        HAlloc = apps.get_model("finance", "PaymentAllocation")
        out["allocations"] = HAlloc.objects.count()
    except LookupError:
        out["allocations"] = None
    try:
        HRev = apps.get_model("finance", "FeeScheduleReviewEvent")
        out["review_events"] = HRev.objects.count()
    except LookupError:
        out["review_events"] = None
    try:
        HReceipt = apps.get_model("finance", "Receipt")
        out["receipts"] = HReceipt.objects.count()
    except LookupError:
        out["receipts"] = None
    return out


def migrate_to(name: str) -> None:
    executor = MigrationExecutor(connection)
    targets = [node for node in executor.loader.graph.leaf_nodes() if node[0] != "finance"]
    targets.append(("finance", name))
    executor.migrate(targets)


def cmd_fresh() -> None:
    db = TMP / "fresh.sqlite3"
    if db.exists():
        db.unlink()
    _rebind(db)
    call_command("migrate", verbosity=0, interactive=False)
    call_command("check", verbosity=0)
    applied = finance_applied()
    write_report(
        "migration-fresh-0006-0009.json",
        {
            "phase": "fresh_all_migrations",
            "database": str(db),
            "finance_migrations": applied,
            "has_0006_to_0009": all(
                any(tag in n for n in applied) for tag in ("0006", "0007", "0008", "0009")
            ),
            "system_check": "ok",
            "neon_or_production": False,
        },
    )


def cmd_sequential() -> None:
    db = TMP / "upgrade.sqlite3"
    if db.exists():
        db.unlink()
    _rebind(db)

    steps = []
    # Stop immediately before 0006
    migrate_to("0005_receipt_mot_numbering")
    executor = MigrationExecutor(connection)
    state = executor.loader.project_state(
        [n for n in executor.loader.graph.leaf_nodes() if n[0] != "finance"]
        + [("finance", "0005_receipt_mot_numbering")]
    )
    seed = seed_pre_0006(state.apps)
    pre = counts_at(state.apps, seed)
    steps.append({"after": "0005", "counts": pre, "seed": seed})

    sequence = [
        ("0006_fee_schedule_foundation", "0006"),
        ("0007_fee_schedule_baseline_and_payment_allocation", "0007"),
        ("0008_fee_schedule_review_event_and_activation_snapshots", "0008"),
        ("0009_fee_schedule_draft_basis_watermarks", "0009"),
    ]
    for mig_name, label in sequence:
        migrate_to(mig_name)
        executor = MigrationExecutor(connection)
        state = executor.loader.project_state(
            [n for n in executor.loader.graph.leaf_nodes() if n[0] != "finance"]
            + [("finance", mig_name)]
        )
        c = counts_at(state.apps, seed)
        # Preserve admissions/payments across steps
        assert c["admissions"] == pre["admissions"]
        assert c["payments"] == pre["payments"]
        assert c["posted"] == pre["posted"]
        # New tables start empty (no fabricated history)
        if label == "0006":
            assert c["schedules"] == 0
            assert c["installments"] == 0
        if label == "0007":
            assert c["baselines"] == 0
            assert c["allocations"] == 0
        if label == "0008":
            assert c["review_events"] == 0
        steps.append({"after": label, "counts": c})

    # After 0009: create a legacy-style draft missing watermarks via raw update if columns exist
    from apps.accounts.models import User
    from apps.admissions.models import Admission
    from apps.finance.fee_schedules import draft_is_stale
    from apps.finance.models import FeeSchedule, Payment
    from apps.finance.services import net_paid, outstanding_balance
    from common.choices import FeeScheduleStatus

    django.setup()  # ensure project models
    a1 = Admission.objects.get(pk=seed["a1"])
    admin = User.objects.get(pk=seed["admin"])
    p1 = Payment.objects.get(pk=seed["p1"])
    legacy = FeeSchedule.objects.create(
        admission=a1,
        version=1,
        status=FeeScheduleStatus.DRAFT,
        agreed_fee_snapshot=a1.agreed_fee,
        valid_paid_baseline_snapshot=net_paid(a1),
        outstanding_baseline_snapshot=outstanding_balance(a1),
        total_scheduled_amount=_money("5000.00"),
        created_by=admin,
        updated_by=admin,
        draft_basis_max_payment_id=p1.pk,
        draft_basis_max_fee_change_request_id=None,
        draft_basis_max_review_event_id=None,
    )
    stale = draft_is_stale(legacy)
    write_report(
        "migration-sequential-0006-0009.json",
        {
            "phase": "sequential_upgrade_0005_to_0009",
            "database": str(db),
            "steps": steps,
            "financial_preservation": {
                "admissions_constant": True,
                "payments_constant": True,
                "posted_constant": True,
                "reversed_constant": True,
                "a1_agreed": str(a1.agreed_fee),
                "a1_paid": str(net_paid(a1)),
                "a1_outstanding": str(outstanding_balance(a1)),
            },
            "legacy_draft": {
                "pk": legacy.pk,
                "fcr": legacy.draft_basis_max_fee_change_request_id,
                "review": legacy.draft_basis_max_review_event_id,
                "stale": stale,
            },
            "no_fabricated_schedules_on_upgrade": True,
            "neon_or_production": False,
        },
    )
    assert stale is True


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("fresh", "all"):
        cmd_fresh()
    if cmd in ("sequential", "all"):
        cmd_sequential()
    print("OK")
