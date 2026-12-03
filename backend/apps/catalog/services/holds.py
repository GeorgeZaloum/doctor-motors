"""Holding a car for a flow: reserved for a customer, sold, rented out. Only the holder that took a car moves it
on, so a sale cannot release a car a rental holds, and two flows can never take the same car."""
from django.db import transaction
from django.utils import timezone

from shared.exceptions import Conflict, NotFound, RuleViolation

from ..vocabulary import VehicleStatus as S
from .vehicles import locked_vehicle, record_move


def _holder_check(vehicle, hold_key: str) -> None:
    if vehicle.hold_key != hold_key:
        raise Conflict("This car is held by something else.")


@transaction.atomic
def reserve(*, vehicle_id: int, hold_key: str, usage: str = "sale") -> None:
    """Available -> reserved for `hold_key`. Taking it again with the same key is a no-op."""
    vehicle = locked_vehicle(vehicle_id)
    if vehicle.usage != usage:
        raise NotFound("Vehicle not found.")
    if vehicle.status == S.RESERVED and vehicle.hold_key == hold_key:
        return
    if vehicle.status != S.AVAILABLE:
        raise Conflict("This car is not available any more.", details={"status": vehicle.status})
    record_move(vehicle, S.RESERVED, by_user_id=None, reason=hold_key)
    vehicle.hold_key = hold_key
    vehicle.save(update_fields=["status", "hold_key", "updated_at"])


@transaction.atomic
def hand_over(*, vehicle_id: int, from_key: str, to_key: str) -> None:
    """A reservation becomes a deal: the same car, a new holder."""
    vehicle = locked_vehicle(vehicle_id)
    if vehicle.status == S.RESERVED and vehicle.hold_key == to_key:
        return
    _holder_check(vehicle, from_key)
    vehicle.hold_key = to_key
    vehicle.save(update_fields=["hold_key", "updated_at"])


@transaction.atomic
def release(*, vehicle_id: int, hold_key: str) -> None:
    """Back on sale. Releasing a car this holder no longer holds is a no-op (safe to repeat)."""
    vehicle = locked_vehicle(vehicle_id)
    if vehicle.hold_key != hold_key or vehicle.status not in (S.RESERVED, S.SOLD, S.RENTED):
        return
    record_move(vehicle, S.AVAILABLE, by_user_id=None, reason=f"released by {hold_key}")
    vehicle.hold_key, vehicle.sold_at = "", None
    vehicle.save(update_fields=["status", "hold_key", "sold_at", "updated_at"])


@transaction.atomic
def mark_sold(*, vehicle_id: int, hold_key: str) -> None:
    vehicle = locked_vehicle(vehicle_id)
    if vehicle.status == S.SOLD and vehicle.hold_key == hold_key:
        return
    _holder_check(vehicle, hold_key)
    if vehicle.status != S.RESERVED:
        raise RuleViolation("Only a reserved car can be sold.")
    record_move(vehicle, S.SOLD, by_user_id=None, reason=hold_key)
    vehicle.sold_at = timezone.now()
    vehicle.save(update_fields=["status", "sold_at", "updated_at"])


@transaction.atomic
def rent_out(*, vehicle_id: int, hold_key: str) -> None:
    """A rental car leaves with its customer: available -> rented. Same holder again: no-op."""
    vehicle = locked_vehicle(vehicle_id)
    if vehicle.usage != "rental":
        raise NotFound("Vehicle not found.")
    if vehicle.status == S.RENTED and vehicle.hold_key == hold_key:
        return
    if vehicle.status != S.AVAILABLE:
        raise Conflict("This car cannot go out now.", details={"status": vehicle.status})
    record_move(vehicle, S.RENTED, by_user_id=None, reason=hold_key)
    vehicle.hold_key = hold_key
    vehicle.save(update_fields=["status", "hold_key", "updated_at"])


@transaction.atomic
def take_back(*, vehicle_id: int, hold_key: str, branch_id: int, mileage_km: int) -> None:
    """The car is back - possibly at another branch (one-way rental): rented -> available there."""
    vehicle = locked_vehicle(vehicle_id)
    if vehicle.status != S.RENTED or vehicle.hold_key != hold_key:
        return
    record_move(vehicle, S.AVAILABLE, by_user_id=None, reason=f"returned, {hold_key}")
    vehicle.hold_key, vehicle.branch_id = "", branch_id
    vehicle.mileage_km = max(vehicle.mileage_km, mileage_km)
    vehicle.save(update_fields=["status", "hold_key", "branch_id", "mileage_km", "updated_at"])
