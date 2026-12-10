"""Isolated finance migration 0013 fresh + upgrade verification (synthetic only)."""

from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
TMP = Path(os.environ.get("TEMP", str(OUT))) / "ojas_b34_mig"
TMP.mkdir(parents=True, exist_ok=True)

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django
from django.conf import settings

django.setup()

from django.core.management import call_command
from django.db import connection, connections, transaction
from django.db.migrations.recorder import MigrationRecorder
from django.utils import timezone

SCHEMA_0013_FIELDS = {
    "finance_feefollowup": {
        "agreed_fee_at_closure",
        "valid_paid_at_closure",
        "outstanding_at_closure",
        "closure_source_event_identity",
        "closure_financial_actor_id",
        "approved_closure_request_id",
    },
    "finance_feefollowupclosurerequest": {
        "idempotency_key",
        "withdrawn_by_id",
        "withdrawn_at",
        "withdrawal_reason",
        "superseded_at",
        "supersession_source_event_identity",
    },
    "finance_feefollowuppaymentpromise": {
        "ended_by_closure_at",
        "closure_eligible_paid_snapshot",
        "closure_remaining_promise_snapshot",
        "closure_fulfillment_label",
        "closure_fulfillment_basis",
        "closure_fulfillment_on_time",
    },
    "finance_feefollowupreopenreview": {
        "resolution_type",
        "resolution_idempotency_key",
        "settlement_financial_actor_id",
        "settlement_source_event_identity",
    },
}

MIG_0012_NAME = "0012_fee_followup_promise_baseline_and_corrections"
MIG_0013_NAME = "0013_fee_followup_closure_reopen_lifecycle"
MOT_INITIAL_NEXT = 20270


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


def table_columns(table: str) -> set[str]:
    return {
        col.name
        for col in connections["default"].introspection.get_table_description(
            connection.cursor(), table
        )
    }


def schema_0013_column_check() -> dict:
    tables = set(connections["default"].introspection.table_names())
    report: dict[str, dict] = {}
    all_ok = True
    for table, expected in SCHEMA_0013_FIELDS.items():
        present = table in tables
        cols = table_columns(table) if present else set()
        missing = sorted(expected - cols) if present else sorted(expected)
        ok = present and not missing
        all_ok = all_ok and ok
        report[table] = {"present": present, "missing_columns": missing, "ok": ok}
    return {"tables": report, "all_ok": all_ok}


def sequence_snapshots() -> dict:
    from apps.finance.models import FeeFollowUpSequence, ReceiptSequence

    tables = set(connections["default"].introspection.table_names())
    mot = None
    mot_count = 0
    if "finance_receiptsequence" in tables:
        mot = ReceiptSequence.objects.filter(key="MOT").first()
        mot_count = ReceiptSequence.objects.count()
    fup_2026 = None
    fup_count = 0
    if "finance_feefollowupsequence" in tables:
        fup_2026 = FeeFollowUpSequence.objects.filter(year=2026).first()
        fup_count = FeeFollowUpSequence.objects.count()
    return {
        "mot_next_number": int(mot.next_number) if mot else None,
        "mot_row_count": mot_count,
        "fup_2026_next_value": int(fup_2026.next_value) if fup_2026 else None,
        "fup_sequence_row_count": fup_count,
    }


def counts() -> dict:
    from apps.admissions.models import Admission
    from apps.finance.models import (
        FeeChangeRequest,
        FeeFollowUp,
        FeeFollowUpAssignmentHistory,
        FeeFollowUpChangeEvent,
        FeeFollowUpClosureRequest,
        FeeFollowUpInteraction,
        FeeFollowUpInteractionCorrection,
        FeeFollowUpPaymentPromise,
        FeeFollowUpPromiseBaselinePayment,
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

    tables = set(connections["default"].introspection.table_names())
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
        "fee_follow_ups": FeeFollowUp.objects.count()
        if "finance_feefollowup" in tables
        else None,
        "fee_follow_up_interactions": FeeFollowUpInteraction.objects.count()
        if "finance_feefollowupinteraction" in tables
        else None,
        "fee_follow_up_assignments": FeeFollowUpAssignmentHistory.objects.count()
        if "finance_feefollowupassignmenthistory" in tables
        else None,
        "fee_follow_up_closure_requests": FeeFollowUpClosureRequest.objects.count()
        if "finance_feefollowupclosurerequest" in tables
        else None,
        "fee_follow_up_reopen_reviews": FeeFollowUpReopenReview.objects.count()
        if "finance_feefollowupreopenreview" in tables
        else None,
        "fee_follow_up_sequences": FeeFollowUpSequence.objects.count()
        if "finance_feefollowupsequence" in tables
        else None,
        "fee_follow_up_change_events": FeeFollowUpChangeEvent.objects.count()
        if "finance_feefollowupchangeevent" in tables
        else None,
        "fee_follow_up_promises": FeeFollowUpPaymentPromise.objects.count()
        if "finance_feefollowuppaymentpromise" in tables
        else None,
        "fee_follow_up_promise_baselines": FeeFollowUpPromiseBaselinePayment.objects.count()
        if "finance_feefollowuppromisebaselinepayment" in tables
        else None,
        "fee_follow_up_corrections": FeeFollowUpInteractionCorrection.objects.count()
        if "finance_feefollowupinteractioncorrection" in tables
        else None,
    }
    return payload


