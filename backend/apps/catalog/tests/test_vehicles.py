import pytest
from rest_framework.test import APIClient

from tests.support import data

from .conftest import car_payload, inspect, jpeg

pytestmark = pytest.mark.django_db


def test_options_describe_the_dynamic_form(seeded):
    options = data(APIClient().get("/api/v1/catalog/options/"))
    fuels = {row["value"]: row["ar"] for row in options["fuel_types"]}
    assert {"petrol", "diesel", "hybrid", "plug_in_hybrid", "electric"} <= set(fuels)
    assert fuels["diesel"] == "ديزل (مازوت)"
    assert options["doctor_check_items"] == sum(len(c["items"]) for c in options["doctor_check"])


def test_spec_rules(add_car, sales_manager, corolla, branch):
    client = sales_manager.client
    electric_with_engine = car_payload(corolla, branch, vin="5YJ3E1EA7KF000001", fuel_type="electric",
                                       transmission="single_speed", battery_kwh="75.0")
    response = client.post("/api/v1/catalog/vehicles/", electric_with_engine, format="json")
    assert response.status_code == 422 and "engine_capacity_cc" in response.json()["error"]["details"]
    electric = {**electric_with_engine, "engine_capacity_cc": None}
    assert client.post("/api/v1/catalog/vehicles/", electric, format="json").status_code == 201
    no_battery = car_payload(corolla, branch, vin="5YJ3E1EA7KF000002", fuel_type="plug_in_hybrid")
    assert client.post("/api/v1/catalog/vehicles/", no_battery, format="json").status_code == 422
    bad_vin = car_payload(corolla, branch, vin="JTDBR32E72O123456")  # letter O is not allowed
    assert client.post("/api/v1/catalog/vehicles/", bad_vin, format="json").status_code == 422
    floor_above_list = car_payload(corolla, branch, vin="JTDBR32E720999999", floor_price="20000")
    assert client.post("/api/v1/catalog/vehicles/", floor_above_list, format="json").status_code == 422
    claimed_certified = car_payload(corolla, branch, vin="JTDBR32E720888888", condition="certified")
    assert client.post("/api/v1/catalog/vehicles/", claimed_certified, format="json").status_code == 422


def test_duplicate_vin_is_a_conflict(add_car, sales_manager, corolla, branch):
    add_car()
    again = sales_manager.client.post("/api/v1/catalog/vehicles/", car_payload(corolla, branch), format="json")
    assert again.status_code == 409


def test_fleet_and_branch_limits(add_car, make_staff, make_branch, corolla, branch):
    rental_manager = make_staff("rental_manager", branch)
    other_branch = make_branch("aleppo", name_en="Aleppo")
    assert rental_manager.client.post("/api/v1/catalog/vehicles/", car_payload(corolla, branch),
                                      format="json").status_code == 403  # sale fleet is not theirs
    car = add_car()
    away_manager = make_staff("sales_manager", other_branch, email="away@dm.test")
    assert away_manager.client.patch(f"/api/v1/catalog/vehicles/{car['id']}/", {"trim": "GLi"},
                                     format="json").status_code == 404
    agent = make_staff("sales_agent", branch)
    assert agent.client.patch(f"/api/v1/catalog/vehicles/{car['id']}/", {"trim": "GLi"}, format="json").status_code == 403


def test_price_visibility_by_role(add_car, make_staff, branch):
    car = add_car()
    agent = make_staff("sales_agent", branch)
    inspector_seen = make_staff("inspector", branch, email="insp2@dm.test")
    accountant = make_staff("accountant")
    as_agent = data(agent.client.get(f"/api/v1/catalog/vehicles/{car['id']}/"))
    as_inspector = data(inspector_seen.client.get(f"/api/v1/catalog/vehicles/{car['id']}/"))
    as_accountant = data(accountant.client.get(f"/api/v1/catalog/vehicles/{car['id']}/"))
    assert "floor_price" in as_agent and "cost_price" not in as_agent
    assert "floor_price" not in as_inspector and "cost_price" not in as_inspector
    assert as_accountant["cost_price"] == "15000.00"


