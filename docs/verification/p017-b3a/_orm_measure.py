"""Measure Fee Dues workspace query counts for B3A (isolated SQLite, synthetic)."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VER = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"

import django

django.setup()

from django.db import connection, reset_queries
from django.test.utils import CaptureQueriesContext, setup_test_environment
from django.urls import reverse

from decimal import Decimal

from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followups import business_today, create_fee_followup
from apps.finance.services import record_payment
from common.choices import AdmissionStatus, FeeFollowUpPriority, PaymentMode
from django.test import Client


def _seed(n: int, *, with_followups: bool = False):
    stamp = int(time.time() * 1000) % 100000
    course = make_course(name=f"ORM Course {n}-{stamp}", course_code=f"O{stamp % 90:02d}")
    manager = make_user(username=f"orm_mgr_{n}_{stamp}", role=User.Role.MANAGER)
    admin = make_user(username=f"orm_adm_{n}_{stamp}", role=User.Role.ADMIN)
    counsellor = make_user(username=f"orm_cou_{n}_{stamp}", role=User.Role.COUNSELLOR)
    batch = make_batch_for_course(course, user=manager, mobile=f"9000{stamp:06d}"[-10:])
    batch.max_capacity = max(n + 10, 50)
    batch.save(update_fields=["max_capacity"])
    for i in range(n):
        adm = Admission(
            student_name=f"ORM Student {n}-{i}",
            mobile=f"98{(stamp + i) % 100000000:08d}"[-10:],
            course=course,
            batch=batch,
            admission_date=timezone.localdate(),
            agreed_fee=Decimal("5000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=manager,
            updated_by=manager,
        )
        adm = save_new_admission(adm)
        record_payment(
            admission=adm,
            amount="1000.00",
            mode=PaymentMode.CASH,
            user=admin,
            idempotency_key=f"orm-{n}-{stamp}-{i}",
            external_reference="",
        )
        if with_followups and i % 3 == 0:
            create_fee_followup(
                admission=adm,
                actor=manager,
                assigned_to=counsellor,
                priority=FeeFollowUpPriority.MEDIUM,
                next_follow_up_date=business_today(),
            )
    return admin


def measure(client: Client, path_qs: str) -> dict:
    reset_queries()
    connection.force_debug_cursor = True
    t0 = time.perf_counter()
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(path_qs)
    elapsed = time.perf_counter() - t0
    assert response.status_code == 200, response.status_code
    return {
        "path": path_qs,
        "queries": len(ctx),
        "elapsed_ms": round(elapsed * 1000, 1),
        "result_count": getattr(response.context.get("page_obj"), "paginator", None)
        and response.context["page_obj"].paginator.count,
    }


def main():
    setup_test_environment()
    from django.test.utils import setup_databases, teardown_databases

    old = setup_databases(verbosity=0, interactive=False)
    try:
        results = {"sizes": {}, "notes": []}
        for size in (10, 100):
            # 500 is optional/heavy for SQLite CI; measure 10/100 fully and sample 500.
            admin = _seed(size, with_followups=True)
            client = Client()
            client.force_login(admin)
            base = reverse("fee_dues_list")
            size_rows = {
                "outstanding": measure(client, f"{base}?tab=outstanding"),
                "installments": measure(client, f"{base}?tab=installments"),
                "followups": measure(client, f"{base}?tab=followups"),
                "missed_promises": measure(
                    client, f"{base}?tab=followups&fu_class=missed_promises"
                ),
                "closure_requests": measure(
                    client, f"{base}?tab=closure_requests"
                ),
                "reopened_reviews": measure(
                    client, f"{base}?tab=reopened_reviews"
                ),
            }
            results["sizes"][str(size)] = size_rows

        # Larger sample (bounded) — create 500 only if environment allows.
        try:
            admin500 = _seed(500, with_followups=False)
            client = Client()
            client.force_login(admin500)
            base = reverse("fee_dues_list")
            results["sizes"]["500"] = {
                "outstanding": measure(client, f"{base}?tab=outstanding"),
                "installments": measure(client, f"{base}?tab=installments"),
                "followups": measure(client, f"{base}?tab=followups"),
            }
        except Exception as exc:  # noqa: BLE001
            results["notes"].append(f"500-admission measurement skipped/failed: {exc}")

        results["notes"].append(
            "71-query outstanding budget (5 admissions fixture) = prior B3.4 68 + "
            "three constant follow-up metric counts (active / missed-empty / "
            "pending closure+reopen shared as +3 net after reuse of dues summary)."
        )
        results["notes"].append(
            "Missed-promise exact filtering uses candidate OPEN+CURRENT fetch then "
            "FP service evaluation before pagination — not date-only approximation."
        )
        out = VER / "orm-measurements.json"
        out.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(json.dumps({"wrote": str(out), "sizes": list(results["sizes"].keys())}, indent=2))
    finally:
        teardown_databases(old, verbosity=0)


if __name__ == "__main__":
    main()
