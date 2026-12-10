"""Remove disposable UAT media/credentials/(optional) database files."""

from django.core.management.base import BaseCommand, CommandError

from apps.core.uat_fixtures import cleanup_uat_artifacts
from common.uat_safety import assert_isolated_uat_environment


class Command(BaseCommand):
    help = (
        "Remove disposable UAT private files and credentials. "
        "Optionally remove the disposable UAT SQLite file. "
        "Never deletes project media/ or db.sqlite3."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--remove-database",
            action="store_true",
            help="Also delete the disposable .uat/uat_db.sqlite3 file.",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Confirm cleanup.",
        )

    def handle(self, *args, **options):
        if not options["yes"]:
            raise CommandError("Refusing cleanup without --yes.")
        try:
            assert_isolated_uat_environment(operation="cleanup_uat_artifacts")
            removed = cleanup_uat_artifacts(remove_database=options["remove_database"])
        except Exception as exc:  # noqa: BLE001
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Removed {len(removed)} disposable path(s)."))
