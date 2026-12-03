from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class PurchaseInput:
    """What is being bought or rented, as the price engine needs to know it."""

    usage: str  # sale | rental
    amount: Decimal
    customer_user_id: int | None = None
    make_id: int | None = None
    model_id: int | None = None
    body_type: str = ""
    fuel_type: str = ""
    condition: str = ""
    branch_id: int | None = None
    year: int | None = None
    rental_days: int | None = None
    floor_amount: Decimal | None = None


@dataclass(frozen=True)
class DiscountLineDTO:
    kind: str  # campaign | coupon | loyalty
    label_ar: str
    label_en: str
    amount: Decimal


@dataclass(frozen=True)
class QuoteDTO:
    amount: Decimal
    lines: tuple[DiscountLineDTO, ...]
    total_discount: Decimal
    final_amount: Decimal
    coupon_error: str | None
    points_used: int


@dataclass(frozen=True)
class CampaignSummaryDTO:
    """A campaign as a banner shows it. `headline_kind/value` is its biggest rule (percent beats fixed)."""

    id: int
    name_ar: str
    name_en: str
    description_ar: str
    description_en: str
    starts_at: datetime
    ends_at: datetime
    is_running: bool
    has_ended: bool
    applies_to: tuple[str, ...]
    headline_kind: str | None
    headline_value: Decimal | None
