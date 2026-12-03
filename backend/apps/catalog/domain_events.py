from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class VehiclePriceDropped:
    """A listed car got cheaper (lossy)."""

    vehicle_id: int
    old_price: Decimal
    new_price: Decimal
