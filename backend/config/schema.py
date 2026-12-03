"""OpenAPI wiring: document the session-aware JWT authentication as a Bearer scheme."""
from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class SessionAwareJWTScheme(SimpleJWTScheme):
    target_class = "config.authentication.SessionAwareJWTAuthentication"
    name = "jwtAuth"
