"""What the home page shows: the live slots in order, each joined with its car and its offer.

A slot drops out of the public list by itself when it is hidden, outside its dates, its car is no longer listed
or its offer is over - the management sees why in `status`. Prices after the running offers come from the
price engine, so the banner never promises a discount the checkout would not give.
"""
from dataclasses import asdict

from django.conf import settings
from django.utils import timezone

from apps.catalog.public import get_showroom_cards
from apps.promotions.public import PurchaseInput, get_campaigns_by_ids, quote_price

from ..models import SLOT_COUNT, ShowcaseSlot, SlotKind
from . import cache
from .slots import listing

LIVE = "live"


def _status(slot: ShowcaseSlot, cards: dict, campaigns: dict, now) -> str:
    if not slot.is_active:
        return "hidden"
    if slot.starts_at and slot.starts_at > now:
        return "scheduled"
    if slot.ends_at and slot.ends_at <= now:
        return "expired"
    if slot.kind == SlotKind.VEHICLE and slot.vehicle_id not in cards:
        return "car_unavailable"
    campaign = campaigns.get(slot.campaign_id)
    if slot.kind == SlotKind.CAMPAIGN and (campaign is None or not campaign.is_running):
        return "offer_not_running"
    return LIVE


def _price(card) -> dict | None:
    if card is None or card.list_price is None:
        return None
    quote = quote_price(purchase=PurchaseInput(
        usage="sale", amount=card.list_price, make_id=card.make_id, model_id=card.model_id, body_type=card.body_type,
        fuel_type=card.fuel_type, condition=card.condition, branch_id=card.branch_id, year=card.year))
    return {"list_price": card.list_price, "final_price": quote.final_amount, "discount": quote.total_discount,
            "currency": settings.CURRENCY}


def _entry(slot: ShowcaseSlot, cards: dict, campaigns: dict, now) -> dict:
    card = cards.get(slot.vehicle_id)
    campaign = campaigns.get(slot.campaign_id)
    image = slot.image.url if slot.image else (card.cover_photo if card else None)
    return {
        "position": slot.position, "kind": slot.kind, "cta": slot.cta, "status": _status(slot, cards, campaigns, now),
        "is_active": slot.is_active, "starts_at": slot.starts_at, "ends_at": slot.ends_at,
        "headline_ar": slot.headline_ar or (card.title_ar if card else ""),
        "headline_en": slot.headline_en or (card.title_en if card else ""),
        "subtitle_ar": slot.subtitle_ar or (campaign.name_ar if campaign else ""),
        "subtitle_en": slot.subtitle_en or (campaign.name_en if campaign else ""),
        "badge_ar": slot.badge_ar, "badge_en": slot.badge_en, "image": image,
        "vehicle_id": slot.vehicle_id, "campaign_id": slot.campaign_id,
        "vehicle": asdict(card) if card else None,
        "campaign": asdict(campaign) if campaign and campaign.is_running else None,
        "price": _price(card),
        "offer_ends_at": min(filter(None, [slot.ends_at, campaign.ends_at if campaign and campaign.is_running else None]),
                             default=None),
    }


def _build(slots: list[ShowcaseSlot]) -> list[dict]:
    now = timezone.now()
    cards = get_showroom_cards(vehicle_ids=[slot.vehicle_id for slot in slots if slot.vehicle_id])
    campaigns = get_campaigns_by_ids(campaign_ids=[slot.campaign_id for slot in slots if slot.campaign_id])
    return [_entry(slot, cards, campaigns, now) for slot in slots]


def public_showcase() -> list[dict]:
    """The live offers, in their places. Cached for a minute; any management change clears it."""
    return cache.remember(lambda: [entry for entry in _build(list(listing())) if entry["status"] == LIVE])


def board() -> list[dict]:
    """All six places for the management page, empty ones included, each with why it is (not) live."""
    entries = {entry["position"]: entry for entry in _build(list(listing()))}
    return [entries.get(position, {"position": position, "status": "empty"}) for position in range(1, SLOT_COUNT + 1)]
