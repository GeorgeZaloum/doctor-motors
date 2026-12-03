from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class LineInput:
    """One invoice line a caller asks for. `kind` is one of billing's line kinds (vehicle, discount ...)."""

    kind: str
    description_ar: str
    description_en: str
    unit_price: Decimal
    quantity: Decimal = Decimal(1)


@dataclass(frozen=True)
class InvoiceDTO:
    id: int
    customer_user_id: int
    number: str
    kind: str
    status: str
    total: Decimal
    balance: Decimal
    due_date: date


@dataclass(frozen=True)
class PlanDTO:
    id: int
    down_payment_invoice_id: int
    months: int
    monthly_amount: Decimal
    total_interest: Decimal
