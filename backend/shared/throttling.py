"""Brute-force protection for the unauthenticated endpoints (login, refresh, invitations).

Two buckets, so neither a shared front nor a spoofed header defeats them:

- per client (`AuthRateThrottle`, `AUTH_THROTTLE_RATE`): keyed on the caller's address. Every browser
  reaches the API through the web app's server (the BFF), so the TCP peer is that server for everyone;
  the real address counts only when the BFF passes it with the shared secret (`BFF_SHARED_SECRET`), and
  the BFF passes it only when a trusted reverse proxy set it. Without one this bucket stays out of the way
  instead of becoming one bucket that one client could fill for everybody.
- per account (`AccountRateThrottle`, `AUTH_ACCOUNT_THROTTLE_RATE`): keyed on what the view says the
  attempt is about (`throttle_account(request)` - the email typed, the user a refresh token belongs to).
  Rotating addresses does not help against it.

Rates are read from settings at request time, so they can be tuned per environment. Generic: no module.
"""
from django.conf import settings
from django.utils.crypto import constant_time_compare
from rest_framework.throttling import SimpleRateThrottle


def client_address(request) -> str | None:
    """The real client's address when the BFF vouched for it; the TCP peer for a direct call; None when
    the call came through the BFF without an address it could trust."""
    secret = getattr(settings, "BFF_SHARED_SECRET", "")
    if secret and constant_time_compare(request.META.get("HTTP_X_BFF_SECRET", ""), secret):
        return request.META.get("HTTP_X_CLIENT_IP", "").strip()[:64] or None
    return request.META.get("REMOTE_ADDR")


class AuthRateThrottle(SimpleRateThrottle):
    scope = "auth"

    def get_rate(self):
        return getattr(settings, "AUTH_THROTTLE_RATE", "20/min")

    def get_cache_key(self, request, view):
        address = client_address(request)
        return None if address is None else self.cache_format % {"scope": self.scope, "ident": address}


class AccountRateThrottle(SimpleRateThrottle):
    scope = "auth-account"

    def get_rate(self):
        return getattr(settings, "AUTH_ACCOUNT_THROTTLE_RATE", "10/min")

    def allow_request(self, request, view):
        # A view may name a stricter setting for its own bucket (e.g. password reset: a few an hour).
        setting = getattr(view, "account_throttle_rate_setting", None)
        if setting:
            self.rate = getattr(settings, setting)
            self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        account = view.throttle_account(request)
        return None if not account else self.cache_format % {"scope": self.scope, "ident": account}


class PublicRateThrottle(SimpleRateThrottle):
    """A ceiling for requests without a session (the showroom, the calculators, the website forms), per client.
    Signed-in requests are not counted here: their sensitive endpoints carry their own throttles."""

    scope = "public"

    def get_rate(self):
        return getattr(settings, "ANON_THROTTLE_RATE", "120/min")

    def allow_request(self, request, view):
        self.rate = self.get_rate()
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        if getattr(request, "user", None) is not None and request.user.is_authenticated:
            return None
        address = client_address(request)
        return None if address is None else self.cache_format % {"scope": self.scope, "ident": address}
