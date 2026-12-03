"""Create (or restore) a system admin from the server's console: the only way to get the first one."""
import getpass

from django.core.management.base import BaseCommand, CommandError

from shared.exceptions import RuleViolation

from ...services.staff import bootstrap_system_admin


class Command(BaseCommand):
    help = "Create or restore a system admin account."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--full-name", default="System Admin")
        parser.add_argument("--password", help="Prompted for when left out (recommended).")

    def handle(self, *args, email, full_name, password, **options):
        password = password or getpass.getpass("Password: ")
        try:
            user = bootstrap_system_admin(email=email, full_name=full_name, password=password)
        except RuleViolation as exc:
            raise CommandError(f"{exc.message} {exc.details or ''}") from exc
        self.stdout.write(self.style.SUCCESS(f"System admin ready: {user.email}"))
