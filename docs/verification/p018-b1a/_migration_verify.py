"""P018-B1A isolated fresh + upgrade migration verification (0013 -> 0014)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
VER = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

DB = Path(tempfile.gettempdir()) / "ojas_ims_p018b1a_migrate.sqlite3"
if DB.exists():
    DB.unlink()

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.utils import timezone

from apps.accounts.models import User
from apps.admissions.models import Admission
from apps.admissions.services import save_new_admission
from apps.admissions.tests.test_admission_management import make_batch_for_course
from apps.enquiries.tests.factories import make_course
from apps.finance.models import ExpenseCategory, Payment, Receipt
from apps.finance.services import record_payment
from common.choices import AdmissionStatus, PaymentMode


def table_columns(table: str) -> set[str]:
    with connection.cursor() as cursor:
        cols = connection.introspection.get_table_description(cursor, table)
    return {c.name for c in cols}


def constraint_names() -> set[str]:
    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(cursor, "finance_expensecategory")
    return set(constraints.keys())


def main():
    assert "sqlite" in settings.DATABASES["default"]["ENGINE"]
    print("DB", settings.DATABASES["default"]["NAME"])

    # --- A. Fresh migrate ---
    call_command("migrate", verbosity=0)
    assert ExpenseCategory.objects.count() == 0
    cols = table_columns("finance_expensecategory")
    expected = {
        "id",
        "name",
        "code",
        "description",
        "is_active",
        "created_by_id",
        "updated_by_id",
        "created_at",
        "updated_at",
    }
    missing = expected - cols
    extra = cols - expected
    assert not missing, missing
    assert not extra, extra
    names = constraint_names()
    assert any("name_ci_uniq" in n for n in names), names
    assert any("code_uniq" in n for n in names), names
    assert any("active_name" in n for n in names), names
    fresh = {
        "expensecategory_count": ExpenseCategory.objects.count(),
        "columns": sorted(cols),
        "constraints_or_indexes": sorted(names),
    }
    print("FRESH_OK", fresh)

    # Reset DB for upgrade path
    connection.close()
    from django.db import connections

    connections.close_all()
    if DB.exists():
        DB.unlink()

    # --- B. Upgrade from 0013 ---
    os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
    connections.close_all()
    # Stop finance at 0013, then bring every other app to latest so models match.
    call_command("migrate", "finance", "0013", verbosity=0)
    from django.apps import apps as django_apps
    from django.db.migrations.loader import MigrationLoader

    loader = MigrationLoader(connection)
    for app_config in django_apps.get_app_configs():
        label = app_config.label
        if label == "finance":
            continue
        if label not in loader.migrated_apps:
            continue
        call_command("migrate", label, verbosity=0)

    director = User.objects.create_user(
        username="b1a_mig_dir",
        password="x",
        role=User.Role.DIRECTOR,
        email="b1amig@example.com",
    )
    course = make_course(name="B1A Mig Course")
    batch = make_batch_for_course(course, user=director, mobile="9111222333")
    adm = save_new_admission(
        Admission(
            student_name="B1A Mig Student",
            mobile="9111222444",
            course=course,
            batch=batch,
            admission_date=timezone.localdate(),
            agreed_fee=Decimal("5000.00"),
            status=AdmissionStatus.ACTIVE,
            created_by=director,
            updated_by=director,
        )
    )
    pay = record_payment(
        admission=adm,
        amount=Decimal("500.00"),
        mode=PaymentMode.CASH,
        user=director,
        idempotency_key="b1a-mig-pay-1",
        external_reference="",
    )
    admission_id = adm.pk
    payment_id = pay.pk
    payment_number = pay.payment_number
    before_tables = set(connection.introspection.table_names())
    assert "finance_expensecategory" not in before_tables

    call_command("migrate", "finance", "0014", verbosity=0)
    after_tables = set(connection.introspection.table_names())
    assert "finance_expensecategory" in after_tables
    assert ExpenseCategory.objects.count() == 0
    assert Admission.objects.filter(pk=admission_id).exists()
    assert Payment.objects.filter(pk=payment_id, payment_number=payment_number).exists()
    # Receipt may or may not exist depending on issuance gates; do not invent issuance.
    receipt_count = Receipt.objects.count()

    cols2 = table_columns("finance_expensecategory")
    assert cols2 == expected
    upgrade = {
        "admission_preserved": True,
        "payment_preserved": True,
        "payment_number": payment_number,
        "receipt_count": receipt_count,
        "seed_categories": ExpenseCategory.objects.count(),
        "columns": sorted(cols2),
        "constraints_or_indexes": sorted(constraint_names()),
    }
    print("UPGRADE_OK", upgrade)

    out = {"fresh": fresh, "upgrade": upgrade, "db": str(DB)}
    path = VER / "migration-results.json"
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("WROTE", path)

    connection.close()
    connections.close_all()
    try:
        if DB.exists():
            DB.unlink()
            print("CLEANED", DB)
    except OSError as exc:
        print("cleanup_skipped", exc)


if __name__ == "__main__":
    main()
