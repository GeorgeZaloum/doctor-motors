from collections.abc import Iterable
from decimal import Decimal

from .. import vocabulary
from ..services import holds, reference, search, summary, vehicles
from .dtos import RentalCardDTO, ShowroomCardDTO, VehicleDTO


def ensure_make_and_model(*, make_id: int | None, model_id: int | None) -> None:
    """Raises NotFound for an unknown make, or a model that is not of that make."""
    reference.ensure_make_and_model(make_id=make_id, model_id=model_id)


def is_known_option(*, kind: str, value: str) -> bool:
    """Whether `value` is one of the catalog's choices of `kind` (body_types, fuel_types, conditions ...)."""
    return value in {row[0] for row in vocabulary.OPTIONS.get(kind, [])}


def market_prices(*, model_id: int, year_from: int, year_to: int) -> list[Decimal]:
    """List prices of comparable cars the company has listed or sold - for valuations."""
    return vehicles.market_prices(model_id=model_id, year_from=year_from, year_to=year_to)


def register_acquired_vehicle(*, branch_id: int, make_id: int, model_id: int, vin: str, year: int, body_type: str,
                              fuel_type: str, transmission: str, drivetrain: str, exterior_color: str,
                              mileage_km: int, cost_price: Decimal, source: str, by_user_id: int,
                              trim: str = "", engine_capacity_cc: int | None = None,
                              battery_kwh: Decimal | None = None, accident_history: str = "none",
                              regional_spec: str = "") -> int:
    """Add a car the company just bought to the sale stock as a draft. Returns its vehicle id.
    Raises RuleViolation / Conflict / NotFound when the specification, VIN or branch is not acceptable."""
    vehicle = vehicles.register_acquired(
        branch_id=branch_id, make_id=make_id, model_id=model_id, vin=vin, source=source, cost_price=cost_price,
        by_user_id=by_user_id, year=year, body_type=body_type, fuel_type=fuel_type, transmission=transmission,
        drivetrain=drivetrain, exterior_color=exterior_color, mileage_km=mileage_km, trim=trim,
        engine_capacity_cc=engine_capacity_cc, battery_kwh=battery_kwh, accident_history=accident_history,
        regional_spec=regional_spec,
    )
    return vehicle.id


def _dto(vehicle) -> VehicleDTO:
    title_ar = f"{vehicle.make.name_ar} {vehicle.model.name_ar} {vehicle.year}"
    title_en = f"{vehicle.make.name_en} {vehicle.model.name_en} {vehicle.year}"
    return VehicleDTO(id=vehicle.id, stock_number=vehicle.stock_number, usage=vehicle.usage, status=vehicle.status,
                      branch_id=vehicle.branch_id, make_id=vehicle.make_id, model_id=vehicle.model_id,
                      title_ar=title_ar, title_en=title_en, year=vehicle.year, body_type=vehicle.body_type,
                      fuel_type=vehicle.fuel_type, condition=vehicle.condition, list_price=vehicle.list_price,
                      floor_price=vehicle.floor_price, vin_tail=vehicle.vin[-6:], hold_key=vehicle.hold_key)


def get_vehicle(*, vehicle_id: int) -> VehicleDTO:
    """Raises NotFound for an unknown id."""
    return _dto(vehicles.get(vehicle_id=vehicle_id))


def get_vehicles_by_ids(*, vehicle_ids: Iterable[int]) -> dict[int, VehicleDTO]:
    return {vehicle.id: _dto(vehicle) for vehicle in vehicles.get_many(vehicle_ids=vehicle_ids)}


