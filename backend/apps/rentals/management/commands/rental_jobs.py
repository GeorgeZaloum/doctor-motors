from django.core.management.base import BaseCommand

from ...services.bookings import reconcile, run_due_jobs


class Command(BaseCommand):
    help = "Expire unpaid bookings, close no-shows, catch up paid invoices the event missed (idempotent)."

    def handle(self, *args, **options):
        expired, no_shows = run_due_jobs()
        moved = reconcile()
        self.stdout.write(f"{expired} bookings expired, {no_shows} no-shows, {moved} payments caught up")
