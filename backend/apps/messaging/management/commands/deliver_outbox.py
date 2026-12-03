from django.core.management.base import BaseCommand

from ...services.outbox import deliver_due


class Command(BaseCommand):
    help = "Deliver durable events whose time has come (retries with back-off)."

    def handle(self, *args, **options):
        delivered, failed = deliver_due()
        self.stdout.write(f"delivered {delivered}, failed {failed}")
