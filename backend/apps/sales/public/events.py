from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class ReservationConfirmed:
    reservation_id: int
    customer_user_id: int
    vehicle_id: int
    expires_at: datetime


@dataclass(frozen=True)
class ContractReadyToSign:
    deal_id: int
    customer_user_id: int
    final_amount: Decimal


@dataclass(frozen=True)
class DealPaid:
    deal_id: int
    customer_user_id: int
    agent_user_id: int
    final_amount: Decimal


@dataclass(frozen=True)
class TestDriveConfirmed:
    drive_id: int
    customer_user_id: int
    vehicle_id: int
    starts_at: datetime


@dataclass(frozen=True)
class WishlistPriceDropped:
    """A car on these customers' wishlists got cheaper."""

    vehicle_id: int
    customer_user_ids: tuple[int, ...]
    old_price: Decimal
    new_price: Decimal
