"""Reset synthetic UAT rows inside the disposable UAT database only."""

from django.core.management.base import BaseCommand, CommandError

from apps.core.uat_fixtures import reset_synthetic_uat
from common.uat_safety import assert_isolated_uat_environment


class Command(BaseCommand):
    help = (
        "Delete synthetic UAT business rows from the disposable UAT database. "
        "Does not drop schema and never targets production/Neon."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Confirm destructive reset of synthetic UAT rows.",
        )

    def handle(self, *args, **options):
        if not options["yes"]:
            raise CommandError("Refusing reset without --yes.")
        try:
            assert_isolated_uat_environment(operation="reset_uat_synthetic")
            reset_synthetic_uat(preserve_schema=True)
        except Exception as exc:  # noqa: BLE001
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("Synthetic UAT rows reset."))
