"""Domain exceptions. Services raise these; the HTTP layer maps them to status codes."""
from typing import Any


class DomainError(Exception):
    """The request could not be completed."""

    code = "domain_error"

    def __init__(self, message: str = "", *, details: Any = None) -> None:
        self.message = message or (self.__class__.__doc__ or self.code).strip()
        self.details = details
        super().__init__(self.message)


class NotFound(DomainError):
    """The requested resource does not exist."""

    code = "not_found"


class RuleViolation(DomainError):
    """The request breaks a business rule."""

    code = "rule_violation"


class Conflict(DomainError):
    """The resource already exists or is in a conflicting state."""

    code = "conflict"


class AccessDenied(DomainError):
    """You are not allowed to perform this action."""

    code = "access_denied"


class AuthenticationError(DomainError):
    """Invalid credentials."""

    code = "authentication_failed"


class ServiceUnavailable(DomainError):
    """An outside service the request depends on did not answer. Try again later."""

    code = "service_unavailable"


class QuotaExceeded(RuleViolation):
    """The company's plan limit has been reached."""

    code = "quota_exceeded"
