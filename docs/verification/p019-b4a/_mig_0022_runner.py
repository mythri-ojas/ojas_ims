"""Isolated finance 0022 fresh + upgrade verification (synthetic SQLite only)."""

from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
TMP = Path(os.environ.get("TEMP", str(OUT))) / "ojas_p019_b4a_mig"
TMP.mkdir(parents=True, exist_ok=True)

os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"

import django
from django.conf import settings

django.setup()

from django.core.management import call_command
from django.db import connections
from django.db.migrations.recorder import MigrationRecorder

MIG_0021 = "0021_faculty_compensation_entitlement_approval"
MIG_0022 = "0022_faculty_compensation_payout_foundation"


def _rebind(db_path: Path) -> None:
    connections.close_all()
    settings.DATABASES["default"] = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(db_path),
        "ATOMIC_REQUESTS": False,
        "AUTOCOMMIT": True,
        "OPTIONS": {},
        "TIME_ZONE": None,
        "CONN_HEALTH_CHECKS": False,
        "CONN_MAX_AGE": 0,
        "USER": "",
        "PASSWORD": "",
        "HOST": "",
        "PORT": "",
        "TEST": {"NAME": None},
    }
    if "default" in connections:
        del connections["default"]


def _tables() -> set[str]:
    with connections["default"].cursor() as c:
        c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        return {r[0] for r in c.fetchall()}


def _has_migration(name: str) -> bool:
    return MigrationRecorder.Migration.objects.filter(
        app="finance", name=name
    ).exists()


def fresh_migrate() -> dict:
    path = TMP / "fresh_0022.sqlite3"
    if path.exists():
        path.unlink()
    _rebind(path)
    call_command("migrate", verbosity=0, interactive=False)
    tables = _tables()
    required = {
        "finance_facultycompensationpayout",
        "finance_facultycompensationpayoutsequence",
        "finance_facultycompensationentitlement",
        "finance_facultycompensationagreement",
        "finance_expense",
        "finance_expensepayment",
        "finance_payment",
    }
    missing = sorted(required - tables)
    return {
        "mode": "fresh",
        "db": str(path),
        "has_0022": _has_migration(MIG_0022),
        "finance_tip": list(
            MigrationRecorder.Migration.objects.filter(app="finance")
            .order_by("id")
            .values_list("name", flat=True)
        )[-1],
        "missing_tables": missing,
        "ok": _has_migration(MIG_0022) and not missing,
    }


