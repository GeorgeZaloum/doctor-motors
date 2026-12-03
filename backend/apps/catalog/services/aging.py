"""Smart stock: cars that have been on sale too long, with a suggested markdown."""
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from shared.money import percent_of

from ..models import Vehicle

STEP_DAYS = 30
STEP_PERCENT = 3
MAX_PERCENT = 15


@dataclass(frozen=True)
class AgingCar:
    vehicle: Vehicle
    days_listed: int
    suggested_discount_percent: int
    suggested_price: Decimal | None


def report(*, branch_id: int | None = None) -> list[AgingCar]:
    threshold = settings.STOCK_AGING_DAYS
    now = timezone.now()
    rows = (Vehicle.objects.filter(usage="sale", status="available", listed_at__lte=now - timedelta(days=threshold))
            .select_related("make", "model").order_by("listed_at"))
    if branch_id is not None:
        rows = rows.filter(branch_id=branch_id)
    found = []
    for vehicle in rows:
        days = (now - vehicle.listed_at).days
        percent = min(MAX_PERCENT, STEP_PERCENT * ((days - threshold) // STEP_DAYS + 1))
        price = vehicle.list_price - percent_of(vehicle.list_price, Decimal(percent)) if vehicle.list_price else None
        if price is not None and vehicle.floor_price is not None:
            price = max(price, vehicle.floor_price)
        found.append(AgingCar(vehicle=vehicle, days_listed=days, suggested_discount_percent=percent,
                              suggested_price=price))
    return found
