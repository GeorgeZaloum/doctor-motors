"""Bookings: a car for a period. Two bookings of the same car never overlap (the car's rate row is locked while
one is checked and written). The rental is invoiced at booking, the refundable deposit alongside; the booking is
confirmed once the rental invoice is paid, and the deposit must be paid before the keys are handed over."""
from datetime import datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.promotions.public import apply_offers, record_purchase, release_offers
from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import Conflict, NotFound, RuleViolation
from shared.money import ZERO, money
from shared.roles import Role

from ..models import Booking, BookingStatus as S
from ..public.events import BookingConfirmed
from . import driving, fleet, pricing
from . import money as bill

LIVE = (S.PENDING_PAYMENT, S.CONFIRMED, S.ACTIVE)
SOURCE = bill.SOURCE
RENTAL_TEAM = {Role.SYSTEM_ADMIN, Role.RENTAL_MANAGER, Role.RENTAL_AGENT}


def ensure_team(actor: RequestContext) -> None:
    if actor.role not in RENTAL_TEAM:
        raise NotFound("Booking not found.")


def scope(actor: RequestContext, rows: QuerySet[Booking]) -> QuerySet[Booking]:
    ensure_team(actor)
    if actor.branch_id is None:
        return rows
    return rows.filter(Q(pickup_branch_id=actor.branch_id) | Q(return_branch_id=actor.branch_id))


def _overlaps(vehicle_id: int, pickup_at: datetime, return_at: datetime, *, exclude: int | None = None) -> bool:
    rows = Booking.objects.filter(vehicle_id=vehicle_id, status__in=LIVE, pickup_at__lt=return_at,
                                  return_at__gt=pickup_at)
    return rows.exclude(pk=exclude).exists() if exclude else rows.exists()


@transaction.atomic
def book(*, customer_user_id: int, created_by_user_id: int, vehicle_id: int, pickup_branch_id: int,
         return_branch_id: int, pickup_at: datetime, return_at: datetime, extras: dict[str, int] | None = None,
         coupon_code: str = "", loyalty_points: int = 0) -> Booking:
    rate = fleet.locked_rate(vehicle_id)  # serialises bookings of this car
    if _overlaps(vehicle_id, pickup_at, return_at):
        raise Conflict("The car is already booked for part of that time.")
    priced = pricing.quote(customer_user_id=customer_user_id, vehicle_id=vehicle_id, pickup_branch_id=pickup_branch_id,
                           return_branch_id=return_branch_id, pickup_at=pickup_at, return_at=return_at, extras=extras,
                           coupon_code=coupon_code, loyalty_points=loyalty_points)
    booking = Booking.objects.create(
        vehicle_id=vehicle_id, customer_user_id=customer_user_id, pickup_branch_id=pickup_branch_id,
        return_branch_id=return_branch_id, pickup_at=pickup_at, return_at=return_at, days=priced.days,
        daily_rate=priced.daily_rate, km_included=0 if rate.unlimited_km else rate.km_per_day * priced.days,
        extra_km_fee=ZERO if rate.unlimited_km else rate.extra_km_fee, late_hour_fee=rate.late_hour_fee,
        unlimited_km=rate.unlimited_km, fuel_policy=rate.fuel_policy,
        fuel_fee_per_eighth=driving.fuel_fee_per_eighth(priced.driving), lines=priced.lines, rental_amount=priced.rental_amount, total=priced.total,
        deposit=priced.deposit, coupon_code=coupon_code.strip().upper(), loyalty_points=loyalty_points,
        pay_by=timezone.now() + timedelta(minutes=settings.RENTAL_PAY_MINUTES), created_by_user_id=created_by_user_id)
    vehicle = fleet.car(vehicle_id)
    offers = apply_offers(purchase=pricing.PurchaseInput(
        usage="rental", amount=priced.rental_amount, customer_user_id=customer_user_id, make_id=vehicle.make_id,
        model_id=vehicle.model_id, body_type=vehicle.body_type, fuel_type=vehicle.fuel_type,
        branch_id=vehicle.branch_id, year=vehicle.year, rental_days=priced.days),
        source_type=SOURCE, source_id=booking.id, coupon_code=coupon_code, loyalty_points=loyalty_points)
    booking.discount_total, booking.total = offers.total_discount, money(offers.final_amount + priced.fuel_amount)
    lines = [(l["kind"], l["label_ar"], l["label_en"], Decimal(l["unit_price"]), Decimal(l["quantity"]))
             for l in priced.lines]
    lines += [("discount", d.label_ar, d.label_en, -d.amount, Decimal(1)) for d in offers.lines]
    booking.invoice_id = bill.bill_rental(booking, lines)
    if booking.deposit > ZERO:
        booking.deposit_invoice_id = bill.bill_deposit(booking)
    booking.save()
    return booking


def rental_paid(*, booking_id: int, invoice_id: int) -> bool:
    """The rental invoice was paid (InvoicePaid). Idempotent; call inside a transaction."""
    booking = Booking.objects.select_for_update().filter(pk=booking_id).first()
    if booking is None or invoice_id != booking.invoice_id:
        return False
    if booking.status in (S.EXPIRED, S.CANCELLED):  # paid after it ended: the money goes back
        bill.give_back(invoice_id, booking.total, "Paid after the booking had ended")
        return False
    if booking.status != S.PENDING_PAYMENT:
        return False
    booking.status = S.CONFIRMED
    booking.save(update_fields=["status", "updated_at"])
    publish(BookingConfirmed(booking_id=booking.id, customer_user_id=booking.customer_user_id,
                             vehicle_id=booking.vehicle_id, pickup_at=booking.pickup_at,
                             pickup_branch_id=booking.pickup_branch_id))
    record_purchase(customer_user_id=booking.customer_user_id, amount_paid=booking.total, source_type=SOURCE,
                    source_id=booking.id)
    return True


