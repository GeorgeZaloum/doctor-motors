"""Every money question rentals asks billing goes through here: the rental invoice, the deposit, the charges.
One place for the dependency, in rentals' own words."""
from decimal import Decimal

from django.utils import timezone

from apps.billing.public import (
    InvoiceDTO,
    LineInput,
    get_invoices_by_ids,
    issue_invoice,
    refund_invoice,
    request_security_deposit,
    security_deposit_state,
    settle_security_deposit,
    void_invoice,
)

SOURCE = "rental_booking"


def _common(booking, branch_id: int | None = None) -> dict:
    return {"customer_user_id": booking.customer_user_id, "branch_id": branch_id or booking.pickup_branch_id,
            "source_type": SOURCE, "source_id": booking.id}


def bill_rental(booking, lines: list[tuple[str, str, str, Decimal, Decimal]]) -> int:
    """(kind, Arabic, English, unit price, quantity) lines; due today. Returns the invoice id."""
    return issue_invoice(external_key=f"booking-{booking.id}", kind="rental", due_date=timezone.localdate(),
                         lines=[LineInput(k, ar, en, price, qty) for k, ar, en, price, qty in lines],
                         **_common(booking)).id


def bill_deposit(booking) -> int:
    return request_security_deposit(external_key=f"booking-{booking.id}-deposit", amount=booking.deposit,
                                    **_common(booking)).id


def bill_charges(booking, lines: list[tuple[str, str, Decimal]]) -> int:
    """What the deposit did not cover, as (kind, text, amount)."""
    return issue_invoice(external_key=f"booking-{booking.id}-charges", kind="rental_charges",
                         lines=[LineInput(kind, text, text, amount) for kind, text, amount in lines],
                         **_common(booking, booking.return_branch_id)).id


def invoices(*ids: int | None) -> dict[int, InvoiceDTO]:
    return get_invoices_by_ids(invoice_ids=[i for i in ids if i])


def give_back(invoice_id: int, amount: Decimal, reason: str) -> Decimal:
    return refund_invoice(invoice_id=invoice_id, amount=amount, reason=reason)


def cancel_bill(invoice_id: int, reason: str) -> None:
    void_invoice(invoice_id=invoice_id, reason=reason)


def deposit_state(booking) -> str | None:
    return security_deposit_state(source_type=SOURCE, source_id=booking.id)


def settle_deposit(booking, keep: Decimal, reason: str = "") -> Decimal:
    return settle_security_deposit(source_type=SOURCE, source_id=booking.id, keep=keep, reason=reason)
