"""Every question sales asks the catalog goes through here: the car's facts and its hold.

One place for the dependency on catalog, so the rest of sales speaks in its own terms (a deal holds a car,
a reservation hands it to a deal) and a change in catalog's contract is absorbed in one file.
"""
from apps.catalog.public import (
    VehicleDTO,
    get_vehicle,
    hand_over_vehicle,
    mark_vehicle_sold,
    release_vehicle,
    reserve_vehicle,
)
from shared.exceptions import NotFound, RuleViolation


def car(vehicle_id: int) -> VehicleDTO:
    return get_vehicle(vehicle_id=vehicle_id)


def car_on_sale(vehicle_id: int, *, statuses: tuple[str, ...] = ("available",)) -> VehicleDTO:
    """A car of the sale stock, with a price, in one of `statuses` - or NotFound / RuleViolation."""
    vehicle = car(vehicle_id)
    if vehicle.usage != "sale":
        raise NotFound("Vehicle not found.")
    if vehicle.status not in statuses or vehicle.list_price is None:
        raise RuleViolation("This car is not available for this.", details={"status": vehicle.status})
    return vehicle


def hold(vehicle_id: int, key: str) -> None:
    reserve_vehicle(vehicle_id=vehicle_id, hold_key=key)


def pass_hold(vehicle_id: int, from_key: str, to_key: str) -> None:
    hand_over_vehicle(vehicle_id=vehicle_id, from_key=from_key, to_key=to_key)


def let_go(vehicle_id: int, key: str) -> None:
    release_vehicle(vehicle_id=vehicle_id, hold_key=key)


def sold(vehicle_id: int, key: str) -> None:
    mark_vehicle_sold(vehicle_id=vehicle_id, hold_key=key)
