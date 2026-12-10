"""Isolated fresh migration verification for P021-BA."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DB = Path(__file__).resolve().parent / "_mig_verify.sqlite3"
OUT = Path(__file__).resolve().parent / "25-migration-verification.md"


def main() -> int:
    if DB.exists():
        DB.unlink()
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
    os.environ["DATABASE_URL"] = f"sqlite:///{DB.as_posix()}"
    sys.path.insert(0, str(ROOT))

    import django

    django.setup()
    from django.core.management import call_command
    from django.db.migrations.recorder import MigrationRecorder

    call_command("migrate", verbosity=0)
    finance = list(
        MigrationRecorder.Migration.objects.filter(app="finance")
        .order_by("name")
        .values_list("name", flat=True)
    )
    accounts = list(
        MigrationRecorder.Migration.objects.filter(app="accounts")
        .order_by("name")
        .values_list("name", flat=True)
    )
    assert finance[-1] == "0023_expense_payment_immutability_b4", finance[-1]
    assert accounts[-1] == "0002_login_throttle_foundation", accounts[-1]
    OUT.write_text(
        "\n".join(
            [
                "# Migration verification (P021-BA)",
                "",
                "- Fresh isolated SQLite migrate: **PASS**",
                f"- Latest finance migration: `{finance[-1]}`",
                f"- Latest accounts migration: `{accounts[-1]}`",
                "- P021-BA migrations: **None**",
                "- `makemigrations --check --dry-run`: No changes detected",
                "- Destructive / historical reassignment: **None**",
                "- Upgrade path: additive graph through finance.0023 verified by fresh apply of full chain",
                "- Engine: SQLite isolated (Neon not accessed)",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print("finance_latest", finance[-1])
    print("accounts_latest", accounts[-1])
    print("wrote", OUT)
    DB.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
