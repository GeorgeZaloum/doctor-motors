"""Online payments: the customer pays an invoice on the provider's hosted checkout page (Stripe).

1. `start_checkout` commits a PENDING payment, opens a checkout for it and returns its page URL.
   A PENDING payment blocks any other payment or void of the invoice until it is decided.
2. The customer pays (or gives up) on the provider's page and comes back to the site.
3. The outcome is recorded by whichever arrives first, each one idempotent:
   - `confirm_checkout`: the site asks on the customer's return (works without notifications);
   - `handle_gateway_notification`: the provider's signed webhook;
   - `expire_stale_online_payments`: the cleanup job, for pages left open until they expired.
`cancel_checkout` closes the page when the customer goes back without paying, freeing the invoice.

Card data never reaches this system.
"""
import logging
from datetime import datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from shared.exceptions import NotFound, RuleViolation

from ..exceptions import PaymentGatewayUnavailable
from ..models import Invoice, Payment, PaymentMethod, PaymentStatus
from .invoices import locked
from .payments import check_payable, settle
from .ports import CheckoutOutcome, CheckoutState, get_gateway

logger = logging.getLogger(__name__)
STALE_PENDING_AFTER = timedelta(minutes=15)


def _idempotency_key(payment_id: int) -> str:
    return f"payment-{payment_id}"


def _check_return_path(return_path: str) -> None:
    """Only a path on our own site: an absolute URL here would make the checkout an open redirect."""
    if not return_path.startswith("/") or return_path.startswith("//") or "\\" in return_path:
        raise RuleViolation("The return path must be a path on this site.")


def _return_urls(return_path: str, payment_id: int) -> tuple[str, str]:
    base = f"{settings.FRONTEND_URL.rstrip('/')}{return_path}"
    joiner = "&" if "?" in return_path else "?"
    return (f"{base}{joiner}checkout=success&payment={payment_id}",
            f"{base}{joiner}checkout=cancelled&payment={payment_id}")


@transaction.atomic
def _start(customer_user_id: int, invoice_id: int, amount: Decimal | None) -> Payment:
    invoice = locked(invoice_id)
    if invoice.customer_user_id != customer_user_id:
        raise NotFound("Invoice not found.")
    amount = invoice.balance if amount is None else amount
    check_payable(invoice, amount)
    return Payment.objects.create(invoice=invoice, customer_user_id=customer_user_id, amount=amount,
                                  method=PaymentMethod.ONLINE_CARD, branch_id=invoice.branch_id)


@transaction.atomic
def _cancel_pending(payment_id: int, reason: str) -> bool:
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    if payment.status != PaymentStatus.PENDING:
        return False
    payment.status, payment.failure_reason = PaymentStatus.FAILED, reason[:255]
    payment.reference = payment.reference or _idempotency_key(payment.id)
    payment.save(update_fields=["status", "failure_reason", "reference", "updated_at"])
    return True


@transaction.atomic
def _apply_outcome(payment_id: int, outcome: CheckoutOutcome) -> Payment:
    payment = Payment.objects.select_for_update().select_related("invoice").get(pk=payment_id)
    if outcome.state == CheckoutState.OPEN:
        return payment
    payment.reference = (outcome.reference or payment.reference or payment.checkout_session_id)[:128]
    if payment.status != PaymentStatus.PENDING:
        # A success after the payment was cancelled is never settled now (the invoice may have been paid
        # another way since); it is flagged so the accountant refunds it.
        if outcome.state == CheckoutState.PAID and payment.status == PaymentStatus.FAILED:
            logger.error("late checkout success for cancelled payment %s (ref %s)", payment.id, outcome.reference)
            payment.failure_reason = ("The provider confirmed the payment after it was cancelled; refund "
                                      f"reference {outcome.reference or payment.checkout_session_id}.")[:255]
            payment.save(update_fields=["failure_reason", "reference", "updated_at"])
        return payment
    if outcome.state == CheckoutState.FAILED:
        payment.status = PaymentStatus.FAILED
        payment.failure_reason = (outcome.reason or "The payment was not completed.")[:255]
        payment.save(update_fields=["status", "failure_reason", "reference", "updated_at"])
        return payment
    settle(locked(payment.invoice_id), payment, timezone.localdate())
    return payment


def _customer_payment(customer_user_id: int, payment_id: int) -> Payment:
    payment = (Payment.objects.select_related("invoice")
               .filter(pk=payment_id, customer_user_id=customer_user_id, method=PaymentMethod.ONLINE_CARD).first())
    if payment is None:
        raise NotFound("Payment not found.")
    return payment


