from django.core.management.base import BaseCommand

from ...services.reminders import remind_installments


class Command(BaseCommand):
    help = "Remind customers of installments due soon (idempotent per installment and day)."

    def handle(self, *args, **options):
        self.stdout.write(f"{remind_installments()} installment reminders")
