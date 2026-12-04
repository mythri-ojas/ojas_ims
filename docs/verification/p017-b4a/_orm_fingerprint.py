"""Capture SQL fingerprints for dashboard Fee Dues aggregation (P017-B4A)."""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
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
from django.test.utils import CaptureQueriesContext, setup_databases, setup_test_environment, teardown_databases
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followups import business_today, create_fee_followup
from apps.finance.models import FeeInstallment, FeeSchedule
from apps.finance.services import record_payment
from common.choices import AdmissionStatus, FeeFollowUpPriority, FeeScheduleStatus, PaymentMode


def _norm(sql: str) -> str:
    s = re.sub(r"\s+", " ", sql).strip()
    s = re.sub(r"\d+", "N", s)
    s = re.sub(r"'[^']*'", "'?'", s)
    return s[:220]


def seed(n: int):
    admin = make_user(username="fp_admin", role=User.Role.ADMIN)
    manager = make_user(username="fp_mgr", role=User.Role.MANAGER)
    counsellor = make_user(username="fp_cou", role=User.Role.COUNSELLOR)
    course = make_course(name="FP Course", course_code="FP")
    batch = make_batch_for_course(course, user=manager, mobile="9000800299")
    batch.max_capacity = 2000
    batch.save(update_fields=["max_capacity"])
    today = business_today()
    for i in range(n):
        adm = save_new_admission(
            Admission(
                student_name=f"FP {i}",
                mobile=f"97{i:08d}"[-10:],
                course=course,
                batch=batch,
                admission_date=timezone.localdate(),
                agreed_fee=Decimal("5000.00"),
                status=AdmissionStatus.ACTIVE,
                created_by=manager,
                updated_by=manager,
            )
        )
        record_payment(
            admission=adm,
            amount=Decimal("500.00"),
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key=f"fp-{i}",
            external_reference="",
        )
        if i % 2 == 0:
            sched = FeeSchedule.objects.create(
                admission=adm,
                version=1,
                status=FeeScheduleStatus.ACTIVE,
                agreed_fee_snapshot=Decimal("5000.00"),
                valid_paid_baseline_snapshot=Decimal("500.00"),
                outstanding_baseline_snapshot=Decimal("4500.00"),
                total_scheduled_amount=Decimal("3000.00"),
                review_required=(i % 10 == 0),
                created_by=admin,
                updated_by=admin,
                activated_at=timezone.now(),
                activated_by=admin,
            )
            FeeInstallment.objects.create(
                schedule=sched,
                sequence=1,
                amount=Decimal("1000.00"),
                due_date=today - timedelta(days=3),
                created_by=admin,
            )
            FeeInstallment.objects.create(
                schedule=sched,
                sequence=2,
                amount=Decimal("2000.00"),
                due_date=today + timedelta(days=5),
                created_by=admin,
            )
        next_date = today - timedelta(days=(i % 3))
        kwargs = dict(
            admission=adm,
            actor=manager,
            assigned_to=counsellor,
            priority=FeeFollowUpPriority.MEDIUM,
            next_follow_up_date=next_date,
        )
        if next_date < today:
            kwargs["past_date_reason"] = "fingerprint overdue"
        create_fee_followup(**kwargs)
    return admin


def main():
    setup_test_environment()
    old = setup_databases(verbosity=0, interactive=False, keepdb=False)
    try:
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=False,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
            TIME_ZONE="Asia/Kolkata",
        ):
            admin = seed(20)
            with CaptureQueriesContext(connection) as captured:
                build_dashboard_context(user=admin)
            counts = Counter(_norm(q["sql"]) for q in captured)
            top = counts.most_common(25)
            out = {
                "n": 20,
                "total_queries": len(captured),
                "unique_fingerprints": len(counts),
                "top_fingerprints": [
                    {"count": c, "sql": s} for s, c in top
                ],
            }
            path = VER / "orm-fingerprints-before.json"
            path.write_text(json.dumps(out, indent=2), encoding="utf-8")
            print(json.dumps({"wrote": str(path), "total": out["total_queries"], "top5": out["top_fingerprints"][:5]}, indent=2))
    finally:
        teardown_databases(old, verbosity=0)


if __name__ == "__main__":
    main()
