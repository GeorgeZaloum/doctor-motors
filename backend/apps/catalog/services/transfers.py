"""Moving a car from one branch to another. While on the road it cannot be sold, reserved or rented."""
from django.db import transaction
from django.db.models import QuerySet

from apps.branches.public import ensure_branch_offers
from shared.context import RequestContext
from shared.exceptions import NotFound, RuleViolation

from ..models import TransferStatus, VehicleTransfer
from ..vocabulary import VehicleStatus as S
from . import access
from .vehicles import SERVICE_FOR_USAGE, locked_vehicle, record_move

MOVABLE = {S.DRAFT, S.AVAILABLE, S.MAINTENANCE}


@transaction.atomic
def start(*, actor: RequestContext, vehicle_id: int, to_branch_id: int, note: str = "") -> VehicleTransfer:
    vehicle = locked_vehicle(vehicle_id)
    access.ensure_can_manage(actor, vehicle)
    if vehicle.status not in MOVABLE:
        raise RuleViolation(f"A car that is {vehicle.status} cannot be moved.")
    if to_branch_id == vehicle.branch_id:
        raise RuleViolation("The car is already at this branch.")
    ensure_branch_offers(branch_id=to_branch_id, service=SERVICE_FOR_USAGE[vehicle.usage])
    transfer = VehicleTransfer.objects.create(vehicle=vehicle, from_branch_id=vehicle.branch_id,
                                              to_branch_id=to_branch_id, previous_status=vehicle.status,
                                              requested_by_user_id=actor.user_id, note=note)
    record_move(vehicle, S.IN_TRANSIT, by_user_id=actor.user_id, reason=f"transfer {transfer.id}")
    vehicle.save(update_fields=["status", "updated_at"])
    return transfer


def _open(transfer_id: int) -> VehicleTransfer:
    transfer = (VehicleTransfer.objects.select_for_update().filter(pk=transfer_id, status=TransferStatus.IN_TRANSIT)
                .first())
    if transfer is None:
        raise NotFound("Open transfer not found.")
    return transfer


@transaction.atomic
def complete(*, actor: RequestContext, transfer_id: int) -> VehicleTransfer:
    """Confirmed by someone at the destination (or company-wide)."""
    transfer = _open(transfer_id)
    vehicle = locked_vehicle(transfer.vehicle_id)
    if not access.can_manage_usage(actor, vehicle.usage) or actor.branch_id not in (None, transfer.to_branch_id):
        raise NotFound("Open transfer not found.")
    record_move(vehicle, transfer.previous_status, by_user_id=actor.user_id, reason=f"arrived, transfer {transfer.id}")
    vehicle.branch_id = transfer.to_branch_id
    vehicle.save(update_fields=["status", "branch_id", "updated_at"])
    transfer.status, transfer.completed_by_user_id = TransferStatus.COMPLETED, actor.user_id
    transfer.save(update_fields=["status", "completed_by_user_id", "updated_at"])
    return transfer


@transaction.atomic
def cancel(*, actor: RequestContext, transfer_id: int) -> VehicleTransfer:
    transfer = _open(transfer_id)
    vehicle = locked_vehicle(transfer.vehicle_id)
    access.ensure_can_manage(actor, vehicle)
    record_move(vehicle, transfer.previous_status, by_user_id=actor.user_id, reason=f"transfer {transfer.id} cancelled")
    vehicle.save(update_fields=["status", "updated_at"])
    transfer.status = TransferStatus.CANCELLED
    transfer.save(update_fields=["status", "updated_at"])
    return transfer


def listing(*, branch_id: int | None = None, status: str | None = None) -> QuerySet[VehicleTransfer]:
    rows = VehicleTransfer.objects.select_related("vehicle")
    if branch_id is not None:
        rows = rows.filter(to_branch_id=branch_id) | rows.filter(from_branch_id=branch_id)
    if status:
        rows = rows.filter(status=status)
    return rows
