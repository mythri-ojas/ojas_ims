"""Isolated finance migration 0010 fresh + upgrade verification (synthetic only)."""

from __future__ import annotations

import json
import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
TMP = Path(os.environ.get("TEMP", str(OUT))) / "ojas_b31_mig"
TMP.mkdir(parents=True, exist_ok=True)

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django
from django.conf import settings

django.setup()

from django.core.management import call_command
from django.db import connections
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


def counts() -> dict:
    from apps.admissions.models import Admission
    from apps.finance.models import (
        FeeChangeRequest,
        FeeFollowUp,
        FeeFollowUpAssignmentHistory,
        FeeFollowUpClosureRequest,
        FeeFollowUpInteraction,
        FeeFollowUpReopenReview,
        FeeFollowUpSequence,
        FeeInstallment,
        FeeSchedule,
        FeeScheduleBaselinePayment,
        FeeScheduleReviewEvent,
        Payment,
        PaymentAllocation,
        Receipt,
        ReceiptSequence,
    )
    from common.choices import PaymentStatus

    payload = {
        "admissions": Admission.objects.count(),
        "payments": Payment.objects.count(),
        "posted": Payment.objects.filter(status=PaymentStatus.POSTED).count(),
        "reversed": Payment.objects.filter(status=PaymentStatus.REVERSED).count(),
        "receipts": Receipt.objects.count(),
        "receipt_sequences": ReceiptSequence.objects.count(),
        "schedules": FeeSchedule.objects.count(),
        "installments": FeeInstallment.objects.count(),
        "baselines": FeeScheduleBaselinePayment.objects.count(),
        "allocations": PaymentAllocation.objects.count(),
        "fee_changes": FeeChangeRequest.objects.count(),
        "review_events": FeeScheduleReviewEvent.objects.count(),
    }
    # Follow-up tables exist only after 0010.
    try:
        payload.update(
            {
                "fee_follow_ups": FeeFollowUp.objects.count(),
                "fee_follow_up_interactions": FeeFollowUpInteraction.objects.count(),
                "fee_follow_up_assignments": FeeFollowUpAssignmentHistory.objects.count(),
                "fee_follow_up_closure_requests": FeeFollowUpClosureRequest.objects.count(),
                "fee_follow_up_reopen_reviews": FeeFollowUpReopenReview.objects.count(),
                "fee_follow_up_sequences": FeeFollowUpSequence.objects.count(),
            }
        )
    except Exception:
        payload.update(
            {
                "fee_follow_ups": None,
                "fee_follow_up_interactions": None,
                "fee_follow_up_assignments": None,
                "fee_follow_up_closure_requests": None,
                "fee_follow_up_reopen_reviews": None,
                "fee_follow_up_sequences": None,
            }
        )
    return payload


