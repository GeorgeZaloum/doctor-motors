"""Stripe Checkout adapter (Test Mode in development).

Keys come from settings (`STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`). `STRIPE_API_BASE` points
the calls at the official stripe-mock server when there is no Stripe account.
"""
import logging
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

import stripe
from django.conf import settings

from ..exceptions import InvalidGatewaySignature, PaymentGatewayUnavailable
from .ports import CheckoutOutcome, CheckoutSession, CheckoutState, RefundResult

logger = logging.getLogger(__name__)

# Stripe amounts are in the currency's smallest unit. https://docs.stripe.com/currencies
ZERO_DECIMAL = {"bif", "clp", "djf", "gnf", "jpy", "kmf", "krw", "mga", "pyg", "rwf", "ugx", "vnd", "vuv",
                "xaf", "xof", "xpf"}
THREE_DECIMAL = {"bhd", "jod", "kwd", "omr", "tnd"}

PAID_EVENTS = {"checkout.session.completed", "checkout.session.async_payment_succeeded"}
FAILED_EVENTS = {"checkout.session.async_payment_failed": "The payment was declined.",
                 "checkout.session.expired": "The payment page expired."}


def to_minor_units(amount: Decimal, currency: str) -> int:
    code = currency.lower()
    if code in ZERO_DECIMAL:
        return int(amount.quantize(Decimal("1"), ROUND_HALF_UP))
    if code in THREE_DECIMAL:  # Stripe wants these divisible by 10
        return int((amount * 100).quantize(Decimal("1"), ROUND_HALF_UP)) * 10
    return int((amount * 100).quantize(Decimal("1"), ROUND_HALF_UP))


def _outcome(session) -> CheckoutOutcome:
    if hasattr(session, "to_dict"):  # a StripeObject is not a dict since stripe-python 15
        session = session.to_dict()
    reference = session.get("payment_intent") or ""
    if not isinstance(reference, str):  # expanded object
        reference = reference.get("id", "")
    if session.get("payment_status") in ("paid", "no_payment_required"):
        return CheckoutOutcome(session_id=session["id"], state=CheckoutState.PAID, reference=reference)
    if session.get("status") == "expired":
        return CheckoutOutcome(session_id=session["id"], state=CheckoutState.FAILED, reference=reference,
                               reason="The payment page expired before the payment was made.")
    return CheckoutOutcome(session_id=session["id"], state=CheckoutState.OPEN, reference=reference)


class StripeGateway:
    def __init__(self) -> None:
        if not settings.STRIPE_SECRET_KEY:
            raise PaymentGatewayUnavailable("Online payments are not configured.")
        base = {"api": settings.STRIPE_API_BASE} if settings.STRIPE_API_BASE else None
        self.client = stripe.StripeClient(settings.STRIPE_SECRET_KEY, base_addresses=base, max_network_retries=2)

    def create_checkout(self, *, amount: Decimal, currency: str, description: str, idempotency_key: str,
                        success_url: str, cancel_url: str, expires_at: datetime) -> CheckoutSession:
        session = self._call(lambda: self.client.v1.checkout.sessions.create(
            params={
                "mode": "payment",
                # Cards settle at once; wallets and bank debits can stay "processing" for days.
                "allowed_payment_method_types": ["card"],
                "line_items": [{
                    "quantity": 1,
                    "price_data": {
                        "currency": currency.lower(),
                        "unit_amount": to_minor_units(amount, currency),
                        "product_data": {"name": description},
                    },
                }],
                "client_reference_id": idempotency_key,
                "metadata": {"payment": idempotency_key},
                "success_url": success_url,
                "cancel_url": cancel_url,
                "expires_at": int(expires_at.timestamp()),
            },
            options={"idempotency_key": idempotency_key},
        ))
        return CheckoutSession(session_id=session["id"], url=session["url"],
                               expires_at=datetime.fromtimestamp(session["expires_at"], tz=UTC))

    def fetch_checkout(self, *, session_id: str) -> CheckoutOutcome:
        return _outcome(self._call(lambda: self.client.v1.checkout.sessions.retrieve(session_id)))

    def cancel_checkout(self, *, session_id: str) -> None:
        try:
            self._call(lambda: self.client.v1.checkout.sessions.expire(session_id))
        except PaymentGatewayUnavailable:
            # already completed or expired: nothing to close; a late payment is still recorded
            logger.warning("checkout session %s could not be expired", session_id)

    def parse_event(self, *, payload: bytes, signature: str) -> CheckoutOutcome | None:
        secret = settings.STRIPE_WEBHOOK_SECRET
        if not secret:
            raise PaymentGatewayUnavailable("The payment notifications are not configured.")
        try:
            event = self.client.construct_event(payload, signature, secret)
        except (ValueError, stripe.SignatureVerificationError) as error:
            raise InvalidGatewaySignature("The notification signature is not valid.") from error
        session = event["data"]["object"]
        if event["type"] in PAID_EVENTS:
            outcome = _outcome(session)
            return outcome if outcome.state == CheckoutState.PAID else None
        if event["type"] in FAILED_EVENTS:
            return CheckoutOutcome(session_id=session["id"], state=CheckoutState.FAILED,
                                   reason=FAILED_EVENTS[event["type"]])
        return None

    def refund(self, *, payment_reference: str, amount: Decimal, currency: str, idempotency_key: str) -> RefundResult:
        try:
            refund = self.client.v1.refunds.create(
                params={"payment_intent": payment_reference, "amount": to_minor_units(amount, currency)},
                options={"idempotency_key": idempotency_key})
        except stripe.StripeError as error:
            logger.warning("Stripe refund failed: %s", error)
            return RefundResult(succeeded=False, reason=str(getattr(error, "user_message", "") or "refused")[:200])
        return RefundResult(succeeded=refund["status"] in ("succeeded", "pending"), reference=refund["id"],
                            reason="" if refund["status"] in ("succeeded", "pending") else refund["status"])

    @staticmethod
    def _call(operation):
        try:
            return operation()
        except stripe.StripeError as error:
            logger.warning("Stripe call failed: %s", error)
            raise PaymentGatewayUnavailable("The payment provider did not respond. Please try again later.") \
                from error
