from django.apps import AppConfig


class SalesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sales"
    label = "sales"
    verbose_name = "Sales"

    def ready(self):
        from apps.billing.public import InvoicePaid
        from apps.catalog.public import VehiclePriceDropped
        from apps.messaging.public import subscribe_durable
        from shared.events import subscribe

        from . import handlers

        subscribe_durable(event_type=InvoicePaid, handler=handlers.on_invoice_paid)
        subscribe(VehiclePriceDropped, handlers.on_price_dropped)
