"""Who may change the rental fleet's prices and terms."""
from shared.context import RequestContext
from shared.exceptions import AccessDenied
from shared.roles import Role

MANAGES = {Role.SYSTEM_ADMIN, Role.RENTAL_MANAGER}


def ensure_manager(actor: RequestContext) -> None:
    if actor.role not in MANAGES:
        raise AccessDenied("A rental manager must do this.")