def upgrade_from_0021() -> dict:
    path = TMP / "upgrade_0021_to_0022.sqlite3"
    if path.exists():
        path.unlink()
    _rebind(path)
    # Stop finance at 0021; Django migrates dependencies as required.
    call_command("migrate", "finance", MIG_0021, verbosity=0, interactive=False)
    # Bring remaining apps to HEAD without advancing finance past 0021.
    call_command("migrate", verbosity=0, interactive=False)
    # Full migrate may have applied 0022 — if so, rebuild strictly.
    if _has_migration(MIG_0022):
        connections.close_all()
        path.unlink(missing_ok=True)
        _rebind(path)
        call_command("migrate", "finance", MIG_0021, verbosity=0, interactive=False)
        # Migrate every installed app except leave finance at 0021 by migrating
        # each non-finance app explicitly after finance target.
        from django.apps import apps as django_apps

        for app_config in django_apps.get_app_configs():
            label = app_config.label
            if label == "finance":
                continue
            try:
                call_command("migrate", label, verbosity=0, interactive=False)
            except Exception as exc:  # noqa: BLE001
                # Some apps have no migrations.
                if "CommandError" not in type(exc).__name__ and "No migrations" not in str(exc):
                    pass

    assert not _has_migration(MIG_0022), "finance must be at 0021 before seed"

    from apps.accounts.models import User
    from apps.core.centre_memberships import assign_user_to_centre
    from apps.core.centres import create_centre
    from apps.courses.models import Course
    from apps.enquiries.tests.factories import make_user
    from apps.faculty.models import Faculty
    from apps.finance.faculty_compensation_agreements import (
        activate_agreement,
        create_agreement,
    )
    from apps.finance.faculty_compensation_entitlements import (
        approve_entitlement,
        create_entitlement_draft,
        submit_entitlement,
    )
    from apps.finance.models import (
        Expense,
        FacultyCompensationAgreement,
        FacultyCompensationEntitlement,
        Payment,
    )

    director = make_user(username="mig_dir", role=User.Role.DIRECTOR)
    admin = make_user(username="mig_admin", role=User.Role.ADMIN)
    manager = make_user(username="mig_mgr", role=User.Role.MANAGER)
    centre = create_centre(actor=director, code="M22", name="Mig Centre")
    assign_user_to_centre(actor=director, user=manager, centre=centre, make_default=True)
    assign_user_to_centre(actor=director, user=admin, centre=centre, make_default=True)
    course, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    faculty = Faculty.objects.create(name="Mig Fac", mobile="9000000022", is_active=True)
    faculty.courses.add(course)
    ag = create_agreement(
        actor=director,
        faculty=faculty,
        centre=centre,
        course=course,
        scheme="FIXED",
        fixed_amount="5000",
        effective_from=date(2026, 1, 1),
    )
    ag = activate_agreement(actor=director, agreement=ag)
    draft = create_entitlement_draft(
        actor=manager,
        agreement=ag,
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 1),
    )
    pending = submit_entitlement(actor=manager, entitlement=draft)
    ent = approve_entitlement(actor=admin, entitlement=pending)
    pre = {
        "agreement_id": ag.pk,
        "entitlement_id": ent.pk,
        "entitlement_number": ent.entitlement_number,
        "calculated_amount": str(ent.calculated_amount),
        "expense_count": Expense.objects.count(),
        "payment_count": Payment.objects.count(),
        "agreement_count": FacultyCompensationAgreement.objects.count(),
        "entitlement_count": FacultyCompensationEntitlement.objects.count(),
    }

    call_command("migrate", "finance", MIG_0022, verbosity=0, interactive=False)
    ag.refresh_from_db()
    ent.refresh_from_db()
    tables = _tables()
    post = {
        "agreement_id": ag.pk,
        "entitlement_id": ent.pk,
        "entitlement_number": ent.entitlement_number,
        "calculated_amount": str(ent.calculated_amount),
        "expense_count": Expense.objects.count(),
        "payment_count": Payment.objects.count(),
        "agreement_count": FacultyCompensationAgreement.objects.count(),
        "entitlement_count": FacultyCompensationEntitlement.objects.count(),
        "has_payout_table": "finance_facultycompensationpayout" in tables,
        "has_payout_seq": "finance_facultycompensationpayoutsequence" in tables,
        "has_0022": _has_migration(MIG_0022),
    }
    preserved = (
        pre["agreement_id"] == post["agreement_id"]
        and pre["entitlement_id"] == post["entitlement_id"]
        and pre["entitlement_number"] == post["entitlement_number"]
        and pre["calculated_amount"] == post["calculated_amount"]
        and pre["expense_count"] == post["expense_count"]
        and pre["payment_count"] == post["payment_count"]
        and pre["agreement_count"] == post["agreement_count"]
        and pre["entitlement_count"] == post["entitlement_count"]
        and post["has_payout_table"]
        and post["has_payout_seq"]
        and post["has_0022"]
    )
    return {
        "mode": "upgrade_0021_to_0022",
        "db": str(path),
        "pre": pre,
        "post": post,
        "ok": preserved,
    }


def main():
    results = {"fresh": fresh_migrate(), "upgrade": upgrade_from_0021()}
    results["ok"] = bool(results["fresh"]["ok"] and results["upgrade"]["ok"])
    out = OUT / "migration-verify.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    for p in TMP.glob("*.sqlite3"):
        try:
            p.unlink()
        except OSError:
            pass
    if not results["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
