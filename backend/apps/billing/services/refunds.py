"""Giving money back. A card payment is refunded through the provider; cash is handed back and recorded.
The invoice gets a credit-note line for the amount, so its total and what was paid stay truthful."""
import logging
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from shared.context import RequestContext
from shared.exceptions import AccessDenied, NotFound, RuleViolation
from shared.money import ZERO

from ..models import Invoice, InvoiceLine, LineKind, Payment, PaymentMethod, PaymentStatus, Refund, RefundStatus
from . import access, ledger
from .invoices import locked, refresh_status
from .ports import get_gateway

logger = logging.getLogger(__name__)


def _gateway_refund(payment: Payment, amount: Decimal, key: str):
    return get_gateway().refund(payment_reference=payment.reference, amount=amount, currency=payment.invoice.currency,
                                idempotency_key=key)


@transaction.atomic
def refund_payment(*, payment_id: int, amount: Decimal, reason: str, by_user_id: int | None) -> Refund:
    payment = Payment.objects.select_for_update().select_related("invoice").filter(pk=payment_id).first()
    if payment is None:
        raise NotFound("Payment not found.")
    if payment.status != PaymentStatus.SUCCEEDED:
        raise RuleViolation("Only a successful payment can be refunded.")
    if amount <= ZERO or amount > payment.amount - payment.amount_refunded:
        raise RuleViolation("The refund is more than what is left of this payment.",
                            details={"refundable": str(payment.amount - payment.amount_refunded)})
    if not reason.strip():
        raise RuleViolation("Say why the money is refunded.")
    refund = Refund.objects.create(payment=payment, amount=amount, reason=reason.strip()[:200],
                                   status=RefundStatus.FAILED, refunded_by_user_id=by_user_id)
    if payment.method == PaymentMethod.ONLINE_CARD:
        result = _gateway_refund(payment, amount, f"refund-{refund.id}")
        if not result.succeeded:
            refund.failure_reason = result.reason[:255]
            refund.save(update_fields=["failure_reason", "updated_at"])
            return refund
        refund.reference = result.reference[:128]
    refund.status = RefundStatus.SUCCEEDED
    refund.save(update_fields=["status", "reference", "updated_at"])
    payment.amount_refunded += amount
    payment.save(update_fields=["amount_refunded", "updated_at"])
    invoice = locked(payment.invoice_id)
    invoice.amount_refunded += amount
    InvoiceLine.objects.create(invoice=invoice, kind=LineKind.CREDIT_NOTE, description_ar="مبلغ مسترد",
                               description_en="Refund", unit_price=-amount, amount=-amount)
    invoice.total -= amount
    refresh_status(invoice)
    invoice.save(update_fields=["amount_refunded", "total", "balance", "status", "updated_at"])
    ledger.book_refund(invoice=invoice, amount=amount, method=payment.method, day=timezone.localdate(),
                       refund_id=refund.id)
    return refund


def refund_by_staff(*, actor: RequestContext, payment_id: int, amount: Decimal, reason: str) -> Refund:
    if not access.may_handle_money(actor):
        raise AccessDenied("Only an accountant refunds payments.")
    invoice_id = Payment.objects.filter(pk=payment_id).values_list("invoice_id", flat=True).first()
    if invoice_id is None or not access.visible_invoices(actor, Invoice.objects.filter(pk=invoice_id)).exists():
        raise NotFound("Payment not found.")
    return refund_payment(payment_id=payment_id, amount=amount, reason=reason, by_user_id=actor.user_id)


def refund_invoice(*, invoice_id: int, amount: Decimal, reason: str, by_user_id: int | None = None) -> Decimal:
    """Refund `amount` across the invoice's successful payments, newest first. Returns what was refunded."""
    left = amount
    payments = Payment.objects.filter(invoice_id=invoice_id, status=PaymentStatus.SUCCEEDED).order_by("-succeeded_at")
    for payment in payments:
        part = min(left, payment.amount - payment.amount_refunded)
        if part > ZERO:
            refund = refund_payment(payment_id=payment.id, amount=part, reason=reason, by_user_id=by_user_id)
            if refund.status == RefundStatus.SUCCEEDED:
                left -= part
        if left <= ZERO:
            break
    return amount - left
