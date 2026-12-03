"""Django-level error pages (outside DRF views, e.g. an unknown URL) in the same JSON envelope.
Used when DEBUG is off; never renders a stack trace."""
from django.http import JsonResponse

from shared.exception_handler import GENERIC_MESSAGE
from shared.responses import error_body


def not_found(request, exception=None):
    return JsonResponse(error_body("not_found", "The requested URL was not found."), status=404)


def server_error(request):
    return JsonResponse(error_body("server_error", GENERIC_MESSAGE), status=500)


def bad_request(request, exception=None):
    return JsonResponse(error_body("bad_request", "Bad request."), status=400)


def permission_denied(request, exception=None):
    return JsonResponse(error_body("permission_denied", "You do not have permission to do this."), status=403)
