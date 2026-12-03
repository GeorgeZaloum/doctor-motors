"""Reactions to other modules' events (wired in apps.py). Durable: run at least once, so idempotent."""
from apps.billing.public import InvoicePaid

from .services import bookings


def on_invoice_paid(event: InvoicePaid) -> None:
    if event.source_type == bookings.SOURCE and event.source_id and event.kind == "rental":
        bookings.rental_paid(booking_id=event.source_id, invoice_id=event.invoice_id)
