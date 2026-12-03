"""Consistency rules for a car's specification (what a form cannot check field by field)."""
import re
from datetime import date

from shared.exceptions import RuleViolation

from .. import vocabulary as v
from ..models import CarModel

VIN_17 = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
OLD_CHASSIS = re.compile(r"^[A-Z0-9-]{5,17}$")
MAX_EXTRA_SPECS = 30


def clean_vin(vin: str, year: int) -> str:
    """17 characters without I, O or Q from 1981 on (ISO 3779); older cars carry shorter chassis numbers."""
    vin = (vin or "").strip().upper().replace(" ", "")
    if VIN_17.match(vin) or (year < 1981 and OLD_CHASSIS.match(vin)):
        return vin
    raise RuleViolation("The VIN must be 17 letters and digits (no I, O or Q).", details={"field": "vin"})


def check(spec: dict) -> None:
    """`spec` holds the car's final values (after an update has been applied)."""
    problems = {}
    fuel = spec.get("fuel_type")
    if fuel in v.COMBUSTION | {"hybrid", "mild_hybrid", "plug_in_hybrid"} and not spec.get("engine_capacity_cc"):
        problems["engine_capacity_cc"] = "Required for a car with a combustion engine."
    if fuel == "electric":
        if spec.get("engine_capacity_cc") or spec.get("cylinders"):
            problems["engine_capacity_cc"] = "An electric car has no engine displacement or cylinders."
        if spec.get("transmission") not in ("single_speed", "automatic"):
            problems["transmission"] = "An electric car is single-speed or automatic."
    if fuel in v.NEEDS_BATTERY and not spec.get("battery_kwh"):
        problems["battery_kwh"] = "Required for an electric or plug-in hybrid car."
    if fuel not in v.ELECTRIFIED and (spec.get("battery_kwh") or spec.get("electric_range_km")):
        problems["battery_kwh"] = "Only electrified cars have a traction battery."
    year = spec.get("year") or 0
    if year > date.today().year + 1:
        problems["year"] = "The model year is too far in the future."
    if spec.get("condition") == "new" and (spec.get("mileage_km") or 0) > 500:
        problems["condition"] = "A new car cannot have more than 500 km."
    if spec.get("condition") == "new" and spec.get("previous_owners"):
        problems["previous_owners"] = "A new car has no previous owners."
    prices = (spec.get("floor_price"), spec.get("list_price"))
    if all(p is not None for p in prices) and prices[0] > prices[1]:
        problems["floor_price"] = "The lowest acceptable price cannot be above the list price."
    if not 1 <= spec.get("doors", 4) <= 6 or not 1 <= spec.get("seats", 5) <= 60:
        problems["doors"] = "Doors 1-6, seats 1-60."
    if problems:
        raise RuleViolation("The car's specification is not consistent.", details=problems)


def check_model(*, make_id: int, model_id: int) -> CarModel:
    model = CarModel.objects.select_related("make").filter(pk=model_id, make_id=make_id).first()
    if model is None:
        raise RuleViolation("This model does not belong to the chosen make.", details={"field": "model_id"})
    return model


def clean_extra_specs(rows: list[dict]) -> list[dict]:
    if len(rows) > MAX_EXTRA_SPECS:
        raise RuleViolation(f"At most {MAX_EXTRA_SPECS} extra specifications.")
    return [{"label_ar": r["label_ar"].strip(), "label_en": r["label_en"].strip(), "value": r["value"].strip()}
            for r in rows]
