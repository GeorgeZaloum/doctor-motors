"""The company's cars: adding them, editing their specification and moving them through their life."""
import secrets

from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.branches.public import ensure_branch_offers
from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import Conflict, NotFound, RuleViolation

from ..domain_events import VehiclePriceDropped
from ..models import Feature, InspectionStatus, PriceChange, Vehicle, VehicleStatusChange
from ..vocabulary import VehicleStatus as S
from . import access, specs

SPEC_FIELDS = (
    "trim", "year", "body_type", "condition", "regional_spec", "fuel_type", "transmission", "gears", "drivetrain",
    "engine_capacity_cc", "cylinders", "horsepower", "torque_nm", "battery_kwh", "electric_range_km",
    "fuel_consumption_l_100km", "energy_consumption_kwh_100km", "top_speed_kmh", "acceleration_0_100_s",
    "doors", "seats", "exterior_color", "exterior_color_hex", "interior_color", "interior_material", "mileage_km",
    "previous_owners", "accident_history", "paint_condition", "service_history", "warranty_until", "warranty_km",
    "list_price", "floor_price", "cost_price", "description_ar", "description_en", "plate_number", "is_featured",
    "source", "acquired_on",
)
# Moves staff make by hand. Reserved / sold / rented are set only by the sales and rental flows.
MANUAL_MOVES = {
    S.DRAFT: {S.AVAILABLE, S.RETIRED},
    S.AVAILABLE: {S.DRAFT, S.MAINTENANCE, S.RETIRED},
    S.MAINTENANCE: {S.AVAILABLE, S.DRAFT, S.RETIRED},
}
SERVICE_FOR_USAGE = {"sale": "sales", "rental": "rentals"}


def locked_vehicle(vehicle_id: int) -> Vehicle:
    vehicle = Vehicle.objects.select_for_update().filter(pk=vehicle_id).first()
    if vehicle is None:
        raise NotFound("Vehicle not found.")
    return vehicle


def get(*, vehicle_id: int) -> Vehicle:
    vehicle = (Vehicle.objects.select_related("make", "model").prefetch_related("features", "photos")
               .filter(pk=vehicle_id).first())
    if vehicle is None:
        raise NotFound("Vehicle not found.")
    return vehicle


def get_many(*, vehicle_ids) -> list[Vehicle]:
    return list(Vehicle.objects.select_related("make", "model").filter(pk__in=set(vehicle_ids)))


def rental_fleet(*, vehicle_ids) -> list[Vehicle]:
    """These cars if they belong to the rental fleet, with their photos (one query for all of them)."""
    return list(Vehicle.objects.filter(pk__in=set(vehicle_ids), usage="rental").prefetch_related("photos"))


def _spec_of(vehicle: Vehicle) -> dict:
    return {name: getattr(vehicle, name) for name in SPEC_FIELDS}


def _set_features(vehicle: Vehicle, feature_codes: list[str] | None) -> None:
    if feature_codes is None:
        return
    found = list(Feature.objects.filter(code__in=set(feature_codes)))
    if len(found) != len(set(feature_codes)):
        raise RuleViolation("Unknown feature.", details={"known": [f.code for f in found]})
    vehicle.features.set(found)


@transaction.atomic
def create(*, actor: RequestContext, usage: str, branch_id: int, make_id: int, model_id: int, vin: str,
           features: list[str] | None = None, extra_specs: list[dict] | None = None, **fields) -> Vehicle:
    access.ensure_can_create(actor, usage=usage, branch_id=branch_id)
    return _add(usage=usage, branch_id=branch_id, make_id=make_id, model_id=model_id, vin=vin, features=features,
                extra_specs=extra_specs, by_user_id=actor.user_id, **fields)


def _add(*, usage: str, branch_id: int, make_id: int, model_id: int, vin: str, features: list[str] | None,
         extra_specs: list[dict] | None, by_user_id: int | None, **fields) -> Vehicle:
    ensure_branch_offers(branch_id=branch_id, service=SERVICE_FOR_USAGE[usage])
    specs.check_model(make_id=make_id, model_id=model_id)
    values = {name: fields[name] for name in SPEC_FIELDS if name in fields}
    specs.check(values)
    if values.get("condition") == "certified":
        raise RuleViolation("A car becomes certified by passing the Doctor Check.", details={"field": "condition"})
    vehicle = Vehicle(usage=usage, branch_id=branch_id, make_id=make_id, model_id=model_id,
                      vin=specs.clean_vin(vin, values["year"]), created_by_user_id=by_user_id,
                      extra_specs=specs.clean_extra_specs(extra_specs or []), **values)
    if Vehicle.objects.filter(vin=vehicle.vin).exists():
        raise Conflict("A car with this VIN is already in the system.")
    _save_with_stock_number(vehicle)
    _set_features(vehicle, features)
    if vehicle.list_price is not None:
        PriceChange.objects.create(vehicle=vehicle, old_price=None, new_price=vehicle.list_price, by_user_id=by_user_id)
    return vehicle


@transaction.atomic
def register_acquired(*, branch_id: int, make_id: int, model_id: int, vin: str, source: str, cost_price,
                      by_user_id: int, **fields) -> Vehicle:
    """A car the company has just bought from a person (or taken in trade): it enters the sale stock as a draft,
    to be inspected, photographed and priced like any other."""
    fields.update(condition="used", source=source, cost_price=cost_price, acquired_on=timezone.localdate())
    return _add(usage="sale", branch_id=branch_id, make_id=make_id, model_id=model_id, vin=vin, features=None,
                extra_specs=None, by_user_id=by_user_id, **fields)


