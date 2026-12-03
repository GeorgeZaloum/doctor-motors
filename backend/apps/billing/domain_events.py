from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class InvoicePaid:
    """An invoice was paid in full. Durable (outbox): subscribers receive it at least once."""

    invoice_id: int
    kind: str
    source_type: str
    source_id: int | None
    customer_user_id: int
    branch_id: int
    total: Decimal
    paid_at: datetime


@dataclass(frozen=True)
class InvoiceIssued:
    """A new invoice for a customer (lossy: for notifications)."""

    invoice_id: int
    number: str
    kind: str
    customer_user_id: int
    total: Decimal
    due_date: date


@dataclass(frozen=True)
class InvoiceOverdue:
    """An invoice passed its due date unpaid (lossy: for notifications)."""

    invoice_id: int
    number: str
    kind: str
    customer_user_id: int
    balance: Decimal
    due_date: date
