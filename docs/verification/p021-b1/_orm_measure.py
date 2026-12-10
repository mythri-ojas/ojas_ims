"""P021-B1 ORM measurement for login throttle + session stamp paths."""

from __future__ import annotations

import os
import sys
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
os.environ["DJANGO_ALLOWED_HOSTS"] = "testserver,localhost,127.0.0.1"
os.environ["PYTHONPATH"] = str(ROOT)

import django

django.setup()

from django.core.management import call_command
from django.db import connection
from django.conf import settings
from django.test.utils import CaptureQueriesContext
from django.test import Client
from django.urls import reverse

from apps.accounts.login_throttle import record_login_failure, is_login_allowed
from apps.enquiries.tests.factories import make_user

settings.DEBUG = True
settings.ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]


def main():
    call_command("migrate", run_syncdb=True, verbosity=0)
    lines = []
    make_user(username="orm_user")

    with CaptureQueriesContext(connection) as ctx:
        record_login_failure(username="orm_user", client_key="10.0.0.8")
    lines.append(f"record_login_failure_queries={len(ctx)}")

    with CaptureQueriesContext(connection) as ctx:
        is_login_allowed(username="orm_user", client_key="10.0.0.8")
    lines.append(f"is_login_allowed_queries={len(ctx)}")

    c = Client()
    with CaptureQueriesContext(connection) as ctx:
        c.post(reverse("login"), {"username": "orm_user", "password": "pass12345"})
    lines.append(f"successful_login_post_queries={len(ctx)}")

    with CaptureQueriesContext(connection) as ctx:
        c.get(reverse("dashboard"))
    lines.append(f"authenticated_dashboard_get_queries={len(ctx)}")

    text = "\n".join(lines) + "\n"
    (HERE / "orm-measurements.txt").write_text(text, encoding="utf-8")
    print(text)
    try:
        DB.unlink()
    except OSError:
        pass


if __name__ == "__main__":
    main()
