"""P022-B2 ORM budget smoke on isolated UAT DB (SQLite — not PG evidence)."""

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
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.test import Client


def count_queries(client, path: str) -> int:
    reset_queries()
    with CaptureQueriesContext(connection) as ctx:
        client.get(path)
    return len(ctx)


def main() -> int:
    from django.conf import settings
    from apps.admissions.models import Admission
    from apps.finance.models import FeeFollowUp, FeeSchedule, Receipt

    password = None
    for line in Path(settings.UAT_CREDENTIALS_PATH).read_text(encoding="utf-8").splitlines():
        if line.startswith("uat_director="):
            password = line.split("=", 1)[1].strip()
    client = Client()
    assert client.login(username="uat_director", password=password)

    admission = Admission.objects.order_by("-pk").first()
    receipt = Receipt.objects.order_by("-pk").first()
    schedule = FeeSchedule.objects.order_by("-pk").first()
    followup = FeeFollowUp.objects.order_by("-pk").first()

    paths = [
        ("dashboard", reverse("dashboard")),
        ("admission_list", reverse("admission_list")),
        ("fee_dues_list", reverse("fee_dues_list")),
        ("fee_change_list", reverse("fee_change_request_list")),
    ]
    if admission is not None:
        paths.append(("admission_detail", reverse("admission_detail", kwargs={"pk": admission.pk})))
        paths.append(
            ("collect_payment", reverse("collect_payment", kwargs={"admission_pk": admission.pk}))
        )
    if receipt is not None:
        paths.append(("receipt_detail", reverse("receipt_detail", kwargs={"pk": receipt.pk})))
    if schedule is not None:
        paths.append(
            (
                "schedule_detail",
                reverse("fee_schedule_detail", kwargs={"admission_pk": schedule.admission_id}),
            )
        )
    elif admission is not None:
        paths.append(
            (
                "schedule_detail",
                reverse("fee_schedule_detail", kwargs={"admission_pk": admission.pk}),
            )
        )
    if followup is not None:
        paths.append(("followup_detail", reverse("fee_followup_detail", kwargs={"pk": followup.pk})))

    rows = []
    for name, path in paths:
        q = count_queries(client, path)
        rows.append({"screen": name, "queries": q, "path": path})
        print(f"{name}: {q} queries", flush=True)

    max_q = max((r["queries"] for r in rows), default=0)
    out = {
        "engine": connection.vendor,
        "rows": rows,
        "max_queries": max_q,
        "note": "SQLite UAT only — not PostgreSQL performance evidence",
    }
    (HERE / "orm-results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    # Dashboard assembler may be high; list screens should stay bounded.
    list_max = max(
        (r["queries"] for r in rows if r["screen"] != "dashboard"),
        default=0,
    )
    return 0 if list_max < 80 else 1


if __name__ == "__main__":
    raise SystemExit(main())
