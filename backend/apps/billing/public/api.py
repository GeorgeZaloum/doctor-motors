from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Literal

from ..services import deposits, installments, invoices, payables, refunds, summary
from .dtos import InvoiceDTO, LineInput, PlanDTO


def _invoice(invoice) -> InvoiceDTO:
    return InvoiceDTO(id=invoice.id, customer_user_id=invoice.customer_user_id, number=invoice.number, kind=invoice.kind, status=invoice.status,
                      total=invoice.total, balance=invoice.balance, due_date=invoice.due_date)


def issue_invoice(*, external_key: str, kind: str, customer_user_id: int, branch_id: int, lines: list[LineInput],
                  source_type: str, source_id: int, due_date: date | None = None) -> InvoiceDTO:
    """Issue (and book) an invoice. The same `external_key` again returns the same invoice."""
    invoice = invoices.issue(external_key=external_key, kind=kind, customer_user_id=customer_user_id,
                             branch_id=branch_id, source_type=source_type, source_id=source_id, due_date=due_date,
                             lines=[invoices.Line(l.kind, l.description_ar, l.description_en, l.unit_price, l.quantity)
                                    for l in lines])
    return _invoice(invoice)


def void_invoice(*, invoice_id: int, reason: str) -> None:
    """Cancel an invoice nobody paid anything on. Raises RuleViolation when money was paid (refund first)."""
    invoices.void(invoice_id=invoice_id, reason=reason)


def refund_invoice(*, invoice_id: int, amount: Decimal, reason: str) -> Decimal:
    """Give back up to `amount` of what was paid on the invoice. Returns what was actually refunded."""
    return refunds.refund_invoice(invoice_id=invoice_id, amount=amount, reason=reason)


def get_installments_due_on(*, day: date) -> list[InvoiceDTO]:
    """Unpaid installment invoices falling due on `day` (for reminders)."""
    return [_invoice(invoice) for invoice in invoices.installments_due_on(day=day)]


def get_invoices_by_ids(*, invoice_ids: Iterable[int]) -> dict[int, InvoiceDTO]:
    return {invoice.id: _invoice(invoice) for invoice in invoices.get_many(invoice_ids=invoice_ids)}


def create_installment_plan(*, external_key: str, customer_user_id: int, branch_id: int, source_type: str,
                            source_id: int, price: Decimal, down_payment: Decimal, months: int,
                            annual_rate_percent: Decimal, description_ar: str = "", description_en: str = "") -> PlanDTO:
    """Down-payment invoice plus one invoice per installment. Raises RuleViolation for terms out of policy."""
    plan = installments.create_plan(external_key=external_key, customer_user_id=customer_user_id, branch_id=branch_id,
                                    source_type=source_type, source_id=source_id, price=price,
                                    down_payment=down_payment, months=months, annual_rate_percent=annual_rate_percent,
                                    description_ar=description_ar, description_en=description_en)
    return PlanDTO(id=plan.id, down_payment_invoice_id=plan.down_payment_invoice_id, months=plan.months,
                   monthly_amount=plan.monthly_amount, total_interest=plan.total_interest)


def check_installment_terms(*, price: Decimal, down_payment: Decimal, months: int,
                            annual_rate_percent: Decimal) -> Decimal:
    """Raises RuleViolation for terms out of policy; returns the monthly amount."""
    return installments.preview(price=price, down_payment=down_payment, months=months,
                                annual_rate_percent=annual_rate_percent).monthly_amount


def cancel_installment_plan(*, plan_id: int, reason: str) -> None:
    """Void every installment nobody paid on yet."""
    installments.cancel_plan(plan_id=plan_id, reason=reason)


def create_payable(*, external_key: str, kind: Literal["vehicle_purchase", "commission"], payee_user_id: int,
                   branch_id: int, source_type: str, source_id: int, amount: Decimal, description: str = "") -> int:
    """Record money the company owes (booked at once). Same key again returns the same payable. Returns its id."""
    return payables.create(external_key=external_key, kind=kind, payee_user_id=payee_user_id, branch_id=branch_id,
                           source_type=source_type, source_id=source_id, amount=amount, description=description).id


def cancel_payable(*, external_key: str) -> None:
    """The deal behind it fell through. Raises RuleViolation if it was already paid out."""
    payables.cancel(external_key=external_key)


def request_security_deposit(*, external_key: str, customer_user_id: int, branch_id: int, source_type: str,
                             source_id: int, amount: Decimal) -> InvoiceDTO:
    """Invoice a refundable deposit (held while the rental runs). Same key again: the same deposit."""
    deposit = deposits.request(external_key=external_key, customer_user_id=customer_user_id, branch_id=branch_id,
                               source_type=source_type, source_id=source_id, amount=amount)
    return _invoice(deposit.invoice)


def security_deposit_state(*, source_type: str, source_id: int) -> str | None:
    """awaiting_payment | held | released - or None when there is no deposit for this source."""
    deposit = deposits.status(source_type=source_type, source_id=source_id)
    return deposit.status if deposit is not None else None


def settle_security_deposit(*, source_type: str, source_id: int, keep: Decimal, reason: str = "") -> Decimal:
    """Keep `keep` (up to the deposit) for what the return found and give the rest back. Returns what was kept."""
    return deposits.release(source_type=source_type, source_id=source_id, keep=keep, reason=reason).kept_amount


def revenue_summary(*, since: date, until: date, branch_id: int | None = None) -> dict[str, object]:
    """Invoiced (by kind), collected (by method), refunded, still receivable and overdue, for the period."""
    return summary.revenue(since=since, until=until, branch_id=branch_id)
