"""The rental counter: handing the keys over and taking the car back.

Check-out needs a paid rental, a paid deposit and a checked driving license, and records the car's condition.
Check-in records it again and works out what is owed: kilometres over the allowance, late hours past the grace
time, missing fuel and any damage the agent found. That is kept from the deposit; what the deposit does not cover
is invoiced; the rest of the deposit goes back to the customer.
"""
import math
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.identity.public import has_verified_license
from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import NotFound, RuleViolation
from shared.money import ZERO, money
from shared.uploads import clean_image

from ..public.events import RentalReturned
from ..models import (Booking, BookingStatus as S, ChargeKind, ConditionPhoto, ConditionReport, FuelPolicy, RentalCharge,
                      Stage)
from . import fleet
from . import money as bill
from .bookings import SOURCE, scope

EARLIEST_PICKUP_HOURS = 2
MAX_PHOTOS = 20


def hold_key(booking_id: int) -> str:
    return f"{SOURCE}:{booking_id}"


def _locked(actor: RequestContext, booking_id: int) -> Booking:
    booking = scope(actor, Booking.objects.select_for_update()).filter(pk=booking_id).first()
    if booking is None:
        raise NotFound("Booking not found.")
    return booking


@transaction.atomic
def check_out(*, actor: RequestContext, booking_id: int, odometer_km: int, fuel_eighths: int,
              damage_notes: str = "") -> Booking:
    booking = _locked(actor, booking_id)
    if booking.status != S.CONFIRMED:
        raise RuleViolation("Only a confirmed (paid) booking can be checked out.")
    if actor.branch_id not in (None, booking.pickup_branch_id):
        raise NotFound("Booking not found.")
    if (booking.pickup_at - timezone.now()).total_seconds() > EARLIEST_PICKUP_HOURS * 3600:
        raise RuleViolation("It is too early to hand this car over.")
    if booking.deposit > ZERO and bill.deposit_state(booking) != "held":
        raise RuleViolation("The security deposit is not paid yet.")
    if not has_verified_license(user_id=booking.customer_user_id):
        raise RuleViolation("Check the customer's driving license first.")
    ConditionReport.objects.create(booking=booking, stage=Stage.CHECK_OUT, odometer_km=odometer_km,
                                   fuel_eighths=fuel_eighths, damage_notes=damage_notes, by_user_id=actor.user_id)
    fleet.hand_out(booking.vehicle_id, hold_key(booking.id))
    booking.status, booking.checked_out_at = S.ACTIVE, timezone.now()
    booking.save(update_fields=["status", "checked_out_at", "updated_at"])
    return booking


def _charges(booking: Booking, out: ConditionReport, odometer_km: int, fuel_eighths: int,
             damage: Decimal, damage_note: str) -> list[tuple[str, Decimal, str]]:
    found = []
    extra_km = 0 if booking.unlimited_km else max(0, odometer_km - out.odometer_km - booking.km_included)
    if extra_km and booking.extra_km_fee:
        found.append((ChargeKind.EXTRA_KM, money(extra_km * booking.extra_km_fee), f"{extra_km} km over the allowance"))
    late_seconds = (timezone.now() - booking.return_at).total_seconds() - settings.RENTAL_LATE_GRACE_MINUTES * 60
    if late_seconds > 0 and booking.late_hour_fee:
        hours = math.ceil(late_seconds / 3600)
        days, rest = divmod(hours, 24)
        amount = days * booking.daily_rate + min(rest * booking.late_hour_fee, booking.daily_rate)
        found.append((ChargeKind.LATE_RETURN, money(amount), f"{hours} hour(s) late"))
    missing = 0 if booking.fuel_policy == FuelPolicy.PREPAID else max(0, out.fuel_eighths - fuel_eighths)
    if missing:
        per_eighth = booking.fuel_fee_per_eighth or Decimal(settings.RENTAL_FUEL_FEE_PER_EIGHTH)
        found.append((ChargeKind.FUEL, money(missing * per_eighth), f"{missing}/8 tank missing"))
    if damage > ZERO:
        if not damage_note.strip():
            raise RuleViolation("Describe the damage you are charging for.")
        found.append((ChargeKind.DAMAGE, money(damage), damage_note.strip()[:200]))
    return found


LINE_KIND = {ChargeKind.EXTRA_KM: "extra_km", ChargeKind.LATE_RETURN: "late_return", ChargeKind.FUEL: "fuel",
             ChargeKind.DAMAGE: "damage", ChargeKind.CLEANING: "fee"}


def _beyond_deposit(charges: list[tuple[str, Decimal, str]], kept: Decimal) -> list[tuple[str, Decimal, str]]:
    """What the deposit did not cover, charge by charge (the deposit pays the first ones)."""
    left, uncovered = kept, []
    for kind, amount, text in charges:
        covered = min(amount, left)
        left -= covered
        if amount - covered > ZERO:
            uncovered.append((kind, amount - covered, text))
    return uncovered


@transaction.atomic
def check_in(*, actor: RequestContext, booking_id: int, odometer_km: int, fuel_eighths: int,
             damage_amount: Decimal = ZERO, damage_notes: str = "") -> Booking:
    booking = _locked(actor, booking_id)
    if booking.status != S.ACTIVE:
        raise RuleViolation("Only a car that is out can be checked in.")
    if actor.branch_id not in (None, booking.return_branch_id):
        raise NotFound("Booking not found.")
    out = booking.reports.get(stage=Stage.CHECK_OUT)
    if odometer_km < out.odometer_km:
        raise RuleViolation("The odometer cannot go backwards.")
    ConditionReport.objects.create(booking=booking, stage=Stage.CHECK_IN, odometer_km=odometer_km,
                                   fuel_eighths=fuel_eighths, damage_notes=damage_notes, by_user_id=actor.user_id)
    charges = _charges(booking, out, odometer_km, fuel_eighths, damage_amount, damage_notes)
    RentalCharge.objects.bulk_create([RentalCharge(booking=booking, kind=k, amount=a, description=d)
                                      for k, a, d in charges])
    owed = money(sum((amount for _, amount, _ in charges), ZERO))
    kept = ZERO
    if booking.deposit > ZERO:
        kept = bill.settle_deposit(booking, min(owed, booking.deposit), "; ".join(d for _, _, d in charges))
    uncovered = _beyond_deposit(charges, kept)
    if uncovered:
        booking.charges_invoice_id = bill.bill_charges(booking, [(LINE_KIND[kind], text, amount)
                                                                 for kind, amount, text in uncovered])
    fleet.take_back(booking.vehicle_id, hold_key(booking.id), booking.return_branch_id, odometer_km)
    booking.status, booking.checked_in_at = S.COMPLETED, timezone.now()
    booking.save(update_fields=["status", "checked_in_at", "charges_invoice_id", "updated_at"])
    publish(RentalReturned(booking_id=booking.id, customer_user_id=booking.customer_user_id, charges_total=owed))
    return booking


@transaction.atomic
def add_photo(*, actor: RequestContext, booking_id: int, stage: str, upload, caption: str = "") -> ConditionPhoto:
    booking = _locked(actor, booking_id)
    report = booking.reports.filter(stage=stage).first()
    if report is None:
        raise NotFound("Record the condition first.")
    if report.photos.count() >= MAX_PHOTOS:
        raise RuleViolation(f"At most {MAX_PHOTOS} photos per inspection.")
    return ConditionPhoto.objects.create(report=report, image=clean_image(upload), caption=caption[:120])