def start_checkout(*, customer_user_id: int, invoice_id: int, return_path: str,
                   amount: Decimal | None = None) -> Payment:
    if not Invoice.objects.filter(pk=invoice_id, customer_user_id=customer_user_id).exists():
        raise NotFound("Invoice not found.")
    _check_return_path(return_path)
    for payment_id, session_id in Payment.objects.filter(
        invoice_id=invoice_id, status=PaymentStatus.PENDING, checkout_expires_at__lt=timezone.now(),
    ).values_list("id", "checkout_session_id"):
        _decide_expired(get_gateway(), payment_id, session_id)
    payment = _start(customer_user_id, invoice_id, amount)
    success_url, cancel_url = _return_urls(return_path, payment.id)
    try:
        session = get_gateway().create_checkout(
            amount=payment.amount, currency=payment.invoice.currency,
            description=f"Doctor Motors - {payment.invoice.number}", idempotency_key=_idempotency_key(payment.id),
            success_url=success_url, cancel_url=cancel_url,
            expires_at=timezone.now() + timedelta(minutes=settings.BILLING_CHECKOUT_MINUTES),
        )
    except Exception as error:  # any adapter failure; a narrower catch would strand the payment
        logger.exception("payment gateway error opening checkout for payment %s", payment.id)
        _cancel_pending(payment.id, f"The payment page could not be opened ({type(error).__name__}).")
        raise PaymentGatewayUnavailable(
            "The payment provider did not answer, so the payment was cancelled. Please try again later.",
            details={"payment_id": payment.id},
        ) from error
    payment.checkout_session_id, payment.checkout_url = session.session_id, session.url
    payment.checkout_expires_at = session.expires_at
    payment.save(update_fields=["checkout_session_id", "checkout_url", "checkout_expires_at", "updated_at"])
    return payment


def confirm_checkout(*, customer_user_id: int, payment_id: int) -> Payment:
    payment = _customer_payment(customer_user_id, payment_id)
    if payment.status != PaymentStatus.PENDING or not payment.checkout_session_id:
        return payment
    return _apply_outcome(payment.id, get_gateway().fetch_checkout(session_id=payment.checkout_session_id))


def cancel_checkout(*, customer_user_id: int, payment_id: int) -> Payment:
    payment = _customer_payment(customer_user_id, payment_id)
    if payment.status != PaymentStatus.PENDING:
        return payment
    if payment.checkout_session_id:
        gateway = get_gateway()
        outcome = gateway.fetch_checkout(session_id=payment.checkout_session_id)
        if outcome.state != CheckoutState.OPEN:
            return _apply_outcome(payment.id, outcome)
        gateway.cancel_checkout(session_id=payment.checkout_session_id)
    _cancel_pending(payment.id, "Cancelled by the customer before paying.")
    payment.refresh_from_db()
    return payment


def handle_gateway_notification(*, payload: bytes, signature: str) -> None:
    """A signed notification from the provider. Unknown or irrelevant ones are acknowledged and ignored."""
    outcome = get_gateway().parse_event(payload=payload, signature=signature)
    if outcome is None:
        return
    payment_id = Payment.objects.filter(checkout_session_id=outcome.session_id).values_list("id", flat=True).first()
    if payment_id is None:
        logger.warning("payment notification for unknown checkout %s", outcome.session_id)
        return
    _apply_outcome(payment_id, outcome)


def _decide_expired(gateway, payment_id: int, session_id: str) -> bool:
    try:
        outcome = gateway.fetch_checkout(session_id=session_id)
    except Exception:  # provider down: try again later rather than guess
        logger.exception("could not check expired checkout %s", session_id)
        return False
    if outcome.state == CheckoutState.OPEN:
        gateway.cancel_checkout(session_id=session_id)
        outcome = CheckoutOutcome(session_id=session_id, state=CheckoutState.FAILED,
                                  reason="The payment page expired before the payment was made.")
    return _apply_outcome(payment_id, outcome).status != PaymentStatus.PENDING


def expire_stale_online_payments(*, now: datetime | None = None, older_than: timedelta = STALE_PENDING_AFTER) -> int:
    now = now or timezone.now()
    stale = list(Payment.objects.filter(status=PaymentStatus.PENDING).filter(
        Q(checkout_expires_at__lt=now) | Q(checkout_session_id="", created_at__lt=now - older_than),
    ).values_list("id", "checkout_session_id"))
    decided = 0
    gateway = get_gateway() if any(session for _, session in stale) else None
    for payment_id, session_id in stale:
        if session_id:
            decided += _decide_expired(gateway, payment_id, session_id)
        else:
            decided += _cancel_pending(payment_id, (
                f"No checkout page was opened within {int(older_than.total_seconds() // 60)} minutes; cancelled."))
    return decided
