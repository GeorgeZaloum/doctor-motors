"""Who in the sales team may touch what. Out of reach answers 404, never 403."""
from django.db.models import QuerySet

from shared.context import RequestContext
from shared.exceptions import AccessDenied
from shared.roles import Role

SALES_TEAM = {Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.SALES_AGENT}
MANAGERS = {Role.SYSTEM_ADMIN, Role.SALES_MANAGER}


def ensure_team(actor: RequestContext) -> None:
    if actor.role not in SALES_TEAM:
        raise AccessDenied("This is for the sales team.")


def ensure_manager(actor: RequestContext) -> None:
    if actor.role not in MANAGERS:
        raise AccessDenied("A sales manager must do this.")


def scope(actor: RequestContext, rows: QuerySet) -> QuerySet:
    """Branch-bound staff see their branch; the rest see every branch."""
    ensure_team(actor)
    return rows if actor.branch_id is None else rows.filter(branch_id=actor.branch_id)
