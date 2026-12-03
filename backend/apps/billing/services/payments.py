"""Recording money received: the shared settle step, and payments taken at a branch."""
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import QuerySet, Sum
from django.utils import timezone

from shared.context import RequestContext
from shared.exceptions import AccessDenied, Conflict, NotFound, RuleViolation
from shared.money import ZERO

from ..models import Invoice, InvoiceKind, InvoiceStatus, Payment, PaymentMethod, PaymentStatus
from . import access, installments, ledger
from .invoices import locked, mark_paid_if_settled, refresh_status
from .numbering import next_number

CLOSED = {InvoiceStatus.PAID, InvoiceStatus.VOID, InvoiceStatus.REFUNDED}


def check_payable(invoice: Invoice, amount: Decimal) -> None:
    if invoice.status in CLOSED:
        raise RuleViolation(f"This invoice is {invoice.status}.")
    if amount <= ZERO or amount > invoice.balance:
        raise RuleViolation("The amount must be above zero and not more than what is owed.",
                            details={"balance": str(invoice.balance)})
    if invoice.payments.filter(status=PaymentStatus.PENDING).exists():
        raise Conflict("Another payment on this invoice is in progress.")


def settle(invoice: Invoice, payment: Payment, day: date) -> None:
    """Money arrived (both rows locked by the caller): count it, book it, announce a fully paid invoice."""
    payment.status, payment.succeeded_at = PaymentStatus.SUCCEEDED, timezone.now()
    payment.receipt_number = payment.receipt_number or next_number("RCP")
    payment.save(update_fields=["status", "succeeded_at", "receipt_number", "reference", "updated_at"])
    invoice.amount_paid += payment.amount
    refresh_status(invoice, today=day)
    invoice.save(update_fields=["amount_paid", "balance", "status", "updated_at"])
    ledger.book_payment(invoice=invoice, amount=payment.amount, method=payment.method, day=day, payment_id=payment.id)
    if invoice.kind == InvoiceKind.INSTALLMENT and invoice.status == InvoiceStatus.PAID:
        installments.installment_paid(invoice_id=invoice.id)
    mark_paid_if_settled(invoice)


@transaction.atomic
def record_at_branch(*, actor: RequestContext, invoice_id: int, amount: Decimal, method: str,
                     reference: str = "") -> Payment:
    """Cash, bank transfer, card machine or cheque taken by an accountant. A receipt number is issued."""
    if not access.may_handle_money(actor):
        raise AccessDenied("Only an accountant records payments.")
    if method == PaymentMethod.ONLINE_CARD:
        raise RuleViolation("Online card payments come from the payment provider only.")
    if method in (PaymentMethod.BANK_TRANSFER, PaymentMethod.CHEQUE) and not reference.strip():
        raise RuleViolation("Give the transfer or cheque reference.")
    invoice = locked(invoice_id)
    if not access.visible_invoices(actor, Invoice.objects.filter(pk=invoice.pk)).exists():
        raise NotFound("Invoice not found.")
    check_payable(invoice, amount)
    payment = Payment.objects.create(invoice=invoice, customer_user_id=invoice.customer_user_id, amount=amount,
                                     method=method, reference=reference.strip()[:128], branch_id=invoice.branch_id,
                                     received_by_user_id=actor.user_id)
    settle(invoice, payment, timezone.localdate())
    return payment


def customer_payments(*, customer_user_id: int) -> QuerySet[Payment]:
    return Payment.objects.filter(customer_user_id=customer_user_id).select_related("invoice").prefetch_related("refunds")


def customer_payment(*, customer_user_id: int, payment_id: int) -> Payment:
    payment = customer_payments(customer_user_id=customer_user_id).filter(pk=payment_id).first()
    if payment is None:
        raise NotFound("Payment not found.")
    return payment


def staff_payments(*, actor: RequestContext, status: str | None = None, method: str | None = None,
                   since: date | None = None, until: date | None = None) -> QuerySet[Payment]:
    visible = access.visible_invoices(actor, Invoice.objects.all())
    rows = Payment.objects.filter(invoice__in=visible).select_related("invoice").prefetch_related("refunds")
    if status:
        rows = rows.filter(status=status)
    if method:
        rows = rows.filter(method=method)
    if since:
        rows = rows.filter(created_at__date__gte=since)
    if until:
        rows = rows.filter(created_at__date__lte=until)
    return rows


def daily_cash(*, actor: RequestContext, day: date) -> list[dict]:
    """What each branch took on `day`, per method (succeeded payments minus refunds) - the cashier close."""
    rows = (staff_payments(actor=actor).filter(status=PaymentStatus.SUCCEEDED, succeeded_at__date=day)
            .values("branch_id", "method").annotate(received=Sum("amount"), refunded=Sum("amount_refunded"))
            .order_by("branch_id", "method"))
    return [{**row, "net": row["received"] - (row["refunded"] or ZERO)} for row in rows]
