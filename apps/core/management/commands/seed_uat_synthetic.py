"""Seed disposable synthetic UAT data (isolated settings only)."""

from django.core.management.base import BaseCommand, CommandError

from apps.core.uat_fixtures import seed_synthetic_uat
from common.uat_safety import assert_isolated_uat_environment


class Command(BaseCommand):
    help = (
        "Seed reproducible synthetic UAT users/centres/courses/batches/"
        "enquiries/admissions/finance samples. Requires config.settings.uat."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Clear prior synthetic UAT rows before seeding.",
        )

    def handle(self, *args, **options):
        try:
            assert_isolated_uat_environment(operation="seed_uat_synthetic")
            result = seed_synthetic_uat(reset=options["reset"])
        except Exception as exc:  # noqa: BLE001 - surface isolation failures clearly
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS("Synthetic UAT seed completed."))
        self.stdout.write(f"Reference date: {result.reference_date}")
        self.stdout.write(f"Users: {len(result.users)}")
        self.stdout.write(f"Centres: {len(result.centres)}")
        self.stdout.write(f"Courses: {len(result.courses)}")
        self.stdout.write(f"Batches: {len(result.batches)}")
        self.stdout.write(f"Enquiries: {len(result.enquiries)}")
        self.stdout.write(f"Admissions: {len(result.admissions)}")
        self.stdout.write(
            "Temporary credentials written to the disposable UAT credentials file "
            "(not printed here; do not commit)."
        )