def market_prices(*, model_id: int, year_from: int, year_to: int) -> list:
    """List prices of comparable cars we have for sale or sold (newest first), for valuations."""
    return list(Vehicle.objects.filter(model_id=model_id, year__gte=year_from, year__lte=year_to, usage="sale",
                                       list_price__isnull=False, status__in=("available", "reserved", "sold"))
                .order_by("-updated_at").values_list("list_price", flat=True)[:50])


def _save_with_stock_number(vehicle: Vehicle) -> None:
    for _ in range(5):
        vehicle.stock_number = f"DM-{secrets.token_hex(4).upper()}"
        try:
            with transaction.atomic():
                vehicle.save()
            return
        except IntegrityError:
            if Vehicle.objects.filter(vin=vehicle.vin).exists():
                raise Conflict("A car with this VIN is already in the system.") from None
    raise Conflict("Could not allocate a stock number. Try again.")


@transaction.atomic
def update(*, actor: RequestContext, vehicle_id: int, features: list[str] | None = None,
           extra_specs: list[dict] | None = None, model_id: int | None = None, **fields) -> Vehicle:
    vehicle = locked_vehicle(vehicle_id)
    access.ensure_can_manage(actor, vehicle)
    if vehicle.status in (S.SOLD, S.RETIRED):
        raise RuleViolation("A sold or retired car can no longer be edited.")
    if fields.get("condition") == "certified" and vehicle.condition != "certified":
        raise RuleViolation("A car becomes certified by passing the Doctor Check.", details={"field": "condition"})
    if model_id is not None:
        specs.check_model(make_id=vehicle.make_id, model_id=model_id)
        vehicle.model_id = model_id
    old_price = vehicle.list_price
    for name in SPEC_FIELDS:
        if name in fields:
            setattr(vehicle, name, fields[name])
    specs.check(_spec_of(vehicle))
    if extra_specs is not None:
        vehicle.extra_specs = specs.clean_extra_specs(extra_specs)
    vehicle.save()
    _set_features(vehicle, features)
    if vehicle.list_price is not None and vehicle.list_price != old_price:
        PriceChange.objects.create(vehicle=vehicle, old_price=old_price, new_price=vehicle.list_price,
                                   by_user_id=actor.user_id)
        if old_price is not None and vehicle.list_price < old_price and vehicle.status == S.AVAILABLE:
            publish(VehiclePriceDropped(vehicle_id=vehicle.id, old_price=old_price, new_price=vehicle.list_price))
    return vehicle


def record_move(vehicle: Vehicle, to_status: str, *, by_user_id: int | None, reason: str = "") -> None:
    VehicleStatusChange.objects.create(vehicle=vehicle, from_status=vehicle.status, to_status=to_status,
                                       by_user_id=by_user_id, reason=reason[:200])
    vehicle.status = to_status


def _ready_to_list(vehicle: Vehicle) -> None:
    missing = []
    if not vehicle.photos.exists():
        missing.append("photos")
    if vehicle.usage == "sale" and vehicle.list_price is None:
        missing.append("list_price")
    if vehicle.condition != "new" and not vehicle.inspections.filter(status=InspectionStatus.COMPLETED).exists():
        missing.append("doctor_check")
    if missing:
        raise RuleViolation("The car is not ready to be listed.", details={"missing": missing})


@transaction.atomic
def move(*, actor: RequestContext, vehicle_id: int, to_status: str, reason: str = "") -> Vehicle:
    vehicle = locked_vehicle(vehicle_id)
    access.ensure_can_manage(actor, vehicle)
    if to_status not in MANUAL_MOVES.get(vehicle.status, set()):
        raise RuleViolation(f"A car that is {vehicle.status} cannot be moved to {to_status} by hand.")
    if to_status == S.AVAILABLE:
        _ready_to_list(vehicle)
        vehicle.listed_at = vehicle.listed_at or timezone.now()
    record_move(vehicle, to_status, by_user_id=actor.user_id, reason=reason)
    vehicle.save(update_fields=["status", "listed_at", "updated_at"])
    return vehicle


def staff_listing(*, usage: str | None = None, status: str | None = None, branch_id: int | None = None,
                  search: str | None = None) -> QuerySet[Vehicle]:
    rows = Vehicle.objects.select_related("make", "model").prefetch_related("photos")
    if usage:
        rows = rows.filter(usage=usage)
    if status:
        rows = rows.filter(status=status)
    if branch_id is not None:
        rows = rows.filter(branch_id=branch_id)
    if search:
        term = search.strip()
        rows = rows.filter(Q(vin__icontains=term) | Q(stock_number__icontains=term) | Q(plate_number__icontains=term)
                           | Q(model__name_en__icontains=term) | Q(model__name_ar__icontains=term)
                           | Q(make__name_en__icontains=term) | Q(make__name_ar__icontains=term))
    return rows.order_by("-created_at", "-id")


def history(*, vehicle_id: int) -> tuple[list[VehicleStatusChange], list[PriceChange]]:
    get(vehicle_id=vehicle_id)
    return (list(VehicleStatusChange.objects.filter(vehicle_id=vehicle_id)),
            list(PriceChange.objects.filter(vehicle_id=vehicle_id)))
