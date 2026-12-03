"""What driving a rental car costs beyond the day price: the km allowance and its excess fee, and fuel.

Fuel follows the market's usual policies. Full-to-full: the car leaves full and must come back full; each missing
eighth is charged at the car's tank size x today's price of its energy, plus a refuelling service percentage.
Prepaid: a full tank (or charge) is bought with the rental and the car may come back at any level, nothing refunded.
Prices live in FuelPrice (per litre, per kWh for electricity) and are kept by the rental manager.
"""
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from apps.catalog.public import RentalCardDTO, VehicleDTO
from shared.context import RequestContext
from shared.exceptions import NotFound, RuleViolation
from shared.money import money

from ..models import Energy, FuelPolicy, FuelPrice, RentalRate
from .access import ensure_manager

ENERGY_OF_FUEL = {
    "petrol": Energy.PETROL, "hybrid": Energy.PETROL, "mild_hybrid": Energy.PETROL, "plug_in_hybrid": Energy.PETROL,
    "diesel": Energy.DIESEL, "electric": Energy.ELECTRICITY, "lpg": Energy.LPG, "cng": Energy.CNG,
}
EIGHTHS = Decimal(8)


@dataclass(frozen=True)
class DrivingTerms:
    unlimited_km: bool
    km_per_day: int
    extra_km_fee: Decimal
    fuel_policy: str
    energy: str | None
    tank_capacity: Decimal | None  # litres, or kWh for electric cars
    unit_price: Decimal | None  # today's price of a litre / kWh
    fee_per_eighth: Decimal | None  # what each missing eighth costs on a full-to-full rental
    prepaid_price: Decimal | None  # the full tank sold with a prepaid rental
    cost_per_100km: Decimal | None  # an estimate from the car's own consumption


def energy_of(fuel_type: str) -> str | None:
    return ENERGY_OF_FUEL.get(fuel_type)


def price_table() -> dict[str, Decimal]:
    return {row.energy: row.price for row in FuelPrice.objects.all()}


def fuel_prices() -> list[FuelPrice]:
    return list(FuelPrice.objects.order_by("energy"))


@transaction.atomic
def set_fuel_price(*, actor: RequestContext, energy: str, price: Decimal) -> FuelPrice:
    ensure_manager(actor)
    if energy not in Energy.values:
        raise NotFound("Unknown energy.")
    if price <= 0:
        raise RuleViolation("The price must be above zero.")
    return FuelPrice.objects.update_or_create(energy=energy, defaults={"price": price})[0]


def terms(rate: RentalRate, vehicle: VehicleDTO, card: RentalCardDTO | None,
          prices: dict[str, Decimal] | None = None) -> DrivingTerms:
    """The driving terms of one car as a customer reads them before booking (prices passed in for a whole list)."""
    prices = price_table() if prices is None else prices
    energy = energy_of(vehicle.fuel_type)
    unit = prices.get(energy) if energy else None
    tank = rate.tank_capacity
    service = 1 + Decimal(settings.RENTAL_REFUEL_SERVICE_PERCENT) / 100
    per_eighth = money(tank / EIGHTHS * unit * service) if tank and unit else None
    prepaid = money(tank * unit) if tank and unit else None
    consumption = None
    if card is not None:
        consumption = card.energy_consumption_kwh_100km if energy == Energy.ELECTRICITY else card.fuel_consumption_l_100km
    per_100 = money(consumption * unit) if consumption and unit else None
    return DrivingTerms(unlimited_km=rate.unlimited_km, km_per_day=rate.km_per_day, extra_km_fee=rate.extra_km_fee,
                        fuel_policy=rate.fuel_policy, energy=energy, tank_capacity=tank, unit_price=unit,
                        fee_per_eighth=per_eighth, prepaid_price=prepaid, cost_per_100km=per_100)


def check_rate_terms(*, fuel_policy: str, tank_capacity: Decimal | None, fuel_type: str) -> None:
    """A prepaid tank needs a tank size and a price for the car's energy, or there is nothing to sell."""
    if fuel_policy != FuelPolicy.PREPAID:
        return
    energy = energy_of(fuel_type)
    if not tank_capacity:
        raise RuleViolation("Give the tank size (litres, or kWh for an electric car) to sell a prepaid tank.",
                            details={"field": "tank_capacity"})
    if not energy or not FuelPrice.objects.filter(energy=energy).exists():
        raise RuleViolation("Set the price of this car's fuel first.", details={"field": "fuel_policy"})


def prepaid_line(driving: DrivingTerms) -> dict | None:
    """The quote line of a prepaid tank, or None when the rental is full-to-full."""
    if driving.fuel_policy != FuelPolicy.PREPAID or driving.prepaid_price is None:
        return None
    electric = driving.energy == Energy.ELECTRICITY
    return {"kind": "fuel", "label_ar": "شحن كامل مدفوع مسبقاً" if electric else "خزان وقود ممتلئ مدفوع مسبقاً",
            "label_en": "Prepaid full charge" if electric else "Prepaid full tank", "quantity": 1,
            "unit_price": str(driving.prepaid_price), "amount": str(driving.prepaid_price)}


def fuel_fee_per_eighth(driving: DrivingTerms) -> Decimal:
    """What a missing eighth costs on this booking; the flat house rate when the car has no tank size yet."""
    return driving.fee_per_eighth if driving.fee_per_eighth is not None else money(
        Decimal(settings.RENTAL_FUEL_FEE_PER_EIGHTH))
