"""P022-B3 ORM measurements on isolated UAT DB (SQLite — not PG evidence)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.uat"
os.environ["DATABASE_URL"] = f"sqlite:///{(ROOT / '.uat' / 'uat_db.sqlite3').as_posix()}"

import django

django.setup()

from django.db import connection, reset_queries
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse


def count_queries(client, path: str) -> tuple[int, int]:
    reset_queries()
    with CaptureQueriesContext(connection) as ctx:
        response = client.get(path)
    return len(ctx), response.status_code


def main() -> int:
    from django.conf import settings
    from apps.finance.models import (
        Expense,
        FacultyCompensationAgreement,
        FacultyCompensationEntitlement,
        RecurringExpense,
    )

    password = None
    for line in Path(settings.UAT_CREDENTIALS_PATH).read_text(encoding="utf-8").splitlines():
        if line.startswith("uat_director="):
            password = line.split("=", 1)[1].strip()
    client = Client()
    assert client.login(username="uat_director", password=password)

    expense = Expense.objects.order_by("-pk").first()
    recurring = RecurringExpense.objects.order_by("-pk").first()
    agreement = FacultyCompensationAgreement.objects.order_by("-pk").first()
    entitlement = FacultyCompensationEntitlement.objects.order_by("-pk").first()

    paths = [
        ("dashboard", reverse("dashboard")),
        ("expense_list", reverse("expense_list")),
        ("expense_pending", reverse("expense_pending_list")),
        ("expense_reports", reverse("expense_reports")),
        ("expense_categories", reverse("expense_category_list")),
        ("recurring_list", reverse("recurring_expense_list")),
        ("agreement_list", reverse("faculty_compensation_agreement_list")),
        ("entitlement_list", reverse("faculty_compensation_entitlement_list")),
        ("payout_list", reverse("faculty_compensation_payout_list")),
        ("faculty_reports", reverse("faculty_compensation_reports")),
    ]
    if expense is not None:
        paths.append(("expense_detail", reverse("expense_detail", kwargs={"pk": expense.pk})))
    if recurring is not None:
        paths.append(
            ("recurring_detail", reverse("recurring_expense_detail", kwargs={"pk": recurring.pk}))
        )
    if agreement is not None:
        paths.append(
            (
                "agreement_detail",
                reverse("faculty_compensation_agreement_detail", kwargs={"pk": agreement.pk}),
            )
        )
    if entitlement is not None:
        paths.append(
            (
                "entitlement_detail",
                reverse("faculty_compensation_entitlement_detail", kwargs={"pk": entitlement.pk}),
            )
        )
        paths.append(
            (
                "payout_create",
                reverse("faculty_compensation_payout_create", kwargs={"entitlement_pk": entitlement.pk}),
            )
        )

    rows = []
    for name, path in paths:
        queries, status = count_queries(client, path)
        rows.append({"screen": name, "queries": queries, "status": status, "path": path})
        print(f"{name}: {queries} queries status={status}", flush=True)

    populations = []
    from datetime import date
    from decimal import Decimal

    from django.contrib.auth import get_user_model

    from apps.finance.models import Expense as ExpenseModel
    from apps.finance.models import ExpenseCategory

    User = get_user_model()
    director = User.objects.get(username="uat_director")
    sample = ExpenseModel.objects.select_related("centre", "category").first()
    category = (
        sample.category
        if sample is not None
        else ExpenseCategory.objects.order_by("pk").first()
    )
    centre = sample.centre if sample is not None else None

    def _ensure_count(target: int) -> None:
        if centre is None or category is None or target <= 0:
            return
        existing = ExpenseModel.objects.filter(title__startswith="B3 ORM pop").count()
        needed = max(0, target - ExpenseModel.objects.count())
        # Keep at least the requested population by adding synthetic drafts.
        if ExpenseModel.objects.count() >= target:
            return
        rows = []
        start = existing
        for index in range(needed):
            rows.append(
                ExpenseModel(
                    centre=centre,
                    centre_code_snapshot=centre.code,
                    centre_name_snapshot=centre.name,
                    category=category,
                    category_name_snapshot=category.name,
                    category_code_snapshot=category.code or "",
                    title=f"B3 ORM pop {start + index}",
                    expense_date=date(2026, 12, 10),
                    vendor_name="Synthetic ORM Vendor",
                    amount=Decimal("10.00"),
                    created_by=director,
                    approval_status=ExpenseModel.ApprovalStatus.DRAFT,
                )
            )
        ExpenseModel.objects.bulk_create(rows, batch_size=200)

    list_path = reverse("expense_list")
    detail_path = (
        reverse("expense_detail", kwargs={"pk": sample.pk}) if sample is not None else None
    )
    for size in (0, 10, 100, 500, 1000):
        if size:
            _ensure_count(size)
        list_queries, list_status = count_queries(client, list_path)
        detail_queries = None
        detail_status = None
        if detail_path:
            detail_queries, detail_status = count_queries(client, detail_path)
        dash_queries, dash_status = count_queries(client, reverse("dashboard"))
        populations.append(
            {
                "requested": size,
                "expense_count": ExpenseModel.objects.count(),
                "expense_list_queries": list_queries,
                "expense_list_status": list_status,
                "expense_detail_queries": detail_queries,
                "expense_detail_status": detail_status,
                "dashboard_queries": dash_queries,
                "dashboard_status": dash_status,
            }
        )
        print(
            f"population {size}: count={ExpenseModel.objects.count()} "
            f"list={list_queries} detail={detail_queries} dashboard={dash_queries}",
            flush=True,
        )

    out = {
        "engine": connection.vendor,
        "rows": rows,
        "max_queries": max((r["queries"] for r in rows), default=0),
        "populations": populations,
        "note": "SQLite UAT only — not PostgreSQL performance evidence",
    }
    (HERE / "orm-results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    list_max = max(
        (r["queries"] for r in rows if r["screen"] != "dashboard"),
        default=0,
    )
    bad_status = [r for r in rows if r["status"] != 200]
    list_counts = [
        row["expense_list_queries"]
        for row in populations
        if row.get("expense_list_status") == 200
    ]
    bounded = bool(list_counts) and (max(list_counts) - min(list_counts) <= 15)
    detail_counts = [
        row["expense_detail_queries"]
        for row in populations
        if row.get("expense_detail_queries") is not None
    ]
    detail_bounded = (not detail_counts) or (max(detail_counts) - min(detail_counts) <= 10)
    out["list_growth_bounded"] = bounded
    out["detail_growth_bounded"] = detail_bounded
    (HERE / "orm-results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return 0 if list_max < 80 and not bad_status and bounded and detail_bounded else 1


if __name__ == "__main__":
    raise SystemExit(main())