def _sql_allocate_fup_number(*, year: int) -> tuple[str, int]:
    """Allocate one FUP number via SQL (safe when ORM model is ahead of DB schema)."""
    now = timezone.now().isoformat(sep=" ")
    with connections["default"].cursor() as cursor:
        cursor.execute(
            "SELECT id, next_value FROM finance_feefollowupsequence WHERE year = %s",
            [year],
        )
        row = cursor.fetchone()
        if row is None:
            cursor.execute(
                """
                INSERT INTO finance_feefollowupsequence
                (year, next_value, created_at, updated_at)
                VALUES (%s, 2, %s, %s)
                """,
                [year, now, now],
            )
            value = 1
        else:
            value = int(row[1])
            cursor.execute(
                """
                UPDATE finance_feefollowupsequence
                SET next_value = %s, updated_at = %s
                WHERE year = %s
                """,
                [value + 1, now, year],
            )
        width = 4 if value <= 9999 else len(str(value))
        number = f"FUP-{year}-{value:0{width}d}"
    return number, value + 1


def _sql_insert_open_followup(
    *,
    admission_id: int,
    assigned_to_id: int,
    created_by_id: int,
    priority: str,
    next_follow_up_date: date,
    year: int = 2026,
) -> tuple[int, str]:
    number, _after = _sql_allocate_fup_number(year=year)
    now = timezone.now().isoformat(sep=" ")
    with connections["default"].cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO finance_feefollowup
            (follow_up_number, priority, status, next_follow_up_date, created_at, updated_at,
             closed_at, closure_type, closure_reason, admission_id, assigned_to_id,
             closed_by_id, created_by_id, updated_by_id)
            VALUES (%s, %s, 'OPEN', %s, %s, %s, NULL, '', '', %s, %s, NULL, %s, %s)
            """,
            [
                number,
                priority,
                next_follow_up_date.isoformat(),
                now,
                now,
                admission_id,
                assigned_to_id,
                created_by_id,
                created_by_id,
            ],
        )
        fu_id = cursor.lastrowid
        cursor.execute(
            """
            INSERT INTO finance_feefollowupassignmenthistory
            (assigned_at, reason, assigned_by_id, follow_up_id, new_assigned_to_id,
             previous_assigned_to_id)
            VALUES (%s, %s, %s, %s, %s, NULL)
            """,
            [now, "Initial assignment", created_by_id, fu_id, assigned_to_id],
        )
    return fu_id, number


def _sql_insert_legacy_closed_followup(
    *,
    admission_id: int,
    assigned_to_id: int,
    closed_by_id: int,
    created_by_id: int,
    year: int = 2026,
) -> tuple[int, str]:
    """Pre-0013 CLOSED row without financial snapshot columns."""
    number, _after = _sql_allocate_fup_number(year=year)
    now = timezone.now()
    closed = now.isoformat(sep=" ")
    preserved_date = date(2026, 11, 15).isoformat()
    with connections["default"].cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO finance_feefollowup
            (follow_up_number, priority, status, next_follow_up_date, created_at, updated_at,
             closed_at, closure_type, closure_reason, admission_id, assigned_to_id,
             closed_by_id, created_by_id, updated_by_id)
            VALUES (%s, 'LOW', 'CLOSED', %s, %s, %s, %s, 'MANUAL_APPROVED',
                    'Legacy manual close before CL16 snapshots.', %s, %s, %s, %s, %s)
            """,
            [
                number,
                preserved_date,
                closed,
                closed,
                closed,
                admission_id,
                assigned_to_id,
                closed_by_id,
                created_by_id,
                created_by_id,
            ],
        )
        fu_id = cursor.lastrowid
    return fu_id, number


