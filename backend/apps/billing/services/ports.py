"""Payment gateway port. Services depend on this protocol; the adapter is chosen in settings
(`BILLING_PAYMENT_GATEWAY`), so Stripe, another provider, or a fake in tests can be plugged in.

The customer pays on the provider's own hosted page: card data never reaches this system. The
system opens a checkout, sends the customer there, and learns the outcome by asking the provider
(on the customer's return, or from the cleanup job) or from a signed notification (webhook).
"""
import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from django.conf import settings
from django.utils.module_loading import import_string


@dataclass(frozen=True)
class CheckoutSession:
    session_id: str
    url: str
    expires_at: datetime


@dataclass(frozen=True)
class RefundResult:
    succeeded: bool
    reference: str = ""
    reason: str = ""


class CheckoutState:
    OPEN = "open"      # the customer has not finished (or not started) paying
    PAID = "paid"
    FAILED = "failed"  # declined, expired or closed


@dataclass(frozen=True)
class CheckoutOutcome:
    session_id: str
    state: str
    reference: str = ""     # the provider's payment id, to find the charge there
    reason: str = ""


class PaymentGateway(Protocol):
    def create_checkout(self, *, amount: Decimal, currency: str, description: str, idempotency_key: str,
                        success_url: str, cancel_url: str, expires_at: datetime) -> CheckoutSession:
        """Open a hosted payment page for `amount`. Idempotent per `idempotency_key`."""

    def fetch_checkout(self, *, session_id: str) -> CheckoutOutcome:
        """Ask the provider where the checkout stands."""

    def cancel_checkout(self, *, session_id: str) -> None:
        """Close an unpaid page so it can no longer be paid. A no-op when it already ended."""

    def parse_event(self, *, payload: bytes, signature: str) -> CheckoutOutcome | None:
        """Verify a notification's signature and read it; None when it is not about a checkout's outcome.
        Raises `InvalidGatewaySignature` for a forged or unreadable notification."""

    def refund(self, *, payment_reference: str, amount: Decimal, currency: str, idempotency_key: str) -> RefundResult:
        """Give (part of) a card payment back. Idempotent per `idempotency_key`."""


class SandboxGateway:
    """Development adapter for machines without Stripe keys: the "hosted page" is the return URL
    itself and every checkout comes back paid. Never moves real money."""

    def create_checkout(self, *, amount: Decimal, currency: str, description: str, idempotency_key: str,
                        success_url: str, cancel_url: str, expires_at: datetime) -> CheckoutSession:
        return CheckoutSession(session_id=self._session(idempotency_key), url=success_url, expires_at=expires_at)

    def fetch_checkout(self, *, session_id: str) -> CheckoutOutcome:
        return CheckoutOutcome(session_id=session_id, state=CheckoutState.PAID, reference=f"sandbox_{session_id}")

    def cancel_checkout(self, *, session_id: str) -> None:
        return None

    def parse_event(self, *, payload: bytes, signature: str) -> CheckoutOutcome | None:
        return None

    def refund(self, *, payment_reference: str, amount: Decimal, currency: str, idempotency_key: str) -> RefundResult:
        return RefundResult(succeeded=True, reference=f"re_sandbox_{self._session(idempotency_key)[-12:]}")

    @staticmethod
    def _session(key: str) -> str:
        return f"cs_sandbox_{uuid.uuid5(uuid.NAMESPACE_URL, key).hex}"


class UnconfiguredGateway:
    """Production without a payment provider: online payment is refused, never faked. Failing closed
    matters because the sandbox would mark invoices paid and post cash that never arrived."""

    def _refuse(self, *args, **kwargs):
        from ..exceptions import PaymentGatewayUnavailable

        raise PaymentGatewayUnavailable("Online payment is not available: no payment provider is configured.")

    create_checkout = fetch_checkout = cancel_checkout = refund = _refuse

    def parse_event(self, *, payload: bytes, signature: str) -> CheckoutOutcome | None:
        from ..exceptions import InvalidGatewaySignature

        raise InvalidGatewaySignature("No payment provider is configured.")


def default_gateway_path() -> str:
    """Stripe when its secret key is configured; otherwise the sandbox in development (DEBUG) only.
    Anywhere else a missing key means no online payments at all."""
    if getattr(settings, "STRIPE_SECRET_KEY", ""):
        return "apps.billing.services.stripe_gateway.StripeGateway"
    if settings.DEBUG:
        return "apps.billing.services.ports.SandboxGateway"
    return "apps.billing.services.ports.UnconfiguredGateway"


def get_gateway() -> PaymentGateway:
    return import_string(getattr(settings, "BILLING_PAYMENT_GATEWAY", "") or default_gateway_path())()
