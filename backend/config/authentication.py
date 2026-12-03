"""JWT authentication that re-checks the session on every request (composition root, identity's public API).

A token stops working the moment its stamp is no longer current: the password changed, the person signed
out everywhere, the account was suspended, or the staff role or branch changed.
"""
from rest_framework import exceptions
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.identity.public import session_is_current


class SessionAwareJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        if not session_is_current(user_id=user.id, stamp=token.get("stamp")):
            raise exceptions.AuthenticationFailed("Your session ended. Sign in again.", code="session_ended")
        return user, token
