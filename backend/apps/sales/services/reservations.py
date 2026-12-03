"""Reservations: a refundable deposit holds a car.

The car is held at once (nobody else can reserve or buy it) and the customer has RESERVATION_PAY_MINUTES to pay
the deposit online. Once paid, the car is held for RESERVATION_HOLD_HOURS. A reservation that is not turned into
a deal in that time expires: the car goes back on sale and the deposit is refunded automatically.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.billing.public import LineInput, get_invoices_by_ids, issue_invoice, refund_invoice, void_invoice
from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import Conflict, NotFound, RuleViolation

from ..models import Reservation, ReservationStatus as S
from ..public.events import ReservationConfirmed
from . import access, stock

OPEN = (S.PENDING_PAYMENT, S.ACTIVE)


def hold_key(reservation_id: int) -> str:
    return f"reservation:{reservation_id}"


@transaction.atomic
def reserve(*, customer_user_id: int, vehicle_id: int) -> Reservation:
    vehicle = stock.car_on_sale(vehicle_id)
    if Reservation.objects.filter(customer_user_id=customer_user_id, status__in=OPEN).exists():
        raise RuleViolation("You already have a car reserved.")
    deposit = Decimal(settings.RESERVATION_DEPOSIT)
    reservation = Reservation.objects.create(
        vehicle_id=vehicle_id, branch_id=vehicle.branch_id, customer_user_id=customer_user_id, deposit=deposit,
        expires_at=timezone.now() + timedelta(minutes=settings.RESERVATION_PAY_MINUTES))
    stock.hold(vehicle_id, hold_key(reservation.id))  # Conflict if someone was faster
    invoice = issue_invoice(
        external_key=f"reservation-{reservation.id}", kind="reservation_deposit", customer_user_id=customer_user_id,
        branch_id=vehicle.branch_id, source_type="reservation", source_id=reservation.id,
        due_date=timezone.localdate(), lines=[LineInput("deposit", f"عربون حجز {vehicle.title_ar}",
                                                        f"Reservation deposit {vehicle.title_en}", deposit)])
    reservation.invoice_id = invoice.id
    reservation.save(update_fields=["invoice_id", "updated_at"])
    return reservation


def deposit_paid(*, reservation_id: int) -> None:
    """The deposit invoice was paid (the InvoicePaid reaction). Idempotent."""
    reservation = Reservation.objects.select_for_update().filter(pk=reservation_id).first()
    if reservation is None or reservation.status != S.PENDING_PAYMENT:
        if reservation is not None and reservation.status in (S.EXPIRED, S.CANCELLED) and reservation.paid_at is None:
            # paid after the time ran out: the car may be gone - give the money back
            reservation.paid_at = timezone.now()
            reservation.save(update_fields=["paid_at", "updated_at"])
            refund_invoice(invoice_id=reservation.invoice_id, amount=reservation.deposit,
                           reason="Deposit paid after the reservation had ended")
        return
    reservation.status, reservation.paid_at = S.ACTIVE, timezone.now()
    reservation.expires_at = reservation.paid_at + timedelta(hours=settings.RESERVATION_HOLD_HOURS)
    reservation.save(update_fields=["status", "paid_at", "expires_at", "updated_at"])
    publish(ReservationConfirmed(reservation_id=reservation.id, customer_user_id=reservation.customer_user_id,
                                 vehicle_id=reservation.vehicle_id, expires_at=reservation.expires_at))


def _close(reservation: Reservation, status: str, reason: str) -> None:
    if reservation.paid_at is not None:
        refund_invoice(invoice_id=reservation.invoice_id, amount=reservation.deposit, reason=reason)
    elif reservation.invoice_id is not None:
        void_invoice(invoice_id=reservation.invoice_id, reason=reason)
    stock.let_go(reservation.vehicle_id, hold_key(reservation.id))
    reservation.status, reservation.closed_reason = status, reason[:200]
    reservation.save(update_fields=["status", "closed_reason", "updated_at"])


@transaction.atomic
def cancel_own(*, customer_user_id: int, reservation_id: int) -> Reservation:
    reservation = (Reservation.objects.select_for_update()
                   .filter(pk=reservation_id, customer_user_id=customer_user_id).first())
    if reservation is None:
        raise NotFound("Reservation not found.")
    if reservation.status not in OPEN:
        raise RuleViolation("This reservation is already closed.")
    _close(reservation, S.CANCELLED, "Cancelled by the customer")
    return reservation


def expire_due() -> int:
    """The scheduled job. A payment still in progress keeps its reservation for the next round."""
    closed = 0
    due = Reservation.objects.filter(status__in=OPEN, expires_at__lte=timezone.now()).values_list("id", flat=True)
    for reservation_id in list(due):
        try:
            with transaction.atomic():
                reservation = Reservation.objects.select_for_update().get(pk=reservation_id)
                if reservation.status in OPEN and reservation.expires_at <= timezone.now():
                    _close(reservation, S.EXPIRED, "The reservation time ran out")
                    closed += 1
        except Conflict:
            continue
    return closed


def mine(*, customer_user_id: int) -> QuerySet[Reservation]:
    return Reservation.objects.filter(customer_user_id=customer_user_id)


def listing(*, actor: RequestContext, status: str | None = None) -> QuerySet[Reservation]:
    rows = access.scope(actor, Reservation.objects.all())
    return rows.filter(status=status) if status else rows


def active_for(*, reservation_id: int, customer_user_id: int, vehicle_id: int) -> Reservation:
    reservation = Reservation.objects.select_for_update().filter(
        pk=reservation_id, customer_user_id=customer_user_id, vehicle_id=vehicle_id, status=S.ACTIVE).first()
    if reservation is None:
        raise NotFound("Active reservation not found for this customer and car.")
    return reservation


def reconcile() -> int:
    """Reservations whose deposit invoice is paid but that are still waiting (a lost or late event)."""
    waiting = list(Reservation.objects.filter(status=S.PENDING_PAYMENT).values_list("id", "invoice_id"))
    paid = get_invoices_by_ids(invoice_ids=[i for _, i in waiting if i])
    moved = 0
    for reservation_id, invoice_id in waiting:
        if invoice_id in paid and paid[invoice_id].status == "paid":
            with transaction.atomic():
                deposit_paid(reservation_id=reservation_id)
                moved += 1
    return moved