def test_listing_needs_photo_and_doctor_check(add_car, sales_manager, inspector):
    car = add_car()
    publish = lambda: sales_manager.client.post(f"/api/v1/catalog/vehicles/{car['id']}/move/",
                                                {"to_status": "available"}, format="json")
    blocked = publish()
    assert blocked.status_code == 422
    assert set(blocked.json()["error"]["details"]["missing"]) == {"photos", "doctor_check"}
    data(sales_manager.client.post(f"/api/v1/catalog/vehicles/{car['id']}/photos/", {"image": jpeg()},
                                   format="multipart"))
    inspect(inspector.client, car["id"])
    assert data(publish())["status"] == "available"


def test_public_showroom_hides_drafts_and_internal_data(listed_car, add_car):
    add_car(vin="JTDBR32E720654321")  # still a draft
    rows = data(APIClient().get("/api/v1/catalog/showroom/"))
    assert [row["id"] for row in rows] == [listed_car["id"]]
    detail = data(APIClient().get(f"/api/v1/catalog/showroom/{listed_car['id']}/"))
    assert not {"vin", "cost_price", "floor_price", "plate_number"} & set(detail)
    assert detail["vin_tail"] == "123456" and detail["doctor_grade"] == "A"


def test_showroom_filters_and_sorting(listed_car, add_car, sales_manager, inspector):
    second = add_car(vin="KMHD841CBLU000001", year=2018, list_price="9900.00", floor_price="9000.00",
                     fuel_type="diesel", engine_capacity_cc=1600)
    data(sales_manager.client.post(f"/api/v1/catalog/vehicles/{second['id']}/photos/", {"image": jpeg()},
                                   format="multipart"))
    inspect(inspector.client, second["id"])
    data(sales_manager.client.post(f"/api/v1/catalog/vehicles/{second['id']}/move/", {"to_status": "available"},
                                   format="json"))
    get = lambda query: [row["id"] for row in data(APIClient().get(f"/api/v1/catalog/showroom/?{query}"))]
    assert get("fuel_type=diesel") == [second["id"]]
    assert get("price_max=10000") == [second["id"]]
    assert get("sort=price_desc") == [listed_car["id"], second["id"]]
    assert get("year_min=2020") == [listed_car["id"]]
    assert set(get("features=rear_camera&features=abs")) == {listed_car["id"], second["id"]}
    assert get("features=sunroof") == []
    assert get("search=corolla&sort=price_asc") == [second["id"], listed_car["id"]]
    assert APIClient().get("/api/v1/catalog/showroom/?sort=drop_table").status_code == 400


def test_price_changes_are_kept(listed_car, sales_manager):
    data(sales_manager.client.patch(f"/api/v1/catalog/vehicles/{listed_car['id']}/", {"list_price": "17900.00"},
                                    format="json"))
    history = data(sales_manager.client.get(f"/api/v1/catalog/vehicles/{listed_car['id']}/history/"))
    assert [p["new_price"] for p in history["prices"]] == ["17900.00", "18500.00"]
    assert [s["to_status"] for s in history["statuses"]] == ["available"]


def test_manual_moves_cannot_sell_or_reserve(listed_car, sales_manager):
    for target in ("sold", "reserved", "rented"):
        response = sales_manager.client.post(f"/api/v1/catalog/vehicles/{listed_car['id']}/move/",
                                             {"to_status": target}, format="json")
        assert response.status_code == 400


def test_photo_rules(add_car, sales_manager):
    car = add_car()
    url = f"/api/v1/catalog/vehicles/{car['id']}/photos/"
    first = data(sales_manager.client.post(url, {"image": jpeg()}, format="multipart"))
    second = data(sales_manager.client.post(url, {"image": jpeg("b.jpg")}, format="multipart"))
    assert first["is_cover"] and not second["is_cover"]
    data(sales_manager.client.post(f"{url}{second['id']}/cover/"))
    assert sales_manager.client.put(f"{url}order/", {"photo_ids": [second["id"]]}, format="json").status_code == 422
    assert sales_manager.client.put(f"{url}order/", {"photo_ids": [second["id"], first["id"]]},
                                    format="json").status_code == 204
    assert sales_manager.client.post(url, {"image": jpeg("x.gif")}, format="multipart").status_code == 201
