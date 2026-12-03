"""The bookable fleet as a customer browses it: each car's prices, photos and specs, and - for a chosen
pickup and return - whether it is free for the whole stay. One query per kind of data, whatever the fleet size."""
from dataclasses import dataclass
from datetime import datetime

from apps.catalog.public import RentalCardDTO, VehicleDTO, get_rental_cards
from shared.exceptions import RuleViolation

from ..models import Booking, RentalRate
from . import driving, fleet
from .driving import DrivingTerms
from .bookings import LIVE

MAX_WINDOW_DAYS = 120


@dataclass(frozen=True)
class FleetOffer:
    rate: RentalRate
    vehicle: VehicleDTO
    card: RentalCardDTO | None
    available: bool | None  # None when no dates were asked for
    driving: DrivingTerms | None = None


def busy_vehicle_ids(*, vehicle_ids, since: datetime, until: datetime) -> set[int]:
    """Cars with a live booking overlapping [since, until)."""
    return set(Booking.objects.filter(vehicle_id__in=set(vehicle_ids), status__in=LIVE, pickup_at__lt=until,
                                      return_at__gt=since).values_list("vehicle_id", flat=True))


def offers(*, branch_id: int | None = None, since: datetime | None = None,
           until: datetime | None = None) -> list[FleetOffer]:
    if (since is None) != (until is None):
        raise RuleViolation("Give both the pickup and the return time, or neither.")
    if since is not None and (until <= since or (until - since).days > MAX_WINDOW_DAYS):
        raise RuleViolation("The return is after the pickup, within a few months.")
    rows = fleet.bookable_rates(branch_id=branch_id)
    ids = [vehicle.id for _rate, vehicle in rows]
    cards = get_rental_cards(vehicle_ids=ids)
    busy = busy_vehicle_ids(vehicle_ids=ids, since=since, until=until) if since is not None else set()
    prices = driving.price_table()
    return [FleetOffer(rate=rate, vehicle=vehicle, card=cards.get(vehicle.id),
                       available=None if since is None else vehicle.id not in busy,
                       driving=driving.terms(rate, vehicle, cards.get(vehicle.id), prices))
            for rate, vehicle in rows]
