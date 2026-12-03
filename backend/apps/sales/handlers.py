"""Reactions to other modules' events (wired in apps.py). Durable: run at least once, so idempotent."""
from apps.billing.public import InvoicePaid
from apps.catalog.public import VehiclePriceDropped

from .services import completion, reservations, wishlist


def on_invoice_paid(event: InvoicePaid) -> None:
    if event.source_type == "sale_deal" and event.source_id:
        completion.invoice_paid(deal_id=event.source_id, invoice_id=event.invoice_id)
    elif event.source_type == "reservation" and event.source_id:
        reservations.deposit_paid(reservation_id=event.source_id)


def on_price_dropped(event: VehiclePriceDropped) -> None:
    wishlist.announce_price_drop(vehicle_id=event.vehicle_id, old_price=event.old_price, new_price=event.new_price)
