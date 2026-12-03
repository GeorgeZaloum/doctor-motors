"""The rental fleet's price cards, extras and seasons - and every question rentals asks the catalog."""
from decimal import Decimal

from django.db import transaction
from django.db.models import QuerySet

from apps.catalog.public import (
    VehicleDTO,
    get_vehicle,
    get_vehicles_by_ids,
    rent_out_vehicle,
    take_back_vehicle,
)
from shared.context import RequestContext
from shared.exceptions import Conflict, NotFound, RuleViolation

from ..models import Extra, RentalRate, Season
from . import driving
from .access import ensure_manager

FLEET_STATUSES = ("available", "rented")


def car(vehicle_id: int) -> VehicleDTO:
    vehicle = get_vehicle(vehicle_id=vehicle_id)
    if vehicle.usage != "rental":
        raise NotFound("Vehicle not found.")
    return vehicle


def cars(vehicle_ids) -> dict[int, VehicleDTO]:
    return get_vehicles_by_ids(vehicle_ids=vehicle_ids)


def hand_out(vehicle_id: int, key: str) -> None:
    rent_out_vehicle(vehicle_id=vehicle_id, hold_key=key)


def take_back(vehicle_id: int, key: str, branch_id: int, mileage_km: int) -> None:
    take_back_vehicle(vehicle_id=vehicle_id, hold_key=key, branch_id=branch_id, mileage_km=mileage_km)


@transaction.atomic
def set_rate(*, actor: RequestContext, vehicle_id: int, daily: Decimal, weekly_daily: Decimal,
             monthly_daily: Decimal, deposit: Decimal, **extra) -> RentalRate:
    ensure_manager(actor)
    vehicle = car(vehicle_id)
    if actor.branch_id is not None and vehicle.branch_id != actor.branch_id:
        raise NotFound("Vehicle not found.")
    if not daily >= weekly_daily >= monthly_daily > 0:
        raise RuleViolation("Longer rentals cost the same or less per day (daily >= weekly >= monthly > 0).")
    driving.check_rate_terms(fuel_policy=extra.get("fuel_policy", "full_to_full"),
                             tank_capacity=extra.get("tank_capacity"), fuel_type=vehicle.fuel_type)
    return RentalRate.objects.update_or_create(vehicle_id=vehicle_id, defaults={
        "daily": daily, "weekly_daily": weekly_daily, "monthly_daily": monthly_daily, "deposit": deposit, **extra})[0]


def bookable_rates(*, branch_id: int | None = None) -> list[tuple[RentalRate, VehicleDTO]]:
    """The fleet a customer can book: priced, bookable, in service (not drafts, repairs or retired)."""
    rates = list(RentalRate.objects.filter(is_bookable=True))
    found = cars([rate.vehicle_id for rate in rates])
    rows = [(rate, found[rate.vehicle_id]) for rate in rates
            if rate.vehicle_id in found and found[rate.vehicle_id].status in FLEET_STATUSES]
    if branch_id is not None:
        rows = [(rate, vehicle) for rate, vehicle in rows if vehicle.branch_id == branch_id]
    return rows


def locked_rate(vehicle_id: int) -> RentalRate:
    rate = RentalRate.objects.select_for_update().filter(vehicle_id=vehicle_id, is_bookable=True).first()
    if rate is None:
        raise NotFound("This car cannot be booked.")
    return rate


def rate_of(vehicle_id: int) -> RentalRate:
    rate = RentalRate.objects.filter(vehicle_id=vehicle_id, is_bookable=True).first()
    if rate is None:
        raise NotFound("This car cannot be booked.")
    return rate


@transaction.atomic
def add_extra(*, actor: RequestContext, code: str, **fields) -> Extra:
    ensure_manager(actor)
    if Extra.objects.filter(code=code).exists():
        raise Conflict("This extra already exists.")
    return Extra.objects.create(code=code, **fields)


def extras() -> QuerySet[Extra]:
    return Extra.objects.filter(is_active=True)


@transaction.atomic
def add_season(*, actor: RequestContext, starts_on, ends_on, percent: Decimal, **names) -> Season:
    ensure_manager(actor)
    if ends_on < starts_on or not Decimal(-50) <= percent <= Decimal(100):
        raise RuleViolation("A season ends after it starts and changes prices by -50 % to +100 %.")
    if Season.objects.filter(starts_on__lte=ends_on, ends_on__gte=starts_on).exists():
        raise Conflict("Seasons may not overlap.")
    return Season.objects.create(starts_on=starts_on, ends_on=ends_on, percent=percent, **names)


def seasons() -> QuerySet[Season]:
    return Season.objects.all()