def _undo(booking: Booking, *, keep: Decimal, reason: str) -> None:
    """Give back the rental (minus `keep`) and the whole deposit, or void what nobody paid."""
    rental = bill.invoices(booking.invoice_id).get(booking.invoice_id)
    if rental is not None:
        paid = rental.total - rental.balance
        if paid > ZERO and paid - keep > ZERO:
            bill.give_back(rental.id, paid - keep, reason)
        elif paid == ZERO and rental.status != "void":
            bill.cancel_bill(rental.id, reason)
    deposit = bill.deposit_state(booking)
    if deposit == "held":
        bill.settle_deposit(booking, ZERO)
    elif deposit == "awaiting_payment" and booking.deposit_invoice_id:
        bill.cancel_bill(booking.deposit_invoice_id, reason)
    if keep == ZERO:
        release_offers(source_type=SOURCE, source_id=booking.id)


def _cancel(booking: Booking, *, keep: Decimal, reason: str, status: str = S.CANCELLED) -> Booking:
    if booking.status not in (S.PENDING_PAYMENT, S.CONFIRMED):
        raise RuleViolation("Only a booking that has not started can be cancelled.")
    _undo(booking, keep=keep, reason=reason)
    booking.status, booking.cancelled_at, booking.cancel_reason = status, timezone.now(), reason[:200]
    booking.save(update_fields=["status", "cancelled_at", "cancel_reason", "updated_at"])
    return booking


@transaction.atomic
def cancel_own(*, customer_user_id: int, booking_id: int) -> Booking:
    """Free until RENTAL_FREE_CANCEL_HOURS before the pickup; later, one day's rent is kept."""
    booking = Booking.objects.select_for_update().filter(pk=booking_id, customer_user_id=customer_user_id).first()
    if booking is None:
        raise NotFound("Booking not found.")
    late = booking.pickup_at - timezone.now() < timedelta(hours=settings.RENTAL_FREE_CANCEL_HOURS)
    keep = min(booking.daily_rate, booking.total) if late and booking.status == S.CONFIRMED else ZERO
    return _cancel(booking, keep=money(keep), reason="Cancelled by the customer")


@transaction.atomic
def cancel_by_staff(*, actor: RequestContext, booking_id: int, reason: str) -> Booking:
    booking = scope(actor, Booking.objects.select_for_update()).filter(pk=booking_id).first()
    if booking is None:
        raise NotFound("Booking not found.")
    if not reason.strip():
        raise RuleViolation("Say why the booking is cancelled.")
    return _cancel(booking, keep=ZERO, reason=reason.strip())


def run_due_jobs() -> tuple[int, int]:
    """(unpaid bookings expired, no-shows closed). A payment still in progress waits for the next round."""
    now = timezone.now()
    expired = no_shows = 0
    for booking_id in list(Booking.objects.filter(status=S.PENDING_PAYMENT, pay_by__lte=now).values_list("id", flat=True)):
        try:
            with transaction.atomic():
                booking = Booking.objects.select_for_update().get(pk=booking_id)
                if booking.status == S.PENDING_PAYMENT:
                    _cancel(booking, keep=ZERO, reason="Not paid in time", status=S.EXPIRED)
                    expired += 1
        except Conflict:
            continue
    cutoff = now - timedelta(hours=settings.RENTAL_NO_SHOW_HOURS)
    for booking_id in list(Booking.objects.filter(status=S.CONFIRMED, pickup_at__lte=cutoff).values_list("id", flat=True)):
        with transaction.atomic():
            booking = Booking.objects.select_for_update().get(pk=booking_id)
            if booking.status == S.CONFIRMED:
                _cancel(booking, keep=money(min(booking.daily_rate, booking.total)), reason="No show", status=S.NO_SHOW)
                no_shows += 1
    return expired, no_shows


def reconcile() -> int:
    waiting = list(Booking.objects.filter(status=S.PENDING_PAYMENT).values_list("id", "invoice_id"))
    paid = bill.invoices(*[i for _, i in waiting])
    moved = 0
    for booking_id, invoice_id in waiting:
        if invoice_id in paid and paid[invoice_id].status == "paid":
            with transaction.atomic():
                moved += rental_paid(booking_id=booking_id, invoice_id=invoice_id)
    return moved


def mine(*, customer_user_id: int) -> QuerySet[Booking]:
    return Booking.objects.filter(customer_user_id=customer_user_id).prefetch_related("charges")


def own(*, customer_user_id: int, booking_id: int) -> Booking:
    booking = mine(customer_user_id=customer_user_id).filter(pk=booking_id).first()
    if booking is None:
        raise NotFound("Booking not found.")
    return booking


def listing(*, actor: RequestContext, status: str | None = None, day=None) -> QuerySet[Booking]:
    rows = scope(actor, Booking.objects.prefetch_related("charges"))
    if status:
        rows = rows.filter(status=status)
    if day:
        rows = rows.filter(Q(pickup_at__date=day) | Q(return_at__date=day))
    return rows


def calendar(*, vehicle_id: int, since: datetime, until: datetime) -> list[tuple[datetime, datetime]]:
    """Booked periods of a car (no names): what the booking page greys out."""
    fleet.car(vehicle_id)
    return list(Booking.objects.filter(vehicle_id=vehicle_id, status__in=LIVE, pickup_at__lt=until,
                                       return_at__gt=since).order_by("pickup_at").values_list("pickup_at", "return_at"))
