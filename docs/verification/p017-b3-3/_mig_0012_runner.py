"""Isolated finance migration 0012 fresh + upgrade verification (synthetic only)."""

from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
TMP = Path(os.environ.get("TEMP", str(OUT))) / "ojas_b33_mig"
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


def seed_at_0011() -> dict:
    """Seed representative records at migration 0011 (before promise tables)."""
    from apps.accounts.models import User
    from apps.admissions.models import Admission
    from apps.admissions.services import save_new_admission
    from apps.admissions.tests.test_admission_management import make_batch_for_course
    from apps.enquiries.tests.factories import make_course
    from apps.finance.fee_allocation import capture_fee_schedule_baseline_payments
    from apps.finance.fee_followups import create_fee_followup
    from apps.finance.fee_schedules import create_draft_fee_schedule
    from apps.finance.models import (
        FeeFollowUpInteraction,
        FeeInstallment,
        FeeSchedule,
        FeeScheduleReviewEvent,
        FeeFollowUpSequence,
    )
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
        username="b33_admin", password="B33MigOnly!", role=User.Role.ADMIN
    )
    director = User.objects.create_user(
        username="b33_dir", password="B33MigOnly!", role=User.Role.DIRECTOR
    )
    mgr = User.objects.create_user(
        username="b33_mgr", password="B33MigOnly!", role=User.Role.MANAGER
    )
    counsellor = User.objects.create_user(
        username="b33_cou", password="B33MigOnly!", role=User.Role.COUNSELLOR
    )
    course = make_course(name="B33 Course", course_code="B33")
    batch = make_batch_for_course(course, user=mgr, mobile="9000900699")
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

    a1 = make_adm("Posted", "9876693001", "15000.00")
    a2 = make_adm("Reversed", "9876693002", "12000.00")
    a3 = make_adm("DraftOnly", "9876693003", "10000.00")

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
            idempotency_key="b33-p1",
        )
        p2 = record_payment(
            admission=a2,
            amount=_money("2000.00"),
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key="b33-p2",
        )
        reverse_payment(payment=p2, user=director, reason="b33 seed reverse")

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
        source_event_key="FEE_CHG:b33seed:APPROVED",
        agreed_fee_before=_money("15000.00"),
        agreed_fee_after=_money("16000.00"),
        valid_paid_before=_money("5000.00"),
        valid_paid_after=_money("5000.00"),
        outstanding_before=_money("10000.00"),
        outstanding_after=_money("11000.00"),
    )

    fu = create_fee_followup(
        admission=a1,
        actor=mgr,
        assigned_to=counsellor,
        priority=FeeFollowUpPriority.MEDIUM,
        next_follow_up_date=date(2026, 12, 10),
        business_date=date(2026, 12, 4),
    )
    # Legacy interaction at schema 0011 (no idempotency_key column yet).
    # Insert via SQL so current models with 0012 fields do not break the seed.
    with connections["default"].cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO finance_feefollowupinteraction
            (follow_up_id, outcome, contact_method, remarks, promised_payment_date,
             promised_payment_amount, next_follow_up_date, recorded_by_id, recorded_at)
            VALUES (%s, %s, %s, %s, NULL, NULL, %s, %s, %s)
            """,
            [
                fu.pk,
                FeeFollowUpInteractionOutcome.CONTACTED,
                FeeFollowUpContactMethod.PHONE,
                "Legacy interaction before promise schema.",
                date(2026, 12, 10).isoformat(),
                counsellor.pk,
                timezone.now().isoformat(sep=" "),
            ],
        )
    seq = FeeFollowUpSequence.objects.get(year=2026)

    c = counts()
    c["meta"] = {
        "a1_agreed": str(a1.agreed_fee),
        "a1_paid": str(net_paid(a1)),
        "a1_outstanding": str(outstanding_balance(a1)),
        "follow_up_number": fu.follow_up_number,
        "follow_up_pk": fu.pk,
        "legacy_interaction_count": 1,
        "fup_sequence_next": int(seq.next_value),
        "draft": draft.pk,
        "active": active.pk,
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
        "migration-fresh-0012.json",
        {
            "phase": "fresh_all_migrations",
            "database": str(db),
            "finance_migrations": applied,
            "has_0012": any("0012" in n for n in applied),
            "promise_tables_present": all(
                t in tables
                for t in (
                    "finance_feefollowuppaymentpromise",
                    "finance_feefollowuppromisebaselinepayment",
                    "finance_feefollowupinteractioncorrection",
                )
            ),
            "counts": counts(),
            "no_fabricated_promises": counts()["fee_follow_up_promises"] == 0,
            "no_fabricated_baselines": counts()["fee_follow_up_promise_baselines"] == 0,
            "no_fabricated_corrections": counts()["fee_follow_up_corrections"] == 0,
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
    pre = seed_at_0011()
    write_report("migration-upgrade-pre-0012.json", {"phase": "pre_0012", "counts": pre})
    call_command(
        "migrate",
        "finance",
        "0012_fee_followup_promise_baseline_and_corrections",
        verbosity=0,
        interactive=False,
    )
    from apps.admissions.models import Admission
    from apps.finance.models import FeeFollowUp, FeeFollowUpInteraction, FeeFollowUpSequence
    from apps.finance.services import net_paid, outstanding_balance

    a1 = Admission.objects.get(student_name="Posted")
    fu = FeeFollowUp.objects.get(pk=pre["meta"]["follow_up_pk"])
    legacy = FeeFollowUpInteraction.objects.filter(follow_up=fu).first()
    seq = FeeFollowUpSequence.objects.get(year=2026)
    post = counts()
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
    )
    write_report(
        "migration-upgrade-0012.json",
        {
            "phase": "post_0012",
            "before_core": {k: pre[k] for k in core_keys},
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
            "follow_up_number_preserved": fu.follow_up_number
            == pre["meta"]["follow_up_number"],
            "legacy_interaction_preserved": bool(
                legacy
                and legacy.remarks == "Legacy interaction before promise schema."
                and legacy.idempotency_key is None
            ),
            "legacy_not_converted_to_promise": post["fee_follow_up_promises"] == 0,
            "no_fabricated_baselines": post["fee_follow_up_promise_baselines"] == 0,
            "no_fabricated_corrections": post["fee_follow_up_corrections"] == 0,
            "fup_sequence_preserved": int(seq.next_value)
            == pre["meta"]["fup_sequence_next"],
            "core_counts_preserved": all(post[k] == pre[k] for k in core_keys),
            "promise_tables_present": post["fee_follow_up_promises"] is not None,
            "neon_or_production": False,
        },
    )


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("fresh", "all"):
        cmd_fresh()
    if cmd in ("upgrade", "all"):
        cmd_upgrade()
