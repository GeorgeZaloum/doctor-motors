from django.core.management.base import BaseCommand

from ...services.installments import apply_late_fees
from ...services.invoices import mark_overdue


class Command(BaseCommand):
    help = "Mark unpaid invoices past their due date overdue, and add installment late fees (idempotent)."

    def handle(self, *args, **options):
        overdue = mark_overdue()
        fees = apply_late_fees()
        self.stdout.write(f"{overdue} invoices now overdue, {fees} late fees added")
