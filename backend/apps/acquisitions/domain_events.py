from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class PurchaseOfferMade:
    request_id: int
    customer_user_id: int
    amount: Decimal
    expires_at: datetime