def seed_at_0009() -> dict:
    """Seed representative finance records using project models at schema 0009."""
    from apps.accounts.models import User
    from apps.admissions.models import Admission
    from apps.admissions.services import save_new_admission
    from apps.admissions.tests.test_admission_management import make_batch_for_course
    from apps.enquiries.tests.factories import make_course
    from apps.finance.fee_allocation import capture_fee_schedule_baseline_payments
    from apps.finance.fee_schedules import create_draft_fee_schedule
    from apps.finance.models import FeeSchedule, FeeScheduleReviewEvent
    from apps.finance.services import (
        create_fee_change_request,
        net_paid,
        outstanding_balance,
        record_payment,
        reverse_payment,
    )
    from common.choices import (
        FeeScheduleReviewEventStatus,
        FeeScheduleReviewEventType,
        FeeScheduleStatus,
        PaymentMode,
    )

    admin = User.objects.create_user(
        username="b31_admin", password="B31MigOnly!", role=User.Role.ADMIN
    )
    director = User.objects.create_user(
        username="b31_dir", password="B31MigOnly!", role=User.Role.DIRECTOR
    )
    mgr = User.objects.create_user(
        username="b31_mgr", password="B31MigOnly!", role=User.Role.MANAGER
    )
    counsellor = User.objects.create_user(
        username="b31_cou", password="B31MigOnly!", role=User.Role.COUNSELLOR
    )
    course = make_course(name="B31 Course", course_code="B3")
    batch = make_batch_for_course(course, user=mgr, mobile="9000900299")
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
            status="ACTIVE",
            created_by=mgr,
            updated_by=mgr,
        )
        return save_new_admission(adm)

    a1 = make_adm("Posted", "9876681001", "15000.00")
    a2 = make_adm("Reversed", "9876681002", "12000.00")
    a3 = make_adm("DraftOnly", "9876681003", "10000.00")

    from django.test import override_settings

    with override_settings(
        RECEIPT_ISSUANCE_ENABLED=True,
        RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
        RECEIPT_EXTERNAL_REGISTER_VERIFIED=False,
        RECEIPT_VOID_INTEGRATION_READY=True,
    ):
        p1 = record_payment(
            admission=a1,
            amount=_money("5000.00"),
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key="b31-p1",
        )
        p2 = record_payment(
            admission=a2,
            amount=_money("2000.00"),
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key="b31-p2",
        )
        reverse_payment(payment=p2, user=director, reason="b31 seed reverse")

    draft = create_draft_fee_schedule(
        admission=a3,
        user=counsellor,
        installments=[
            {
                "amount": _money("5000.00"),
                "due_date": timezone.localdate() + timedelta(days=7),
            }
        ],
        expected_outstanding=_money("10000.00"),
    )
    # Synthetic ACTIVE schedule + baseline (no operational activate).
    active = FeeSchedule.objects.create(
        admission=a1,
        version=1,
        status=FeeScheduleStatus.ACTIVE,
        agreed_fee_snapshot=_money("15000.00"),
        valid_paid_baseline_snapshot=_money("5000.00"),
        outstanding_baseline_snapshot=_money("10000.00"),
        total_scheduled_amount=_money("9000.00"),
        created_by=admin,
        updated_by=admin,
        activated_at=timezone.now(),
        activated_by=admin,
        draft_basis_max_payment_id=p1.pk,
        draft_basis_max_fee_change_request_id=0,
        draft_basis_max_review_event_id=0,
    )
    from apps.finance.models import FeeInstallment

    FeeInstallment.objects.create(
        schedule=active,
        sequence=1,
        amount=_money("4000.00"),
        due_date=timezone.localdate() + timedelta(days=10),
        created_by=admin,
    )
    capture_fee_schedule_baseline_payments(
        schedule=active, user=admin, allow_unactivated_for_verification=True
    )
    create_fee_change_request(
        admission=a1,
        proposed_agreed_fee=_money("16000.00"),
        reason="pending seed",
        user=counsellor,
    )
    hist = FeeSchedule.objects.create(
        admission=a2,
        version=1,
        status=FeeScheduleStatus.SUPERSEDED,
        agreed_fee_snapshot=_money("12000.00"),
        valid_paid_baseline_snapshot=_money("0.00"),
        outstanding_baseline_snapshot=_money("12000.00"),
        total_scheduled_amount=_money("0.00"),
        created_by=admin,
        updated_by=admin,
    )
    FeeScheduleReviewEvent.objects.create(
        schedule=active,
        admission=a1,
        event_type=FeeScheduleReviewEventType.FEE_INCREASED,
        status=FeeScheduleReviewEventStatus.OPEN,
        triggered_by=admin,
        triggered_at=timezone.now(),
        reason="seed review",
        source_event_key="FEE_CHG:seed:APPROVED",
        agreed_fee_before=_money("15000.00"),
        agreed_fee_after=_money("16000.00"),
        valid_paid_before=_money("5000.00"),
        valid_paid_after=_money("5000.00"),
        outstanding_before=_money("10000.00"),
        outstanding_after=_money("11000.00"),
    )
    c = counts()
    c["meta"] = {
        "a1_agreed": str(a1.agreed_fee),
        "a1_paid": str(net_paid(a1)),
        "a1_outstanding": str(outstanding_balance(a1)),
        "draft": draft.pk,
        "active": active.pk,
        "hist": hist.pk,
        "p1": p1.pk,
    }
    return c


