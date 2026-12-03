"""Leads: interest that the sales team follows up."""
from django.db import transaction
from django.db.models import QuerySet

from apps.branches.public import ensure_branch_offers
from shared.context import RequestContext
from shared.exceptions import NotFound, RuleViolation

from ..models import Lead, LeadStatus
from . import access, stock


@transaction.atomic
def capture_from_website(**fields) -> Lead:
    return capture(source="website", **fields)


@transaction.atomic
def capture(*, branch_id: int, full_name: str, phone: str, source: str, email: str = "", message: str = "",
            vehicle_id: int | None = None, customer_user_id: int | None = None,
            assigned_user_id: int | None = None) -> Lead:
    ensure_branch_offers(branch_id=branch_id, service="sales")
    if vehicle_id is not None:
        stock.car(vehicle_id)
    return Lead.objects.create(branch_id=branch_id, full_name=full_name.strip(), phone=phone.strip(), source=source,
                               email=email.strip(), message=message.strip(), vehicle_id=vehicle_id,
                               customer_user_id=customer_user_id, assigned_user_id=assigned_user_id)


def listing(*, actor: RequestContext, status: str | None = None, mine: bool = False) -> QuerySet[Lead]:
    rows = access.scope(actor, Lead.objects.all())
    if status:
        rows = rows.filter(status=status)
    if mine:
        rows = rows.filter(assigned_user_id=actor.user_id)
    return rows


@transaction.atomic
def update(*, actor: RequestContext, lead_id: int, status: str | None = None, notes: str | None = None,
           assigned_user_id: int | None = None, lost_reason: str = "") -> Lead:
    lead = access.scope(actor, Lead.objects.select_for_update()).filter(pk=lead_id).first()
    if lead is None:
        raise NotFound("Lead not found.")
    if assigned_user_id is not None and assigned_user_id != lead.assigned_user_id:
        access.ensure_manager(actor)
        lead.assigned_user_id = assigned_user_id
    if status == LeadStatus.LOST and not lost_reason.strip():
        raise RuleViolation("Say why the lead was lost.")
    if status:
        lead.status, lead.lost_reason = status, lost_reason.strip()[:200]
    if notes is not None:
        lead.notes = notes
    lead.save()
    return lead
