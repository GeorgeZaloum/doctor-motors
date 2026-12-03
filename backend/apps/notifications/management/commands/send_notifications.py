from django.core.management.base import BaseCommand

from ...services.delivery import send_due


class Command(BaseCommand):
    help = "Send emails and WhatsApp messages waiting to go out (retries with back-off)."

    def handle(self, *args, **options):
        sent, failed = send_due()
        self.stdout.write(f"sent {sent}, failed {failed}")
