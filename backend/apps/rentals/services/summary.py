"""Rental figures for the dashboards: bookings, revenue and how busy the fleet was."""
from datetime import date, datetime, time, timedelta

from django.db.models import Sum
from django.utils import timezone

from shared.money import ZERO

from ..models import Booking, BookingStatus, RentalRate
from . import fleet

COUNTED = [BookingStatus.CONFIRMED, BookingStatus.ACTIVE, BookingStatus.COMPLETED]


def rentals(*, since: date, until: date, branch_id: int | None = None) -> dict:
    start = timezone.make_aware(datetime.combine(since, time.min))
    end = timezone.make_aware(datetime.combine(until + timedelta(days=1), time.min))
    rows = Booking.objects.filter(status__in=COUNTED, pickup_at__lt=end, return_at__gt=start)
    if branch_id is not None:
        rows = rows.filter(pickup_branch_id=branch_id)
    booked_seconds = sum(((min(b.return_at, end) - max(b.pickup_at, start)).total_seconds() for b in rows), 0.0)
    cars = [v for v in fleet.cars(list(RentalRate.objects.values_list("vehicle_id", flat=True))).values()
            if v.status not in ("retired", "draft") and (branch_id is None or v.branch_id == branch_id)]
    capacity = len(cars) * (end - start).total_seconds()
    return {
        "bookings": rows.count(), "revenue": rows.aggregate(t=Sum("total"))["t"] or ZERO,
        "utilisation_percent": round(100 * booked_seconds / capacity, 1) if capacity else 0.0,
        "fleet_size": len(cars), "out_now": Booking.objects.filter(status=BookingStatus.ACTIVE).count(),
        "cancelled": Booking.objects.filter(status__in=[BookingStatus.CANCELLED, BookingStatus.NO_SHOW],
                                            pickup_at__gte=start, pickup_at__lt=end).count(),
    }
