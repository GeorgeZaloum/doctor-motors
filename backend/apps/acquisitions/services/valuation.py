"""Instant valuation: what we would roughly pay for a car, before anyone has seen it.

Retail value = the median list price of comparable cars in our own stock (same model, year +/- 1); when there
are none, the manager's reference table (with 10 % a year for a missing year); when neither, no estimate.
It is then adjusted for mileage against 15,000 km a year, the owner's own description of the condition and
the accident history, and reduced by our buying margin. The range is +/- 5 %, rounded to 50.
"""
import statistics
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import transaction

from apps.catalog.public import ensure_make_and_model, market_prices
from shared.exceptions import RuleViolation
from shared.money import money

from ..models import ValuationBase

KM_PER_YEAR = 15_000
CONDITION = {"excellent": Decimal("1.00"), "good": Decimal("0.93"), "fair": Decimal("0.85"), "poor": Decimal("0.70")}
ACCIDENT = {"none": Decimal("1.00"), "minor": Decimal("0.95"), "moderate": Decimal("0.88"), "major": Decimal("0.70")}
YEARLY_DEPRECIATION = Decimal("0.10")


@dataclass(frozen=True)
class Estimate:
    low: Decimal | None
    high: Decimal | None
    basis: str  # market | table | none


def _retail(model_id: int, year: int) -> tuple[Decimal | None, str]:
    prices = market_prices(model_id=model_id, year_from=year - 1, year_to=year + 1)
    if len(prices) >= 2:
        return Decimal(statistics.median(prices)), "market"
    exact = ValuationBase.objects.filter(model_id=model_id, year=year).first()
    if exact is not None:
        return exact.retail_value, "table"
    nearest = ValuationBase.objects.filter(model_id=model_id, year__gt=year).order_by("year").first()
    if nearest is not None:
        years = nearest.year - year
        return nearest.retail_value * (1 - YEARLY_DEPRECIATION) ** years, "table"
    return None, "none"


def _mileage_factor(year: int, mileage_km: int) -> Decimal:
    age = max(1, date.today().year - year)
    difference = (mileage_km - KM_PER_YEAR * age) / 10_000
    percent = max(-25, -2 * difference) if difference > 0 else min(5, -1 * difference)
    return Decimal(1) + Decimal(str(round(percent, 2))) / 100


def _round50(value: Decimal) -> Decimal:
    return money((value / 50).quantize(Decimal(1), rounding=ROUND_HALF_UP) * 50)


def estimate(*, model_id: int, year: int, mileage_km: int, self_condition: str, accident_history: str) -> Estimate:
    retail, basis = _retail(model_id, year)
    if retail is None:
        return Estimate(None, None, "none")
    margin = Decimal(1) - Decimal(settings.ACQUISITION_MARGIN_PERCENT) / 100
    middle = (retail * CONDITION[self_condition] * ACCIDENT.get(accident_history, Decimal("0.85"))
              * _mileage_factor(year, mileage_km) * margin)
    return Estimate(_round50(middle * Decimal("0.95")), _round50(middle * Decimal("1.05")), basis)


def estimate_for(*, make_id: int, model_id: int, year: int, mileage_km: int, self_condition: str,
                 accident_history: str = "none") -> Estimate:
    """The public calculator: the make and model must exist."""
    ensure_make_and_model(make_id=make_id, model_id=model_id)
    return estimate(model_id=model_id, year=year, mileage_km=mileage_km, self_condition=self_condition,
                    accident_history=accident_history)


@transaction.atomic
def set_base(*, actor_id: int, make_id: int, model_id: int, year: int, retail_value: Decimal) -> ValuationBase:
    ensure_make_and_model(make_id=make_id, model_id=model_id)
    if retail_value <= 0:
        raise RuleViolation("The reference value must be above zero.")
    return ValuationBase.objects.update_or_create(model_id=model_id, year=year, defaults={
        "retail_value": retail_value, "set_by_user_id": actor_id})[0]


def bases():
    return ValuationBase.objects.order_by("model_id", "-year")
