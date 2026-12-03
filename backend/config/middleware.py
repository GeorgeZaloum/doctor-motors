"""Audit trail of staff writes (composition root: it only calls the audit module's public API).

DRF authenticates inside the view, so the middleware reads the result after the response: the request
carries the authenticated user and token claims by then. Bodies are never recorded.
"""
import logging

from apps.audit.public import record_staff_action
from shared.roles import Role
from shared.throttling import client_address

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
logger = logging.getLogger("audit")


class AuditTrailMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method in WRITE_METHODS:
            self._record(request, response)
        return response

    @staticmethod
    def _record(request, response) -> None:
        drf_request = getattr(response, "renderer_context", {}).get("request") if hasattr(response, "renderer_context") else None
        auth = getattr(drf_request, "auth", None) if drf_request is not None else None
        user = getattr(drf_request, "user", None) if drf_request is not None else None
        if not auth or not getattr(user, "is_authenticated", False):
            return
        role = auth.get("role") or Role.CUSTOMER
        if role == Role.CUSTOMER:
            return
        try:
            record_staff_action(user_id=user.id, role=role, branch_id=auth.get("branch_id"), method=request.method,
                                path=request.path, status_code=response.status_code,
                                ip_address=client_address(request))
        except Exception:  # noqa: BLE001 - the audit must never break the answer the person already got
            logger.exception("could not record an audit entry")
