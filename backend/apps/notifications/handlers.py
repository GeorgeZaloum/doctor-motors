"""What each module's events mean to the people involved. Wired in apps.py. Every handler is idempotent:
the notification's dedup key is the fact itself, so a repeated event is ignored."""
from datetime import date, datetime

from django.utils import timezone

from apps.acquisitions.public import PurchaseOfferMade
from apps.billing.public import InvoiceIssued, InvoiceOverdue, InvoicePaid
from apps.rentals.public import BookingConfirmed, RentalReturned
from apps.sales.public import ContractReadyToSign, DealPaid, ReservationConfirmed, TestDriveConfirmed, WishlistPriceDropped

from .services.delivery import notify

# One invoice per installment is issued at once with the plan: those are announced by the reminder job instead.
QUIET_INVOICE_KINDS = {"installment"}


def _when(value: datetime | date) -> str:
    if isinstance(value, datetime):
        return timezone.localtime(value).strftime("%Y-%m-%d %H:%M")
    return value.isoformat()


def on_invoice_issued(event: InvoiceIssued) -> None:
    if event.kind in QUIET_INVOICE_KINDS:
        return
    notify(user_ids=[event.customer_user_id], kind="invoice_issued", dedup=f"invoice-{event.invoice_id}", values={
        "number": event.number, "total": event.total, "due_date": _when(event.due_date), "invoice_id": event.invoice_id})


def on_invoice_overdue(event: InvoiceOverdue) -> None:
    notify(user_ids=[event.customer_user_id], kind="invoice_overdue", dedup=f"invoice-{event.invoice_id}", values={
        "number": event.number, "balance": event.balance, "due_date": _when(event.due_date),
        "invoice_id": event.invoice_id})


def on_invoice_paid(event: InvoicePaid) -> None:
    notify(user_ids=[event.customer_user_id], kind="payment_received", dedup=f"invoice-{event.invoice_id}",
           values={"total": event.total, "invoice_id": event.invoice_id})


def on_reservation_confirmed(event: ReservationConfirmed) -> None:
    notify(user_ids=[event.customer_user_id], kind="reservation_confirmed", dedup=f"reservation-{event.reservation_id}",
           values={"expires_at": _when(event.expires_at)})


def on_contract_ready(event: ContractReadyToSign) -> None:
    notify(user_ids=[event.customer_user_id], kind="contract_ready", dedup=f"deal-{event.deal_id}",
           values={"deal_id": event.deal_id, "final_amount": event.final_amount})


def on_deal_paid(event: DealPaid) -> None:
    notify(user_ids=[event.customer_user_id], kind="deal_paid", dedup=f"deal-{event.deal_id}",
           values={"deal_id": event.deal_id})


def on_test_drive_confirmed(event: TestDriveConfirmed) -> None:
    notify(user_ids=[event.customer_user_id], kind="test_drive_confirmed", dedup=f"drive-{event.drive_id}",
           values={"starts_at": _when(event.starts_at)})


def on_wishlist_price_drop(event: WishlistPriceDropped) -> None:
    notify(user_ids=list(event.customer_user_ids), kind="wishlist_price_drop",
           dedup=f"vehicle-{event.vehicle_id}-{event.new_price}",
           values={"vehicle_id": event.vehicle_id, "old_price": event.old_price, "new_price": event.new_price})


def on_booking_confirmed(event: BookingConfirmed) -> None:
    notify(user_ids=[event.customer_user_id], kind="booking_confirmed", dedup=f"booking-{event.booking_id}",
           values={"pickup_at": _when(event.pickup_at)})


def on_rental_returned(event: RentalReturned) -> None:
    notify(user_ids=[event.customer_user_id], kind="rental_returned", dedup=f"booking-{event.booking_id}",
           values={"charges_total": event.charges_total})


def on_purchase_offer(event: PurchaseOfferMade) -> None:
    notify(user_ids=[event.customer_user_id], kind="purchase_offer",
           dedup=f"request-{event.request_id}-{event.amount}-{event.expires_at.timestamp()}",
           values={"request_id": event.request_id, "amount": event.amount, "expires_at": _when(event.expires_at)})


LOSSY = {
    InvoiceIssued: on_invoice_issued, InvoiceOverdue: on_invoice_overdue, ReservationConfirmed: on_reservation_confirmed,
    ContractReadyToSign: on_contract_ready, DealPaid: on_deal_paid, TestDriveConfirmed: on_test_drive_confirmed,
    WishlistPriceDropped: on_wishlist_price_drop, BookingConfirmed: on_booking_confirmed,
    RentalReturned: on_rental_returned, PurchaseOfferMade: on_purchase_offer,
}
