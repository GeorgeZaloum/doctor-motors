from django.core.management.base import BaseCommand

from ...services.online_payments import expire_stale_online_payments


class Command(BaseCommand):
    help = "Decide online payments whose checkout page expired (asks the provider first)."

    def handle(self, *args, **options):
        self.stdout.write(f"decided {expire_stale_online_payments()} pending payments")
