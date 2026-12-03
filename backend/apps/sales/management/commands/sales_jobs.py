from django.core.management.base import BaseCommand

from ...services.completion import reconcile
from ...services.reservations import expire_due


class Command(BaseCommand):
    help = "Expire reservations past their time and catch up paid invoices the event missed (idempotent)."

    def handle(self, *args, **options):
        expired = expire_due()
        moved = reconcile()
        self.stdout.write(f"{expired} reservations closed, {moved} payments caught up")