def seed_at_0011() -> dict:
    """Seed representative records with DB at finance 0011 (ORM-safe + SQL FU)."""
    from apps.accounts.models import User
    from apps.admissions.models import Admission
    from apps.admissions.services import save_new_admission
    from apps.admissions.tests.test_admission_management import make_batch_for_course
    from apps.enquiries.tests.factories import make_course
    from apps.finance.fee_allocation import capture_fee_schedule_baseline_payments
    from apps.finance.fee_schedules import create_draft_fee_schedule
    from apps.finance.models import FeeFollowUpSequence, FeeInstallment, FeeSchedule, FeeScheduleReviewEvent
    from apps.finance.services import (
        create_fee_change_request,
        net_paid,
        outstanding_balance,
        record_payment,
        reverse_payment,
    )
    from common.choices import (
        FeeFollowUpContactMethod,
        FeeFollowUpInteractionOutcome,
        FeeFollowUpPriority,
        FeeScheduleReviewEventStatus,
        FeeScheduleReviewEventType,
        FeeScheduleStatus,
        PaymentMode,
    )
    from django.test import override_settings

    admin = User.objects.create_user(
        username="b34_admin", password="B34MigOnly!", role=User.Role.ADMIN
    )
    director = User.objects.create_user(
        username="b34_dir", password="B34MigOnly!", role=User.Role.DIRECTOR
    )
    mgr = User.objects.create_user(
        username="b34_mgr", password="B34MigOnly!", role=User.Role.MANAGER
    )
    counsellor = User.objects.create_user(
        username="b34_cou", password="B34MigOnly!", role=User.Role.COUNSELLOR
    )
    course = make_course(name="B34 Course", course_code="B34")
    batch = make_batch_for_course(course, user=mgr, mobile="9000900799")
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

    a1 = make_adm("Posted", "9876694001", "15000.00")
    a2 = make_adm("Reversed", "9876694002", "12000.00")
    a3 = make_adm("DraftOnly", "9876694003", "10000.00")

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
            idempotency_key="b34-p1",
        )
        p2 = record_payment(
            admission=a2,
            amount=_money("2000.00"),
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key="b34-p2",
        )
        reverse_payment(payment=p2, user=director, reason="b34 seed reverse")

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
    FeeScheduleReviewEvent.objects.create(
        schedule=active,
        admission=a1,
        event_type=FeeScheduleReviewEventType.FEE_INCREASED,
        status=FeeScheduleReviewEventStatus.OPEN,
        triggered_by=admin,
        triggered_at=timezone.now(),
        reason="seed review",
        source_event_key="FEE_CHG:b34seed:APPROVED",
        agreed_fee_before=_money("15000.00"),
        agreed_fee_after=_money("16000.00"),
        valid_paid_before=_money("5000.00"),
        valid_paid_after=_money("5000.00"),
        outstanding_before=_money("10000.00"),
        outstanding_after=_money("11000.00"),
    )

    fu_id, fu_number = _sql_insert_open_followup(
        admission_id=a1.pk,
        assigned_to_id=counsellor.pk,
        created_by_id=mgr.pk,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=date(2026, 12, 10),
    )
    with connections["default"].cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO finance_feefollowupinteraction
            (follow_up_id, outcome, contact_method, remarks, promised_payment_date,
             promised_payment_amount, next_follow_up_date, recorded_by_id, recorded_at)
            VALUES (%s, %s, %s, %s, NULL, NULL, %s, %s, %s)
            """,
            [
                fu_id,
                FeeFollowUpInteractionOutcome.CONTACTED,
                FeeFollowUpContactMethod.PHONE,
                "Legacy interaction before promise schema.",
                date(2026, 12, 10).isoformat(),
                counsellor.pk,
                timezone.now().isoformat(sep=" "),
            ],
        )
    seq = FeeFollowUpSequence.objects.get(year=2026)
    mot = sequence_snapshots()

    c = counts()
    c["meta"] = {
        "a1_pk": a1.pk,
        "a2_pk": a2.pk,
        "a1_agreed": str(a1.agreed_fee),
        "a1_paid": str(net_paid(a1)),
        "a1_outstanding": str(outstanding_balance(a1)),
        "follow_up_number": fu_number,
        "follow_up_pk": fu_id,
        "legacy_interaction_count": 1,
        "fup_sequence_next": int(seq.next_value),
        "mot_next_number": mot["mot_next_number"],
        "draft": draft.pk,
        "active": active.pk,
        "p1": p1.pk,
        "p2": p2.pk,
    }
    return c


def seed_at_0012(pre: dict) -> dict:
    """Seed closure/promise/review rows with DB at finance 0012 (SQL only for FU-domain writes)."""
    from apps.accounts.models import User

    mgr = User.objects.get(username="b34_mgr")
    counsellor = User.objects.get(username="b34_cou")
    director = User.objects.get(username="b34_dir")
    now = timezone.now().isoformat(sep=" ")

    legacy_fu_id, legacy_number = _sql_insert_legacy_closed_followup(
        admission_id=pre["meta"]["a2_pk"],
        assigned_to_id=counsellor.pk,
        closed_by_id=mgr.pk,
        created_by_id=mgr.pk,
    )

    open_fu_id = pre["meta"]["follow_up_pk"]
    with connections["default"].cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO finance_feefollowupinteraction
            (follow_up_id, outcome, contact_method, remarks, promised_payment_date,
             promised_payment_amount, next_follow_up_date, recorded_by_id, recorded_at,
             idempotency_key)
            VALUES (%s, 'PROMISED_TO_PAY', 'WHATSAPP', 'Synthetic promise at 0012.',
                    %s, %s, %s, %s, %s, %s)
            """,
            [
                open_fu_id,
                date(2026, 12, 20).isoformat(),
                "3000.00",
                date(2026, 12, 21).isoformat(),
                counsellor.pk,
                now,
                "b34-promise-ix",
            ],
        )
        ix_id = cursor.lastrowid
        cursor.execute(
            """
            INSERT INTO finance_feefollowuppaymentpromise
            (lifecycle_status, promised_payment_date, promised_payment_amount,
             past_promised_date_reason, replaced_at, cancellation_reason, cancelled_at,
             created_at, cancelled_by_id, created_by_id, follow_up_id, replaced_by_id,
             replaced_promise_id, source_interaction_id)
            VALUES ('CURRENT', %s, %s, '', NULL, '', NULL, %s, NULL, %s, %s, NULL, NULL, %s)
            """,
            [
                date(2026, 12, 20).isoformat(),
                "3000.00",
                now,
                counsellor.pk,
                open_fu_id,
                ix_id,
            ],
        )
        cursor.execute(
            """
            INSERT INTO finance_feefollowupclosurerequest
            (requested_at, request_reason, status, decided_at, decision_reason,
             decided_by_id, follow_up_id, requested_by_id)
            VALUES (%s, %s, 'PENDING', NULL, '', NULL, %s, %s)
            """,
            [now, "Pending closure before 0013 lifecycle columns.", open_fu_id, counsellor.pk],
        )
        cursor.execute(
            """
            INSERT INTO finance_feefollowupreopenreview
            (trigger_type, source_event_identity, triggered_at, reason,
             outstanding_before_snapshot, outstanding_after_snapshot, status,
             resolved_at, resolution_reason, admission_id, previous_closed_follow_up_id,
             replacement_follow_up_id, resolved_by_id, triggered_by_id)
            VALUES ('PAYMENT_REVERSAL', %s, %s, %s, %s, %s, 'PENDING', NULL, '',
                    %s, %s, NULL, NULL, %s)
            """,
            [
                "PAY_REV:b34-seed",
                now,
                "Synthetic reopen review before resolution_type column.",
                "10000.00",
                "12000.00",
                pre["meta"]["a2_pk"],
                legacy_fu_id,
                director.pk,
            ],
        )

    from apps.finance.models import FeeFollowUpSequence

    seq = FeeFollowUpSequence.objects.get(year=2026)
    mot = sequence_snapshots()
    c = counts()
    c["meta"] = {
        **pre["meta"],
        "legacy_closed_follow_up_pk": legacy_fu_id,
        "legacy_closed_follow_up_number": legacy_number,
        "promise_interaction_pk": ix_id,
        "fup_sequence_next": int(seq.next_value),
        "mot_next_number": mot["mot_next_number"],
        "interaction_count_open_fu": 2,
    }
    return c