def _card(vehicle) -> ShowroomCardDTO:
    photos = list(vehicle.photos.all())
    return ShowroomCardDTO(
        id=vehicle.id, make_id=vehicle.make_id, model_id=vehicle.model_id, branch_id=vehicle.branch_id,
        title_ar=f"{vehicle.make.name_ar} {vehicle.model.name_ar} {vehicle.year}",
        title_en=f"{vehicle.make.name_en} {vehicle.model.name_en} {vehicle.year}",
        make_ar=vehicle.make.name_ar, make_en=vehicle.make.name_en, model_ar=vehicle.model.name_ar,
        model_en=vehicle.model.name_en, trim=vehicle.trim, year=vehicle.year, body_type=vehicle.body_type,
        fuel_type=vehicle.fuel_type, transmission=vehicle.transmission, condition=vehicle.condition,
        mileage_km=vehicle.mileage_km, exterior_color=vehicle.exterior_color, status=vehicle.status,
        list_price=vehicle.list_price, cover_photo=photos[0].image.url if photos else None,
        doctor_score=getattr(vehicle, "doctor_score", None), doctor_grade=getattr(vehicle, "doctor_grade", None))


def get_showroom_cards(*, vehicle_ids: Iterable[int]) -> dict[int, ShowroomCardDTO]:
    """Public card data for those of these cars that are listed in the showroom now. Unlisted ids are absent."""
    return {vehicle.id: _card(vehicle) for vehicle in search.public_cards(vehicle_ids=vehicle_ids)}


def get_rental_cards(*, vehicle_ids: Iterable[int], max_photos: int = 4) -> dict[int, RentalCardDTO]:
    """Photos and renter-facing specs of rental-fleet cars, in one batch. Ids outside the fleet are absent."""
    return {vehicle.id: RentalCardDTO(
        id=vehicle.id, trim=vehicle.trim, transmission=vehicle.transmission, seats=vehicle.seats, doors=vehicle.doors,
        exterior_color=vehicle.exterior_color,
        photos=tuple(photo.image.url for photo in list(vehicle.photos.all())[:max_photos]),
        fuel_consumption_l_100km=vehicle.fuel_consumption_l_100km,
        energy_consumption_kwh_100km=vehicle.energy_consumption_kwh_100km, battery_kwh=vehicle.battery_kwh)
        for vehicle in vehicles.rental_fleet(vehicle_ids=vehicle_ids)}


def reserve_vehicle(*, vehicle_id: int, hold_key: str) -> None:
    """Available -> reserved for `hold_key` (e.g. "reservation:7"). Raises Conflict if someone else has it."""
    holds.reserve(vehicle_id=vehicle_id, hold_key=hold_key)


def hand_over_vehicle(*, vehicle_id: int, from_key: str, to_key: str) -> None:
    """Pass a reserved car from one holder to another (a reservation becomes a deal)."""
    holds.hand_over(vehicle_id=vehicle_id, from_key=from_key, to_key=to_key)


def release_vehicle(*, vehicle_id: int, hold_key: str) -> None:
    """Back on sale, if `hold_key` still holds it (safe to repeat)."""
    holds.release(vehicle_id=vehicle_id, hold_key=hold_key)


def mark_vehicle_sold(*, vehicle_id: int, hold_key: str) -> None:
    """Reserved by `hold_key` -> sold (safe to repeat)."""
    holds.mark_sold(vehicle_id=vehicle_id, hold_key=hold_key)


def rent_out_vehicle(*, vehicle_id: int, hold_key: str) -> None:
    """A rental car is handed to its customer (available -> rented). Raises Conflict if it cannot go out."""
    holds.rent_out(vehicle_id=vehicle_id, hold_key=hold_key)


def take_back_vehicle(*, vehicle_id: int, hold_key: str, branch_id: int, mileage_km: int) -> None:
    """The rental car is back at `branch_id` with `mileage_km` on the clock (safe to repeat)."""
    holds.take_back(vehicle_id=vehicle_id, hold_key=hold_key, branch_id=branch_id, mileage_km=mileage_km)


def stock_summary(*, branch_id: int | None = None) -> dict[str, object]:
    """Cars for sale, reserved, drafts, aging, stock value, rental fleet size, rented now, in maintenance."""
    return summary.stock(branch_id=branch_id)
