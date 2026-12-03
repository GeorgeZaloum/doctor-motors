from django.core.management.base import BaseCommand

from ...services.offers import expire_due


class Command(BaseCommand):
    help = "Expire purchase offers and trade-in credits past their time (idempotent)."

    def handle(self, *args, **options):
        offers, credits = expire_due()
        self.stdout.write(f"{offers} offers and {credits} trade-in credits expired")
