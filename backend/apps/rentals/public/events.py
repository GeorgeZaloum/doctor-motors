from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class BookingConfirmed:
    booking_id: int
    customer_user_id: int
    vehicle_id: int
    pickup_at: datetime
    pickup_branch_id: int


@dataclass(frozen=True)
class RentalReturned:
    booking_id: int
    customer_user_id: int
    charges_total: Decimal
