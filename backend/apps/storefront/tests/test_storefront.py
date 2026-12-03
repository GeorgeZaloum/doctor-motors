"""The six home-page offers, driven through the API the way the management and the website use it."""
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from tests.support import data, jpeg

pytestmark = pytest.mark.django_db

NOW = timezone.now()
WINDOW = {"starts_at": (NOW - timedelta(days=1)).isoformat(), "ends_at": (NOW + timedelta(days=10)).isoformat()}
SLOTS = "/api/v1/storefront/manage/slots/"


@pytest.fixture
def manager(make_staff):
    return make_staff("sales_manager")


@pytest.fixture
def car(make_listed_car) -> dict:
    return make_listed_car()


def campaign(manager, value="10", **extra) -> dict:
    return data(manager.client.post("/api/v1/promotions/campaigns/", {
        "name_ar": "عرض الشتاء", "name_en": "Winter offer", **WINDOW,
        "rules": [{"applies_to": "sale", "kind": "percent", "value": value}], **extra}, format="json"))


def put_slot(who, position: int, **body):
    return who.client.put(f"{SLOTS}{position}/", body, format="json")


def showcase() -> list[dict]:
    cache.clear()
    return data(APIClient().get("/api/v1/storefront/showcase/"))


def test_a_car_with_its_offer_shows_with_the_discounted_price(manager, car):
    offer = campaign(manager)
    response = put_slot(manager, 1, kind="vehicle", vehicle_id=car["id"], campaign_id=offer["id"],
                        badge_ar="حصري", badge_en="Exclusive")
    assert response.status_code == 200, response.content
    [entry] = showcase()
    assert entry["position"] == 1 and entry["vehicle"]["id"] == car["id"]
    assert entry["headline_en"] == entry["vehicle"]["title_en"]  # no own headline: the car's name
    assert entry["subtitle_en"] == "Winter offer" and entry["badge_en"] == "Exclusive"
    assert (entry["price"]["list_price"], entry["price"]["final_price"], entry["price"]["discount"]) == \
        ("18500.00", "16650.00", "1850.00")
    assert entry["image"] and entry["campaign"]["headline_kind"] == "percent"
    assert entry["offer_ends_at"]
    assert "cost_price" not in str(entry) and "floor_price" not in str(entry)


def test_six_places_only_and_swapping_reorders_them(manager, car, make_listed_car):
    other = make_listed_car(vin="JTDBR32E720654321")
    put_slot(manager, 1, kind="vehicle", vehicle_id=car["id"])
    put_slot(manager, 4, kind="vehicle", vehicle_id=other["id"])
    assert put_slot(manager, 7, kind="vehicle", vehicle_id=car["id"]).status_code == 404
    assert [(e["position"], e["vehicle"]["id"]) for e in showcase()] == [(1, car["id"]), (4, other["id"])]
    swapped = manager.client.post(f"{SLOTS}swap/", {"first": 1, "second": 4}, format="json")
    assert swapped.status_code == 200
    assert [(e["position"], e["vehicle"]["id"]) for e in showcase()] == [(1, other["id"]), (4, car["id"])]
    manager.client.post(f"{SLOTS}swap/", {"first": 4, "second": 6}, format="json")  # into an empty place
    assert [e["position"] for e in showcase()] == [1, 6]
    board = data(manager.client.get(SLOTS))
    assert [e["status"] for e in board] == ["live", "empty", "empty", "empty", "empty", "live"]


def test_targets_are_checked_with_their_owners(manager, car):
    assert put_slot(manager, 2, kind="vehicle", vehicle_id=999999).status_code == 422
    assert put_slot(manager, 2, kind="vehicle").status_code == 422
    assert put_slot(manager, 2, kind="campaign", campaign_id=999999, headline_ar="x",
                    headline_en="x").status_code == 422
    offer = campaign(manager)
    assert put_slot(manager, 2, kind="campaign", campaign_id=offer["id"]).status_code == 422  # needs a headline
    ended = campaign(manager, starts_at=(NOW - timedelta(days=5)).isoformat(),
                     ends_at=(NOW - timedelta(days=1)).isoformat())
    assert put_slot(manager, 2, kind="vehicle", vehicle_id=car["id"], campaign_id=ended["id"]).status_code == 422
    assert put_slot(manager, 2, kind="campaign", campaign_id=offer["id"], headline_ar="موسم الإيجار",
                    headline_en="Rental season", cta="rent").status_code == 200
    [entry] = showcase()
    assert entry["kind"] == "campaign" and entry["vehicle"] is None and entry["price"] is None


def test_a_car_that_leaves_the_showroom_drops_out_by_itself(manager, car):
    put_slot(manager, 3, kind="vehicle", vehicle_id=car["id"])
    assert len(showcase()) == 1
    moved = manager.client.post(f"/api/v1/catalog/vehicles/{car['id']}/move/",
                                {"to_status": "draft", "reason": "new photos"}, format="json")
    assert moved.status_code == 200, moved.content
    assert showcase() == []
    assert data(manager.client.get(SLOTS))[2]["status"] == "car_unavailable"


def test_hidden_scheduled_and_expired_places_are_not_public(manager, car):
    later = (timezone.now() + timedelta(days=2)).isoformat()
    put_slot(manager, 1, kind="vehicle", vehicle_id=car["id"], starts_at=later)
    put_slot(manager, 2, kind="vehicle", vehicle_id=car["id"])
    assert [e["position"] for e in showcase()] == [2]
    assert manager.client.patch(f"{SLOTS}2/active/", {"is_active": False}, format="json").status_code == 200
    assert showcase() == []
    past = (timezone.now() - timedelta(hours=1)).isoformat()
    assert put_slot(manager, 3, kind="vehicle", vehicle_id=car["id"], ends_at=past).status_code == 422
    assert [e["status"] for e in data(manager.client.get(SLOTS))][:2] == ["scheduled", "hidden"]


def test_a_change_clears_the_cached_showcase_at_once(manager, car):
    cache.clear()
    put_slot(manager, 1, kind="vehicle", vehicle_id=car["id"])
    assert len(data(APIClient().get("/api/v1/storefront/showcase/"))) == 1  # cached now
    assert manager.client.delete(f"{SLOTS}1/").status_code == 204
    assert data(APIClient().get("/api/v1/storefront/showcase/")) == []


def test_own_image_replaces_the_cover_photo(manager, car):
    put_slot(manager, 1, kind="vehicle", vehicle_id=car["id"])
    cover = showcase()[0]["image"]
    upload = manager.client.put(f"{SLOTS}1/image/", {"image": jpeg("banner.jpg")}, format="multipart")
    assert upload.status_code == 200, upload.content
    image = showcase()[0]["image"]
    assert image != cover and "/storefront/" in image
    bad = manager.client.put(f"{SLOTS}1/image/", {"image": b"not an image"}, format="multipart")
    assert bad.status_code in (400, 422)


def test_only_the_company_wide_management_may_change_it(make_staff, make_customer, branch, car):
    branch_manager = make_staff("sales_manager", branch, email="branch-sm@dm.test")
    agent = make_staff("sales_agent", branch)
    customer = make_customer()
    for who in (branch_manager, agent, customer):
        assert put_slot(who, 1, kind="vehicle", vehicle_id=car["id"]).status_code == 403
        assert who.client.get(SLOTS).status_code == 403
    assert APIClient().put(f"{SLOTS}1/", {"kind": "vehicle", "vehicle_id": car["id"]},
                           format="json").status_code == 401
    rental_manager = make_staff("rental_manager")
    assert put_slot(rental_manager, 1, kind="vehicle", vehicle_id=car["id"]).status_code == 200
