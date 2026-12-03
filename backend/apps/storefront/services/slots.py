"""Managing the six home-page offers: put an offer in a place, swap two places, hide, clear.

Only the company-wide management may do it (the system admin, or a sales/rental manager not tied to a branch):
the home page belongs to the whole company. What a slot points at is checked with its owner, so a slot can
never show a car that is not listed or an offer that is over.
"""
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.catalog.public import get_showroom_cards
from apps.promotions.public import get_campaigns_by_ids
from shared.context import RequestContext
from shared.exceptions import AccessDenied, NotFound, RuleViolation
from shared.roles import Role
from shared.uploads import clean_image

from ..models import SLOT_COUNT, CallToAction, ShowcaseSlot, SlotKind
from . import cache

MANAGERS = {Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.RENTAL_MANAGER}
TEXTS = ("headline_ar", "headline_en", "subtitle_ar", "subtitle_en", "badge_ar", "badge_en")


def ensure_may_manage(actor: RequestContext) -> None:
    if actor.role not in MANAGERS or (actor.role != Role.SYSTEM_ADMIN and actor.branch_id is not None):
        raise AccessDenied("Only the company-wide management can change the home page offers.")


def _check_position(position: int) -> None:
    if not 1 <= position <= SLOT_COUNT:
        raise NotFound("There is no such place on the home page.")


def listing() -> QuerySet[ShowcaseSlot]:
    return ShowcaseSlot.objects.all()


def _check_targets(*, kind: str, vehicle_id: int | None, campaign_id: int | None) -> None:
    if kind == SlotKind.VEHICLE:
        if vehicle_id is None:
            raise RuleViolation("Choose the car to show.")
        if vehicle_id not in get_showroom_cards(vehicle_ids=[vehicle_id]):
            raise RuleViolation("This car is not listed in the showroom.")
    elif campaign_id is None:
        raise RuleViolation("Choose the offer to show.")
    if campaign_id is not None:
        campaign = get_campaigns_by_ids(campaign_ids=[campaign_id]).get(campaign_id)
        if campaign is None:
            raise RuleViolation("This offer does not exist.")
        if campaign.has_ended:
            raise RuleViolation("This offer is over or switched off.")


@transaction.atomic
def assign(*, actor: RequestContext, position: int, kind: str, vehicle_id: int | None = None,
           campaign_id: int | None = None, cta: str = CallToAction.VIEW_CAR, is_active: bool = True,
           starts_at=None, ends_at=None, **texts) -> ShowcaseSlot:
    """Put an offer in a place, replacing whatever was there (its image is kept unless the target changed)."""
    ensure_may_manage(actor)
    _check_position(position)
    if kind == SlotKind.CAMPAIGN:
        vehicle_id = None
    _check_targets(kind=kind, vehicle_id=vehicle_id, campaign_id=campaign_id)
    if starts_at and ends_at and ends_at <= starts_at:
        raise RuleViolation("The end must come after the start.")
    if ends_at and ends_at <= timezone.now():
        raise RuleViolation("The end is already in the past.")
    if kind == SlotKind.CAMPAIGN and not (texts.get("headline_ar") and texts.get("headline_en")):
        raise RuleViolation("An offer on its own needs a headline in both languages.")
    slot = ShowcaseSlot.objects.select_for_update().filter(position=position).first()
    if slot is None:
        slot = ShowcaseSlot(position=position)
    elif (slot.kind, slot.vehicle_id, slot.campaign_id) != (kind, vehicle_id, campaign_id) and slot.image:
        slot.image.delete(save=False)  # the old picture belongs to the old offer
    slot.kind, slot.vehicle_id, slot.campaign_id, slot.cta = kind, vehicle_id, campaign_id, cta
    slot.is_active, slot.starts_at, slot.ends_at = is_active, starts_at, ends_at
    for name in TEXTS:
        setattr(slot, name, texts.get(name, ""))
    slot.updated_by_user_id = actor.user_id
    slot.save()
    cache.forget()
    return slot


def _slot(position: int, *, lock: bool = False) -> ShowcaseSlot:
    _check_position(position)
    rows = ShowcaseSlot.objects.select_for_update() if lock else ShowcaseSlot.objects
    slot = rows.filter(position=position).first()
    if slot is None:
        raise NotFound("This place is empty.")
    return slot


@transaction.atomic
def swap(*, actor: RequestContext, first: int, second: int) -> list[ShowcaseSlot]:
    """Exchange two places (either may be empty): the way the management reorders the offers."""
    ensure_may_manage(actor)
    _check_position(first)
    _check_position(second)
    if first == second:
        raise RuleViolation("Choose two different places.")
    slots = {slot.position: slot for slot in ShowcaseSlot.objects.select_for_update().filter(position__in=[first, second])}
    targets = {first: second, second: first}
    now = timezone.now()
    for position, slot in slots.items():
        slot.position, slot.updated_by_user_id, slot.updated_at = targets[position], actor.user_id, now
    # One UPDATE for both rows; the unique check is deferred to commit, so the exchange is allowed.
    ShowcaseSlot.objects.bulk_update(slots.values(), ["position", "updated_by_user_id", "updated_at"])
    cache.forget()
    return list(ShowcaseSlot.objects.filter(position__in=[first, second]))


@transaction.atomic
def set_active(*, actor: RequestContext, position: int, is_active: bool) -> ShowcaseSlot:
    ensure_may_manage(actor)
    slot = _slot(position, lock=True)
    slot.is_active, slot.updated_by_user_id = is_active, actor.user_id
    slot.save(update_fields=["is_active", "updated_by_user_id", "updated_at"])
    cache.forget()
    return slot


@transaction.atomic
def set_image(*, actor: RequestContext, position: int, upload) -> ShowcaseSlot:
    ensure_may_manage(actor)
    slot = _slot(position, lock=True)
    if slot.image:
        slot.image.delete(save=False)
    slot.image, slot.updated_by_user_id = clean_image(upload), actor.user_id
    slot.save(update_fields=["image", "updated_by_user_id", "updated_at"])
    cache.forget()
    return slot


@transaction.atomic
def clear(*, actor: RequestContext, position: int) -> None:
    ensure_may_manage(actor)
    slot = _slot(position, lock=True)
    if slot.image:
        slot.image.delete(save=False)
    slot.delete()
    cache.forget()