def _migration_dependency_ok(applied: list[str]) -> bool:
    if MIG_0013_NAME not in applied:
        return False
    if MIG_0012_NAME not in applied:
        return False
    return applied.index(MIG_0012_NAME) < applied.index(MIG_0013_NAME)


def cmd_fresh() -> None:
    db = TMP / "fresh.sqlite3"
    if db.exists():
        db.unlink()
    _rebind(db)
    call_command("migrate", verbosity=0, interactive=False)
    call_command("check", verbosity=0)
    applied = finance_applied()
    schema = schema_0013_column_check()
    c = counts()
    mot_after = sequence_snapshots()
    checks = {
        "has_0012": MIG_0012_NAME in applied,
        "has_0013": MIG_0013_NAME in applied,
        "depends_on_0012": _migration_dependency_ok(applied),
        "schema_0013_fields": schema["all_ok"],
        "no_fabricated_closure_requests": c["fee_follow_up_closure_requests"] == 0,
        "no_fabricated_reopen_reviews": c["fee_follow_up_reopen_reviews"] == 0,
        "no_fabricated_promises": c["fee_follow_up_promises"] == 0,
        "no_fabricated_baselines": c["fee_follow_up_promise_baselines"] == 0,
        "no_fabricated_corrections": c["fee_follow_up_corrections"] == 0,
        "no_fabricated_follow_ups": c["fee_follow_ups"] == 0,
        "mot_sequence_initialized_not_consumed": mot_after["mot_row_count"] == 1
        and mot_after["mot_next_number"] == MOT_INITIAL_NEXT,
        "fup_sequence_not_created_by_migration": mot_after["fup_sequence_row_count"] == 0,
    }
    write_report(
        "migration-fresh-0013.json",
        {
            "phase": "fresh_all_migrations",
            "result": "PASS" if all(checks.values()) else "FAIL",
            "database": str(db),
            "finance_migrations": applied,
            "schema_0013": schema,
            "counts": c,
            "sequences": mot_after,
            **checks,
            "system_check": "ok",
            "neon_or_production": False,
        },
    )


