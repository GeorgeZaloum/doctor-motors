"""Who is calling, read from the authenticated request (JWT claims). Generic: no module, no rule."""
from dataclasses import dataclass

from .roles import Role

CUSTOMER_ROLE = Role.CUSTOMER.value  # every signed-in person without a staff role acts as a customer


@dataclass(frozen=True)
class RequestContext:
    user_id: int
    role: str
    branch_id: int | None  # None for customers and for staff who work across every branch

    @property
    def is_staff(self) -> bool:
        return self.role != CUSTOMER_ROLE


def get_context(request) -> RequestContext:
    claims = request.auth if request.auth is not None else {}
    return RequestContext(
        user_id=request.user.id,
        role=claims.get("role") or CUSTOMER_ROLE,
        branch_id=claims.get("branch_id"),
    )


def language_of(request) -> str:
    """`ar` or `en`, from the request's Accept-Language (LocaleMiddleware)."""
    return "en" if str(getattr(request, "LANGUAGE_CODE", "ar")).startswith("en") else "ar"
