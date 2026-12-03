from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notifications"
    label = "notifications"
    verbose_name = "Notifications"

    def ready(self):
        from apps.billing.public import InvoicePaid
        from apps.messaging.public import subscribe_durable
        from shared.events import subscribe

        from . import handlers

        subscribe_durable(event_type=InvoicePaid, handler=handlers.on_invoice_paid)
        for event_type, handler in handlers.LOSSY.items():
            subscribe(event_type, handler)
