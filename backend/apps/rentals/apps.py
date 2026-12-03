from django.apps import AppConfig


class RentalsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.rentals"
    label = "rentals"
    verbose_name = "Rentals"

    def ready(self):
        from apps.billing.public import InvoicePaid
        from apps.messaging.public import subscribe_durable

        from . import handlers

        subscribe_durable(event_type=InvoicePaid, handler=handlers.on_invoice_paid)
