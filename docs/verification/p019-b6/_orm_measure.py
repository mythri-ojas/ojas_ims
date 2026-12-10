"""P019-B6 ORM before/after measurements for faculty compensation dashboard."""

from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
DB = HERE / "_orm.sqlite3"
if DB.exists():
    try:
        DB.unlink()
    except OSError:
        pass

os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.local"
os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.core.dashboard import build_dashboard_context
from apps.courses.models import Course
from apps.faculty.models import Faculty
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    business_today,
    create_agreement,
)
from apps.finance.faculty_compensation_dashboard import (
    build_faculty_compensation_dashboard_context,
)
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import (
    record_faculty_payout,
    reverse_faculty_payout,
)

UserModel = get_user_model()


def seed_users():
    call_command("migrate", run_syncdb=True, verbosity=0)
    director = UserModel.objects.create_user(
        username="fcd_orm_dir", password="pass", role=User.Role.DIRECTOR
    )
    admin = UserModel.objects.create_user(
        username="fcd_orm_admin", password="pass", role=User.Role.ADMIN
    )
    finance = UserModel.objects.create_user(
        username="fcd_orm_fin", password="pass", role=User.Role.FINANCE
    )
    manager = UserModel.objects.create_user(
        username="fcd_orm_mgr", password="pass", role=User.Role.MANAGER
    )
    centre = create_centre(actor=director, code="P6O", name="ORM Centre")
    for u in (admin, finance, manager):
        assign_user_to_centre(actor=director, user=u, centre=centre, make_default=True)
    course, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    if not course.course_code:
        course.course_code = "SE"
        course.save(update_fields=["course_code"])
    return director, admin, finance, manager, centre, course


def add_population(director, admin, finance, manager, centre, course, n, offset=0):
    for i in range(n):
        fac = Faculty.objects.create(
            name=f"ORM Fac {offset + i}",
            mobile=f"95{offset + i:08d}",
            is_active=True,
        )
        fac.courses.add(course)
        ag = create_agreement(
            actor=director,
            faculty=fac,
            centre=centre,
            course=course,
            scheme="FIXED",
            fixed_amount="100",
            effective_from=date(2026, 1, 1),
            effective_to=date(2026, 12, 31),
        )
        ag = activate_agreement(actor=director, agreement=ag)
        day = (i % 27) + 1
        draft = create_entitlement_draft(
            actor=manager,
            agreement=ag,
            period_start=date(2026, 2, day),
            period_end=date(2026, 2, day),
        )
        pending = submit_entitlement(actor=manager, entitlement=draft)
        ent = approve_entitlement(actor=admin, entitlement=pending)
        pay = record_faculty_payout(
            actor=finance,
            entitlement=ent,
            amount="40",
            mode="CASH",
            payment_date=business_today(),
        )
        if i % 10 == 0:
            reverse_faculty_payout(actor=director, payout=pay, reason="ORM reverse")


def measure(director):
    # Reset query log so seed traffic cannot poison CaptureQueriesContext.
    connection.queries_log.clear()
    with CaptureQueriesContext(connection) as helper_cap:
        build_faculty_compensation_dashboard_context(director)
    helper_n = len(helper_cap)
    connection.queries_log.clear()
    with CaptureQueriesContext(connection) as dash_cap:
        dash = build_dashboard_context(user=director)
    return {
        "helper_queries": helper_n,
        "dashboard_queries": len(dash_cap),
        "dashboard_budget": dash["dashboard_query_budget"],
    }


def main():
    director, admin, finance, manager, centre, course = seed_users()
    rows = []
    for size in (0, 10, 100, 500, 1000):
        if size > 0:
            prev = 0 if not rows else rows[-1]["population"]
            # Disable query logging during heavy seed inserts.
            old_force = connection.force_debug_cursor
            connection.force_debug_cursor = False
            try:
                add_population(
                    director,
                    admin,
                    finance,
                    manager,
                    centre,
                    course,
                    size - prev,
                    offset=prev,
                )
            finally:
                connection.force_debug_cursor = old_force
            connection.queries_log.clear()
        m = measure(director)
        rows.append({"population": size, **m})
        print(rows[-1], flush=True)
    (HERE / "orm-measurements.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    csv_lines = ["population,helper_queries,dashboard_queries,dashboard_budget"]
    for r in rows:
        csv_lines.append(
            f"{r['population']},{r['helper_queries']},{r['dashboard_queries']},{r['dashboard_budget']}"
        )
    (HERE / "orm-summary.csv").write_text("\n".join(csv_lines) + "\n", encoding="utf-8")
    # Bounded growth: largest helper queries must stay near empty helper.
    empty_h = rows[0]["helper_queries"]
    large_h = rows[-1]["helper_queries"]
    if large_h > empty_h + 25:
        raise SystemExit(f"unbounded helper growth {empty_h} -> {large_h}")
    try:
        if DB.exists():
            DB.unlink()
    except OSError:
        pass


if __name__ == "__main__":
    main()
