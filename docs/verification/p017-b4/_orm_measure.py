"""Measure Operations Dashboard query counts for P017-B4 (synthetic, isolated)."""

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
from django.test.utils import CaptureQueriesContext, setup_test_environment
from django.test import override_settings

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followups import business_today, create_fee_followup
from apps.finance.services import record_payment
from common.choices import AdmissionStatus, FeeFollowUpPriority, PaymentMode
from django.utils import timezone


def _seed(n: int, *, course, batch, admin, manager, counsellor, start_index=0):
    today = business_today()
    for i in range(n):
        idx = start_index + i
        admission = Admission(
            student_name=f"ORM {idx}",
            mobile=f"98{idx:08d}"[-10:],
            course=course,
            batch=batch,
            admission_date=timezone.localdate(),
            agreed_fee=Decimal("5000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=manager,
            updated_by=manager,
        )
        adm = save_new_admission(admission)
        record_payment(
            admission=adm,
            amount=Decimal("500.00"),
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key=f"orm-b4-{idx}",
            external_reference="",
        )
        next_date = today - timedelta(days=(idx % 3))
        kwargs = {
            "admission": adm,
            "actor": manager,
            "assigned_to": counsellor,
            "priority": FeeFollowUpPriority.MEDIUM,
            "next_follow_up_date": next_date,
        }
        if next_date < today:
            kwargs["past_date_reason"] = "ORM overdue seed"
        create_fee_followup(**kwargs)


def measure(label: str, user, size: int) -> dict:
    with CaptureQueriesContext(connection) as captured:
        started = time.perf_counter()
        ctx = build_dashboard_context(user=user)
        elapsed = time.perf_counter() - started
    return {
        "label": label,
        "dataset_size": size,
        "query_count": len(captured),
        "budget": ctx["dashboard_query_budget"],
        "duration_ms": round(elapsed * 1000, 2),
        "fee_dues_overview": ctx["fee_dues_overview_available"],
        "fee_dues_followups": ctx["fee_dues_followup_centre_available"],
        "dues_follow_ups_value": next(
            k["value"] for k in ctx["kpis"] if k["key"] == "dues_follow_ups"
        ),
    }


def main():
    setup_test_environment()
    from django.test.utils import setup_databases, teardown_databases

    old = setup_databases(verbosity=0, interactive=False, keepdb=False)
    try:
        with override_settings(
            RECEIPT_ISSUANCE_ENABLED=False,
            RECEIPT_SYNTHETIC_ISSUANCE_ALLOWED=True,
            TIME_ZONE="Asia/Kolkata",
        ):
            admin = make_user(username="orm_admin", role=User.Role.ADMIN)
            manager = make_user(username="orm_mgr", role=User.Role.MANAGER)
            counsellor = make_user(username="orm_cou", role=User.Role.COUNSELLOR)
            course = make_course(name="ORM B4", course_code="OR")
            batch = make_batch_for_course(
                course, user=manager, mobile="9000800199"
            )
            batch.max_capacity = 1000
            batch.save(update_fields=["max_capacity"])

            baseline = measure("baseline_empty", admin, 0)
            rows = [baseline]
            cumulative = 0
            for size in (10, 100, 500):
                add = size - cumulative
                _seed(
                    add,
                    course=course,
                    batch=batch,
                    admin=admin,
                    manager=manager,
                    counsellor=counsellor,
                    start_index=cumulative,
                )
                cumulative = size
                rows.append(measure(f"n_{size}", admin, size))

            out = {
                "note": (
                    "Sizes are cumulative in-process. Portfolio due aggregation "
                    "dominates growth; follow-up date counts use one aggregate."
                ),
                "measurements": rows,
            }
            path = VER / "orm-measurements.json"
            path.write_text(json.dumps(out, indent=2), encoding="utf-8")
            print(json.dumps(out, indent=2))
    finally:
        teardown_databases(old, verbosity=0)


if __name__ == "__main__":
    main()
