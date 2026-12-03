"""Seeing what production does (composition root): a request id on every request and log line, and
error tracking with Sentry when SENTRY_DSN is set.

The id comes from the caller's `X-Request-ID` (the web app's server or the load balancer) or is made here,
is sent back in the response, is written into every log line of the request, and tags the Sentry event -
so one id from a customer's error report finds everything that request did, across modules.
"""
import contextvars
import logging
import re
import uuid

request_id = contextvars.ContextVar("request_id", default="-")
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")  # a caller's id is reused only if it is short and plain


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        given = request.headers.get("X-Request-ID", "")
        rid = given if SAFE_ID.match(given) else uuid.uuid4().hex
        token = request_id.set(rid)
        try:
            _tag_sentry(rid)
            response = self.get_response(request)
        finally:
            request_id.reset(token)
        response["X-Request-ID"] = rid
        return response


class RequestIdFilter(logging.Filter):
    def filter(self, record):
        record.request_id = request_id.get()
        return True


def _tag_sentry(rid: str) -> None:
    try:
        import sentry_sdk
    except ImportError:
        return
    sentry_sdk.get_isolation_scope().set_tag("request_id", rid)


def init_error_tracking(*, dsn: str, environment: str, release: str, traces_sample_rate: float) -> None:
    """Sentry, without personal data: no request bodies, cookies, IPs or user details leave the server."""
    if not dsn:
        return
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(dsn=dsn, environment=environment, release=release or None, send_default_pii=False,
                    max_request_body_size="never", traces_sample_rate=traces_sample_rate,
                    integrations=[DjangoIntegration()])
