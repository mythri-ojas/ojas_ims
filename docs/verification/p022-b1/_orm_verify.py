"""P022-B1 ORM budget smoke on isolated UAT DB (SQLite — not PG evidence)."""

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

from django.contrib.auth import get_user_model
from django.test import Client

User = get_user_model()


def count_queries(client, path: str) -> int:
    reset_queries()
    with CaptureQueriesContext(connection) as ctx:
        client.get(path)
    return len(ctx)


def main() -> int:
    from django.conf import settings

    password = None
    for line in Path(settings.UAT_CREDENTIALS_PATH).read_text(encoding="utf-8").splitlines():
        if line.startswith("uat_director="):
            password = line.split("=", 1)[1].strip()
    client = Client()
    assert client.login(username="uat_director", password=password)

    paths = [
        ("dashboard", reverse("dashboard")),
        ("enquiry_list", reverse("enquiry_list")),
        ("enquiry_followups", reverse("enquiry_followup_list")),
        ("course_list", reverse("course_list")),
        ("faculty_list", reverse("faculty_list")),
        ("batch_list", reverse("batch_list")),
        ("admission_list", reverse("admission_list")),
    ]
    rows = []
    for name, path in paths:
        q = count_queries(client, path)
        rows.append({"screen": name, "queries": q, "path": path})
        print(f"{name}: {q} queries", flush=True)

    # Bounded heuristic for small synthetic population (not a production budget claim).
    max_q = max(r["queries"] for r in rows)
    out = {"engine": connection.vendor, "rows": rows, "max_queries": max_q, "note": "SQLite UAT only"}
    (HERE / "orm-results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return 0 if max_q < 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
