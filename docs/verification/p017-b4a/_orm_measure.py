"""Before/after style dashboard ORM measurements for P017-B4A (post-optimization)."""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VER = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")

import django

django.setup()

from django.db import connection
from django.test.utils import (
    CaptureQueriesContext,
    setup_databases,
    setup_test_environment,
    teardown_databases,
)
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.core.dashboard import build_dashboard_context
from apps.core.dashboard_fee_dues import build_fee_dues_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_dues import pending_fee_base_queryset
from apps.finance.fee_followups import business_today, create_fee_followup
from apps.finance.fee_installments import aggregate_portfolio_due_summary
from apps.finance.models import FeeInstallment, FeeSchedule
from apps.finance.services import record_payment
from common.choices import AdmissionStatus, FeeFollowUpPriority, FeeScheduleStatus, PaymentMode


def seed_batch(n: int, *, start: int, course, batch, admin, manager, counsellor):
    today = business_today()
    for i in range(n):
        idx = start + i
        adm = save_new_admission(
            Admission(
                student_name=f"B4A ORM {idx}",
                mobile=f"96{idx:08d}"[-10:],
                course=course,
                batch=batch,
                admission_date=timezone.localdate(),
                agreed_fee=Decimal("8000.00"),
                status=AdmissionStatus.ACTIVE,
                created_by=manager,
                updated_by=manager,
            )
        )
        record_payment(
            admission=adm,
            amount=Decimal("1000.00"),
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key=f"b4a-orm-{idx}",
            external_reference="",
        )
        if idx % 2 == 0:
            sched = FeeSchedule.objects.create(
                admission=adm,
                version=1,
                status=FeeScheduleStatus.ACTIVE,
                agreed_fee_snapshot=Decimal("8000.00"),
                valid_paid_baseline_snapshot=Decimal("1000.00"),
                outstanding_baseline_snapshot=Decimal("7000.00"),
                total_scheduled_amount=Decimal("5000.00"),
                review_required=(idx % 10 == 0),
                created_by=admin,
                updated_by=admin,
                activated_at=timezone.now(),
                activated_by=admin,
            )
            FeeInstallment.objects.create(
                schedule=sched,
                sequence=1,
                amount=Decimal("2000.00"),
                due_date=today - timedelta(days=2),
                created_by=admin,
            )
            FeeInstallment.objects.create(
                schedule=sched,
                sequence=2,
                amount=Decimal("3000.00"),
                due_date=today + timedelta(days=7),
                created_by=admin,
            )
        next_date = today - timedelta(days=(idx % 3))
        kwargs = dict(
            admission=adm,
            actor=manager,
            assigned_to=counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=next_date,
        )
        if next_date < today:
            kwargs["past_date_reason"] = "B4A ORM overdue"
        create_fee_followup(**kwargs)


def measure(label: str, user, size: int) -> dict:
    with CaptureQueriesContext(connection) as captured:
        started = time.perf_counter()
        ctx = build_dashboard_context(user=user)
        elapsed_dash = time.perf_counter() - started
    with CaptureQueriesContext(connection) as port_cap:
        started = time.perf_counter()
        dues = aggregate_portfolio_due_summary(pending_fee_base_queryset())
        elapsed_port = time.perf_counter() - started
    with CaptureQueriesContext(connection) as fee_cap:
        started = time.perf_counter()
        fee = build_fee_dues_dashboard_context(user)
        elapsed_fee = time.perf_counter() - started
    return {
        "label": label,
        "dataset_size": size,
        "engine": "sqlite",
        "dashboard_query_count": len(captured),
        "dashboard_budget": ctx["dashboard_query_budget"],
        "dashboard_duration_ms": round(elapsed_dash * 1000, 2),
        "portfolio_query_count": len(port_cap),
        "portfolio_duration_ms": round(elapsed_port * 1000, 2),
        "fee_dues_assembler_query_count": len(fee_cap),
        "fee_dues_assembler_duration_ms": round(elapsed_fee * 1000, 2),
        "total_outstanding": str(dues.total_actual_outstanding),
        "dues_follow_ups": next(
            k["value"] for k in ctx["kpis"] if k["key"] == "dues_follow_ups"
        ),
        "distribution_reconciles": bool(
            fee["fee_dues_distribution"] and fee["fee_dues_distribution"]["reconciles"]
        ),
    }


def main():
    setup_test_environment()
    old = setup_databases(verbosity=0, interactive=False, keepdb=False)
    try:
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=False,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
            TIME_ZONE="Asia/Kolkata",
        ):
            admin = make_user(username="b4a_orm_admin", role=User.Role.ADMIN)
            manager = make_user(username="b4a_orm_mgr", role=User.Role.MANAGER)
            counsellor = make_user(username="b4a_orm_cou", role=User.Role.COUNSELLOR)
            course = make_course(name="B4A ORM", course_code="O4")
            batch = make_batch_for_course(course, user=manager, mobile="9000800399")
            batch.max_capacity = 5000
            batch.save(update_fields=["max_capacity"])

            rows = [measure("n_0", admin, 0)]
            cumulative = 0
            for size in (10, 100, 500, 1000):
                seed_batch(
                    size - cumulative,
                    start=cumulative,
                    course=course,
                    batch=batch,
                    admin=admin,
                    manager=manager,
                    counsellor=counsellor,
                )
                cumulative = size
                rows.append(measure(f"n_{size}", admin, size))

            out = {
                "phase": "after_optimization",
                "note": (
                    "Eliminated build_reconciliation_summary N+1 from due breakdown; "
                    "bulk-prefetched review-required remainder. Growth should be "
                    "near-constant batch queries, not ~5/admission."
                ),
                "prior_b4_report": {
                    "n_0": 22,
                    "n_10": 73,
                    "n_100": 523,
                    "n_500": 2523,
                },
                "measurements": rows,
            }
            path = VER / "orm-measurements-after.json"
            path.write_text(json.dumps(out, indent=2), encoding="utf-8")
            print(json.dumps(out, indent=2))
    finally:
        teardown_databases(old, verbosity=0)


if __name__ == "__main__":
    main()
