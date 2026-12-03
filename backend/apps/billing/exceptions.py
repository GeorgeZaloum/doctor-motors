from shared.exceptions import RuleViolation, ServiceUnavailable


class PaymentDeclined(RuleViolation):
    """The payment provider declined the charge."""

    code = "payment_declined"


class PaymentGatewayUnavailable(ServiceUnavailable):
    """The payment provider did not answer; the payment was cancelled."""

    code = "payment_gateway_unavailable"


class InvalidGatewaySignature(RuleViolation):
    """A payment notification whose signature does not verify (forged or corrupted)."""

    code = "invalid_webhook_signature"