def cmd_fresh() -> None:
    db = TMP / "fresh.sqlite3"
    if db.exists():
        db.unlink()
    _rebind(db)
    call_command("migrate", verbosity=0, interactive=False)
    call_command("check", verbosity=0)
    applied = finance_applied()
    tables = set(connections["default"].introspection.table_names())
    write_report(
        "migration-fresh-0010.json",
        {
            "phase": "fresh_all_migrations",
            "database": str(db),
            "finance_migrations": applied,
            "has_0010": any("0010" in n for n in applied),
            "followup_tables_present": all(
                t in tables
                for t in (
                    "finance_feefollowup",
                    "finance_feefollowupinteraction",
                    "finance_feefollowupassignmenthistory",
                    "finance_feefollowupclosurerequest",
                    "finance_feefollowupreopenreview",
                    "finance_feefollowupsequence",
                )
            ),
            "counts": counts(),
            "system_check": "ok",
            "neon_or_production": False,
        },
    )


def cmd_upgrade() -> None:
    db = TMP / "upgrade.sqlite3"
    if db.exists():
        db.unlink()
    _rebind(db)
    # Migrate fully, then reverse only finance 0010 so seed runs on 0009 schema.
    call_command("migrate", verbosity=0, interactive=False)
    call_command(
        "migrate",
        "finance",
        "0009_fee_schedule_draft_basis_watermarks",
        verbosity=0,
        interactive=False,
    )
    pre = seed_at_0009()
    write_report("migration-upgrade-pre-0010.json", {"phase": "pre_0010", "counts": pre})
    call_command(
        "migrate",
        "finance",
        "0010_fee_followup_foundation",
        verbosity=0,
        interactive=False,
    )
    from apps.admissions.models import Admission
    from apps.finance.services import net_paid, outstanding_balance

    a1 = Admission.objects.get(student_name="Posted")
    post = counts()
    write_report(
        "migration-upgrade-0010.json",
        {
            "phase": "post_0010",
            "before_core": {
                k: pre[k]
                for k in (
                    "admissions",
                    "payments",
                    "posted",
                    "reversed",
                    "receipts",
                    "receipt_sequences",
                    "schedules",
                    "installments",
                    "baselines",
                    "allocations",
                    "fee_changes",
                    "review_events",
                )
            },
            "after": post,
            "financial_preservation": {
                "a1_agreed": str(a1.agreed_fee),
                "a1_paid": str(net_paid(a1)),
                "a1_outstanding": str(outstanding_balance(a1)),
                "matches_pre_meta": (
                    str(a1.agreed_fee) == pre["meta"]["a1_agreed"]
                    and str(net_paid(a1)) == pre["meta"]["a1_paid"]
                    and str(outstanding_balance(a1)) == pre["meta"]["a1_outstanding"]
                ),
            },
            "no_fabricated_followups": post["fee_follow_ups"] == 0,
            "no_fabricated_interactions": post["fee_follow_up_interactions"] == 0,
            "no_fabricated_closure_requests": post["fee_follow_up_closure_requests"] == 0,
            "no_fabricated_reopen_reviews": post["fee_follow_up_reopen_reviews"] == 0,
            "no_sequence_rows": post["fee_follow_up_sequences"] == 0,
            "core_counts_preserved": all(
                post[k] == pre[k]
                for k in (
                    "admissions",
                    "payments",
                    "posted",
                    "reversed",
                    "receipts",
                    "receipt_sequences",
                    "schedules",
                    "installments",
                    "baselines",
                    "allocations",
                    "fee_changes",
                    "review_events",
                )
            ),
            "neon_or_production": False,
        },
    )


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("fresh", "all"):
        cmd_fresh()
    if cmd in ("upgrade", "all"):
        cmd_upgrade()
    print("OK")
