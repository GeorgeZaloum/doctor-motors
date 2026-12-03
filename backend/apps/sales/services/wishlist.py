"""A customer's wishlist and saved searches (alerts are sent by the notifications module)."""
import json

from django.db import IntegrityError, transaction
from django.db.models import QuerySet

from shared.events import publish
from shared.exceptions import NotFound, RuleViolation

from ..models import SavedSearch, WishlistItem
from ..public.events import WishlistPriceDropped
from . import stock

MAX_ITEMS = 50
MAX_SEARCHES = 10
MAX_FILTER_BYTES = 2000


def items(*, customer_user_id: int) -> QuerySet[WishlistItem]:
    return WishlistItem.objects.filter(customer_user_id=customer_user_id)


@transaction.atomic
def add(*, customer_user_id: int, vehicle_id: int) -> WishlistItem:
    stock.car_on_sale(vehicle_id, statuses=("available", "reserved"))
    if items(customer_user_id=customer_user_id).count() >= MAX_ITEMS:
        raise RuleViolation(f"A wishlist holds at most {MAX_ITEMS} cars.")
    try:
        with transaction.atomic():
            return WishlistItem.objects.create(customer_user_id=customer_user_id, vehicle_id=vehicle_id)
    except IntegrityError:
        return WishlistItem.objects.get(customer_user_id=customer_user_id, vehicle_id=vehicle_id)


def remove(*, customer_user_id: int, vehicle_id: int) -> None:
    WishlistItem.objects.filter(customer_user_id=customer_user_id, vehicle_id=vehicle_id).delete()


def searches(*, customer_user_id: int) -> QuerySet[SavedSearch]:
    return SavedSearch.objects.filter(customer_user_id=customer_user_id)


@transaction.atomic
def save_search(*, customer_user_id: int, name: str, filters: dict, notify: bool = True) -> SavedSearch:
    if len(json.dumps(filters)) > MAX_FILTER_BYTES or not all(isinstance(k, str) for k in filters):
        raise RuleViolation("These filters are too large.")
    if searches(customer_user_id=customer_user_id).count() >= MAX_SEARCHES:
        raise RuleViolation(f"At most {MAX_SEARCHES} saved searches.")
    return SavedSearch.objects.create(customer_user_id=customer_user_id, name=name.strip(), filters=filters,
                                      notify=notify)


def delete_search(*, customer_user_id: int, search_id: int) -> None:
    if not SavedSearch.objects.filter(pk=search_id, customer_user_id=customer_user_id).delete()[0]:
        raise NotFound("Saved search not found.")


def announce_price_drop(*, vehicle_id: int, old_price, new_price) -> int:
    """A car got cheaper: tell everyone who keeps it on their wishlist. Returns how many were told."""
    owners = tuple(WishlistItem.objects.filter(vehicle_id=vehicle_id).values_list("customer_user_id", flat=True))
    if owners:
        publish(WishlistPriceDropped(vehicle_id=vehicle_id, customer_user_ids=owners, old_price=old_price,
                                     new_price=new_price))
    return len(owners)
