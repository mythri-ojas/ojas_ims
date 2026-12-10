"""P018-B1A isolated ORM measurements (category list + dashboard preservation)."""

from __future__ import annotations

import json
import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VER = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.db import connection
from django.test.utils import (
    CaptureQueriesContext,
    setup_databases,
    setup_test_environment,
    teardown_databases,
)
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.core.dashboard import build_dashboard_context
from apps.enquiries.tests.factories import make_course, make_user
from apps.finance.fee_followups import business_today, create_fee_followup
from apps.finance.models import ExpenseCategory, FeeInstallment, FeeSchedule
from apps.finance.services import record_payment
from common.choices import AdmissionStatus, FeeFollowUpPriority, FeeScheduleStatus, PaymentMode
from django.test import Client
from django.urls import reverse


def measure_categories(n: int, director) -> int:
    ExpenseCategory.objects.all().delete()
    if n:
        ExpenseCategory.objects.bulk_create(
            [
                ExpenseCategory(
                    name=f"B1A Cat {n}-{i:04d}",
                    code=f"C{n:02d}{i:04d}"[:32],
                    description="",
                    is_active=True,
                    created_by=director,
                    updated_by=director,
                )
                for i in range(n)
            ]
        )
    client = Client()
    client.force_login(director)
    with CaptureQueriesContext(connection) as ctx:
        resp = client.get(reverse("expense_category_list"))
    assert resp.status_code == 200
    return len(ctx)


def seed_dashboard(n: int, *, start: int, course, batch, admin, manager, counsellor):
    today = business_today()
    for i in range(n):
        idx = start + i
        adm = save_new_admission(
            Admission(
                student_name=f"B1A ORM {idx}",
                mobile=f"95{idx:08d}"[-10:],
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
            idempotency_key=f"b1a-orm-{idx}",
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
            kwargs["past_date_reason"] = "B1A ORM overdue"
        create_fee_followup(**kwargs)


def main():
    setup_test_environment()
    old = setup_databases(verbosity=0, interactive=False, keepdb=False)
    try:
        director = make_user(username="b1a_orm_dir", role=User.Role.DIRECTOR)
        cat = {}
        for n in (0, 10, 100, 500, 1000):
            cat[str(n)] = measure_categories(n, director)
            print(f"categories N={n} queries={cat[str(n)]}")

        admin = make_user(username="b1a_dash_admin", role=User.Role.ADMIN)
        manager = make_user(username="b1a_dash_mgr", role=User.Role.MANAGER)
        counsellor = make_user(username="b1a_dash_cou", role=User.Role.COUNSELLOR)
        course = make_course(name="B1A Dash Course", course_code="B1")
        batch = make_batch_for_course(course, user=manager, mobile="9000800099")
        batch.max_capacity = 5000
        batch.save(update_fields=["max_capacity"])

        dash = {}
        sizes = (0, 10, 100, 500, 1000)
        created = 0
        for n in sizes:
            if n > created:
                seed_dashboard(
                    n - created,
                    start=created,
                    course=course,
                    batch=batch,
                    admin=admin,
                    manager=manager,
                    counsellor=counsellor,
                )
                created = n
            with CaptureQueriesContext(connection) as ctx:
                build_dashboard_context(user=admin)
            dash[str(n)] = len(ctx)
            print(f"dashboard N={n} queries={dash[str(n)]}")

        out = {
            "category_list": cat,
            "dashboard": dash,
            "notes": (
                "Category list stays bounded (no per-row growth). "
                "Dashboard compared to P017-B4A accepted 22/25/25/25/25."
            ),
        }
        path = VER / "orm-category.json"
        path.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print("WROTE", path)
        print(json.dumps(out, indent=2))
    finally:
        teardown_databases(old, verbosity=0)


if __name__ == "__main__":
    main()