def cmd_upgrade() -> None:
    db = TMP / "upgrade.sqlite3"
    if db.exists():
        db.unlink()
    _rebind(db)
    call_command("migrate", verbosity=0, interactive=False)
    call_command(
        "migrate",
        "finance",
        "0011_fee_followup_change_event",
        verbosity=0,
        interactive=False,
    )
    pre_11 = seed_at_0011()
    call_command(
        "migrate",
        "finance",
        "0012_fee_followup_promise_baseline_and_corrections",
        verbosity=0,
        interactive=False,
    )
    pre = seed_at_0012(pre_11)
    write_report(
        "migration-upgrade-pre-0013.json",
        {
            "phase": "pre_0013",
            "result": "PASS",
            "counts": pre,
            "sequences": sequence_snapshots(),
            "neon_or_production": False,
        },
    )
    call_command(
        "migrate",
        "finance",
        "0013_fee_followup_closure_reopen_lifecycle",
        verbosity=0,
        interactive=False,
    )
    from apps.admissions.models import Admission
    from apps.finance.models import (
        FeeFollowUp,
        FeeFollowUpClosureRequest,
        FeeFollowUpInteraction,
        FeeFollowUpPaymentPromise,
        FeeFollowUpReopenReview,
        FeeFollowUpSequence,
    )
    from apps.finance.services import net_paid, outstanding_balance

    a1 = Admission.objects.get(pk=pre["meta"]["a1_pk"])
    fu_open = FeeFollowUp.objects.get(pk=pre["meta"]["follow_up_pk"])
    fu_legacy = FeeFollowUp.objects.get(pk=pre["meta"]["legacy_closed_follow_up_pk"])
    legacy_ix = FeeFollowUpInteraction.objects.filter(follow_up=fu_open).order_by("id").first()
    promise = FeeFollowUpPaymentPromise.objects.get(follow_up=fu_open)
    pending_closure = FeeFollowUpClosureRequest.objects.filter(follow_up=fu_open).first()
    pending_review = FeeFollowUpReopenReview.objects.get(source_event_identity="PAY_REV:b34-seed")
    seq = FeeFollowUpSequence.objects.get(year=2026)
    mot = sequence_snapshots()
    post = counts()
    applied = finance_applied()
    core_keys = (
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
        "fee_follow_ups",
        "fee_follow_up_interactions",
        "fee_follow_up_assignments",
        "fee_follow_up_closure_requests",
        "fee_follow_up_reopen_reviews",
        "fee_follow_up_sequences",
        "fee_follow_up_change_events",
        "fee_follow_up_promises",
        "fee_follow_up_promise_baselines",
        "fee_follow_up_corrections",
    )
    checks = {
        "depends_on_0012": _migration_dependency_ok(applied),
        "schema_0013_fields": schema_0013_column_check()["all_ok"],
        "financial_preservation_matches_pre_meta": (
            str(a1.agreed_fee) == pre["meta"]["a1_agreed"]
            and str(net_paid(a1)) == pre["meta"]["a1_paid"]
            and str(outstanding_balance(a1)) == pre["meta"]["a1_outstanding"]
        ),
        "follow_up_number_preserved": fu_open.follow_up_number == pre["meta"]["follow_up_number"],
        "legacy_interaction_preserved": bool(
            legacy_ix
            and legacy_ix.remarks == "Legacy interaction before promise schema."
            and legacy_ix.idempotency_key is None
        ),
        "interaction_count_preserved": post["fee_follow_up_interactions"]
        == pre["fee_follow_up_interactions"],
        "promise_count_preserved": post["fee_follow_up_promises"] == pre["fee_follow_up_promises"],
        "closure_request_count_preserved": post["fee_follow_up_closure_requests"]
        == pre["fee_follow_up_closure_requests"],
        "reopen_review_count_preserved": post["fee_follow_up_reopen_reviews"]
        == pre["fee_follow_up_reopen_reviews"],
        "no_migration_fabricated_promises": post["fee_follow_up_promises"]
        == pre["fee_follow_up_promises"]
        and post["fee_follow_up_promises"] == 1,
        "no_migration_fabricated_closure_requests": post["fee_follow_up_closure_requests"]
        == pre["fee_follow_up_closure_requests"],
        "no_migration_fabricated_reopen_reviews": post["fee_follow_up_reopen_reviews"]
        == pre["fee_follow_up_reopen_reviews"],
        "no_migration_fabricated_baselines": post["fee_follow_up_promise_baselines"] == 0,
        "legacy_closed_without_snapshots_valid": (
            fu_legacy.status == "CLOSED"
            and fu_legacy.agreed_fee_at_closure is None
            and fu_legacy.valid_paid_at_closure is None
            and fu_legacy.outstanding_at_closure is None
            and fu_legacy.approved_closure_request_id is None
        ),
        "legacy_closed_constraint_clean": True,
        "promise_not_auto_ended_by_migration": (
            promise.lifecycle_status == "CURRENT" and promise.ended_by_closure_at is None
        ),
        "pending_closure_survives_with_new_columns": pending_closure is not None
        and pending_closure.status == "PENDING"
        and pending_closure.idempotency_key is None,
        "pending_review_resolution_type_blank": pending_review.resolution_type == "",
        "fup_sequence_preserved": int(seq.next_value) == pre["meta"]["fup_sequence_next"],
        "mot_sequence_preserved": mot["mot_next_number"] == pre["meta"]["mot_next_number"],
        "core_counts_preserved": all(post[k] == pre[k] for k in core_keys),
    }
    try:
        fu_legacy.full_clean()
        fu_open.full_clean()
        pending_closure.full_clean()
        pending_review.full_clean()
        promise.full_clean()
    except Exception:
        checks["legacy_closed_constraint_clean"] = False

    write_report(
        "migration-upgrade-0013.json",
        {
            "phase": "post_0013",
            "result": "PASS" if all(checks.values()) else "FAIL",
            "finance_migrations": applied,
            "before_core": {k: pre[k] for k in core_keys},
            "after": post,
            "sequences": mot,
            **checks,
            "neon_or_production": False,
        },
    )


def cleanup_tmp() -> None:
    for path in TMP.glob("*.sqlite3"):
        try:
            connections.close_all()
            path.unlink(missing_ok=True)
        except OSError:
            pass


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    try:
        if cmd in ("fresh", "all"):
            cmd_fresh()
        if cmd in ("upgrade", "all"):
            cmd_upgrade()
    finally:
        cleanup_tmp()