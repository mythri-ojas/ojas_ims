"""P019-B5 isolated ORM measurements for faculty compensation reports (SQLite)."""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"

import django

django.setup()

from django.db import connection, reset_queries
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import User
from apps.core.centre_memberships import assign_user_to_centre
from apps.core.centres import create_centre
from apps.core.dashboard import build_dashboard_context
from apps.courses.models import Course
from apps.enquiries.tests.factories import make_user
from apps.faculty.models import Faculty
from apps.finance.expense_report_periods import resolve_report_period
from apps.finance.faculty_compensation_agreements import (
    activate_agreement,
    business_today,
    create_agreement,
)
from apps.finance.faculty_compensation_entitlement_listing import filtered_entitlements
from apps.finance.faculty_compensation_entitlements import (
    approve_entitlement,
    create_entitlement_draft,
    submit_entitlement,
)
from apps.finance.faculty_compensation_payouts import record_faculty_payout
from apps.finance.faculty_compensation_reports import (
    financial_overview,
    outstanding_payables_queryset,
)


def _measure(label: str, fn):
    reset_queries()
    with CaptureQueriesContext(connection) as ctx:
        t0 = time.perf_counter()
        fn()
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {"label": label, "query_count": len(ctx), "elapsed_ms": elapsed_ms}


def _seed_additional(n: int, state: dict):
    today = business_today()
    director = state["director"]
    admin = state["admin"]
    manager = state["manager"]
    accountant = state["accountant"]
    agreements = state["agreements"]
    start_i = state["seeded"]
    for i in range(start_i, start_i + n):
        ag = agreements[i % len(agreements)]
        period = date(2026, 1, 1) + timedelta(days=i)
        draft = create_entitlement_draft(
            actor=manager, agreement=ag, period_start=period, period_end=period,
        )
        pending = submit_entitlement(actor=manager, entitlement=draft)
        ent = approve_entitlement(actor=admin, entitlement=pending)
        if i % 2 == 0:
            record_faculty_payout(
                actor=accountant,
                entitlement=ent,
                amount="250.00",
                mode="CASH",
                payment_date=today,
            )
    state["seeded"] += n


def _bootstrap():
    director = make_user(username="orm_b5_dir", role=User.Role.DIRECTOR)
    admin = make_user(username="orm_b5_admin", role=User.Role.ADMIN)
    manager = make_user(username="orm_b5_mgr", role=User.Role.MANAGER)
    accountant = make_user(username="orm_b5_fin", role=User.Role.FINANCE)
    c1 = create_centre(actor=director, code="R5A", name="ORM B5 Centre A")
    c2 = create_centre(actor=director, code="R5B", name="ORM B5 Centre B")
    for u in (manager, accountant, admin):
        assign_user_to_centre(actor=director, user=u, centre=c1, make_default=True)
        assign_user_to_centre(actor=director, user=u, centre=c2, make_default=False)
    course_a, _ = Course.objects.get_or_create(
        name="Spoken English", defaults={"course_code": "SE", "is_active": True}
    )
    if not course_a.course_code:
        course_a.course_code = "SE"
        course_a.save(update_fields=["course_code"])
    course_b, _ = Course.objects.get_or_create(
        name="Python", defaults={"course_code": "PY", "is_active": True}
    )
    if not course_b.course_code:
        course_b.course_code = "PY"
        course_b.save(update_fields=["course_code"])
    agreements = []
    for idx, (centre, course) in enumerate(
        ((c1, course_a), (c1, course_b), (c2, course_a), (c2, course_b))
    ):
        faculty = Faculty.objects.create(
            name=f"ORM B5 Fac {idx}", mobile=f"92220000{idx:02d}", is_active=True
        )
        faculty.courses.add(course)
        ag = create_agreement(
            actor=director,
            faculty=faculty,
            centre=centre,
            course=course,
            scheme="FIXED",
            fixed_amount="1000.00",
            effective_from=date(2026, 1, 1),
            effective_to=date(2035, 12, 31),
        )
        agreements.append(activate_agreement(actor=director, agreement=ag))
    return {
        "director": director,
        "admin": admin,
        "manager": manager,
        "accountant": accountant,
        "agreements": agreements,
        "seeded": 0,
    }


def _measure_population(state: dict, n: int) -> dict:
    director = state["director"]
    period = resolve_report_period(preset="THIS_MONTH")

    def entitlement_register():
        list(
            filtered_entitlements(
                director, {"q": "", "status": "", "scheme": "", "page_size": 20}
            )[:20]
        )

    def outstanding_register():
        list(outstanding_payables_queryset(director)[:20])

    def reports_overview():
        financial_overview(director, period)

    def dashboard():
        build_dashboard_context(user=director)

    measurements = [
        _measure(label, fn)
        for label, fn in (
            ("entitlement_register", entitlement_register),
            ("outstanding_register", outstanding_register),
            ("reports_overview", reports_overview),
            ("dashboard", dashboard),
        )
    ]
    return {"n": n, "measurements": measurements}


def main():
    from django.test.runner import DiscoverRunner
    from django.test.utils import setup_test_environment, teardown_test_environment

    setup_test_environment()
    runner = DiscoverRunner(verbosity=0, interactive=False, keepdb=False)
    old = runner.setup_databases()
    try:
        state = _bootstrap()
        payload = {
            "note": (
                "Isolated SQLite synthetic ORM for P019-B5 reports. "
                "Register slices should stay near-constant across N (page cap 20). "
                "Dashboard should remain independent of faculty compensation volume. "
                "Not PostgreSQL EXPLAIN/concurrency proof."
            ),
            "populations": [],
        }
        targets = (0, 10, 100, 500, 1000)
        prev = 0
        for n in targets:
            delta = n - prev
            if delta:
                print(f"seeding +{delta} -> n={n}", flush=True)
                _seed_additional(delta, state)
            payload["populations"].append(_measure_population(state, n))
            print(f"measured n={n}", flush=True)
            prev = n
        out = OUT / "orm-measurements.json"
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(out)
        lines = [
            "n,entitlement_register,outstanding_register,reports_overview,dashboard"
        ]
        for pop in payload["populations"]:
            by = {m["label"]: m["query_count"] for m in pop["measurements"]}
            lines.append(
                ",".join(
                    str(x)
                    for x in (
                        pop["n"],
                        by["entitlement_register"],
                        by["outstanding_register"],
                        by["reports_overview"],
                        by["dashboard"],
                    )
                )
            )
        (OUT / "orm-summary.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    finally:
        runner.teardown_databases(old)
        teardown_test_environment()


if __name__ == "__main__":
    main()