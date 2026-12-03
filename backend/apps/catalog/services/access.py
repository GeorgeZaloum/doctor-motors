"""Who may change which car. A manager tied to a branch sees the others' cars but changes only their own;
a car outside the caller's reach answers 404, never 403, so ids cannot be probed."""
from shared.context import RequestContext
from shared.exceptions import AccessDenied, NotFound
from shared.roles import Role

from ..models import Vehicle

# Which fleet each role manages.
MANAGED_USAGES = {
    Role.SYSTEM_ADMIN: {"sale", "rental"},
    Role.SALES_MANAGER: {"sale"},
    Role.RENTAL_MANAGER: {"rental"},
}
SEES_COST = {Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER, Role.ACCOUNTANT}
SEES_FLOOR = SEES_COST | {Role.SALES_AGENT}
INSPECTS = {Role.INSPECTOR, Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER}


def hidden_price_fields(role: str) -> tuple[str, ...]:
    """What a role may not see of a car's money: the purchase cost and the lowest acceptable price."""
    if role in SEES_COST:
        return ()
    return ("cost_price",) if role in SEES_FLOOR else ("cost_price", "floor_price")


def can_manage_usage(actor: RequestContext, usage: str) -> bool:
    return usage in MANAGED_USAGES.get(actor.role, set())


def ensure_can_create(actor: RequestContext, *, usage: str, branch_id: int) -> None:
    if not can_manage_usage(actor, usage):
        raise AccessDenied("You cannot add cars to this fleet.")
    if actor.branch_id is not None and actor.branch_id != branch_id:
        raise AccessDenied("You can only add cars to your own branch.")


def ensure_can_manage(actor: RequestContext, vehicle: Vehicle) -> None:
    if not can_manage_usage(actor, vehicle.usage) or (actor.branch_id is not None and actor.branch_id != vehicle.branch_id):
        raise NotFound("Vehicle not found.")


def ensure_can_inspect(actor: RequestContext, vehicle: Vehicle) -> None:
    if actor.role not in INSPECTS:
        raise AccessDenied("Only inspectors and managers run the Doctor Check.")
    if actor.branch_id is not None and actor.branch_id != vehicle.branch_id:
        raise NotFound("Vehicle not found.")
