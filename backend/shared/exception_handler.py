"""One error format for the whole API, and no internals ever reach the client.

- Domain exceptions -> their status code and code.
- DRF / Django HTTP errors (validation, 401, 403, 404, 405, 429 ...) -> the same envelope.
- Django model ValidationError -> 400.
- Anything else -> logged with a reference id, rolled back, and answered with a generic 500.
"""
import logging
import uuid

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler
from rest_framework.views import set_rollback

from .exceptions import (
    AccessDenied,
    AuthenticationError,
    Conflict,
    DomainError,
    NotFound,
    QuotaExceeded,
    RuleViolation,
    ServiceUnavailable,
)
from .responses import error_body

logger = logging.getLogger("api.errors")

GENERIC_MESSAGE = "Something went wrong on our side. Please try again later."

STATUS_BY_EXCEPTION = (
    (NotFound, status.HTTP_404_NOT_FOUND),
    (QuotaExceeded, status.HTTP_403_FORBIDDEN),
    (AccessDenied, status.HTTP_403_FORBIDDEN),
    (AuthenticationError, status.HTTP_401_UNAUTHORIZED),
    (Conflict, status.HTTP_409_CONFLICT),
    (RuleViolation, status.HTTP_422_UNPROCESSABLE_ENTITY),
    (ServiceUnavailable, status.HTTP_503_SERVICE_UNAVAILABLE),
)


def _status_for(exc: DomainError) -> int:
    for exc_type, code in STATUS_BY_EXCEPTION:
        if isinstance(exc, exc_type):
            return code
    return status.HTTP_400_BAD_REQUEST


def _unexpected(exc: Exception, context) -> Response:
    reference = uuid.uuid4().hex[:12]
    view = context.get("view")
    logger.error("unhandled %s in %s [ref %s]", type(exc).__name__, type(view).__name__ if view else "?",
                 reference, exc_info=exc)
    set_rollback()
    return Response(error_body("server_error", GENERIC_MESSAGE, {"reference": reference}),
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR)


def envelope_exception_handler(exc, context):
    if isinstance(exc, DomainError):
        return Response(error_body(exc.code, exc.message, exc.details), status=_status_for(exc))
    if isinstance(exc, DjangoValidationError):
        return Response(error_body("invalid", "Invalid request.", exc.messages), status=status.HTTP_400_BAD_REQUEST)
    response = drf_exception_handler(exc, context)
    if response is None:
        return _unexpected(exc, context)
    codes = exc.get_codes() if hasattr(exc, "get_codes") else None
    code = codes if isinstance(codes, str) else getattr(exc, "default_code", "error")
    data = response.data
    message = data.get("detail", "Invalid request.") if isinstance(data, dict) else "Invalid request."
    details = None if isinstance(data, dict) and set(data) == {"detail"} else data
    response.data = error_body(str(code), str(message), details)
    return response
