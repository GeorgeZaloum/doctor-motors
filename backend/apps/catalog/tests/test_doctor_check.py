import pytest
from rest_framework.test import APIClient

from apps.catalog import checklist
from tests.support import data

from .conftest import inspect, jpeg

pytestmark = pytest.mark.django_db


def test_scoring():
    all_pass = {code: "pass" for code in checklist.ITEMS}
    assert checklist.evaluate(all_pass).score == 100 and checklist.evaluate(all_pass).certified
    some_attention = {**all_pass, "tread_depth": "attention", "rims": "attention"}
    outcome = checklist.evaluate(some_attention)
    assert 95 <= outcome.score < 100 and outcome.grade == "A"
    critical = {**all_pass, "chassis_frame": "fail"}
    bent = checklist.evaluate(critical)
    assert bent.score == checklist.CRITICAL_CAP and not bent.certified and bent.critical_failures == ("chassis_frame",)
    not_applicable = {**all_pass, **{i.code: "na" for i in checklist.CATEGORIES[4].items}}
    assert checklist.evaluate(not_applicable).score == 100


def test_full_inspection_certifies_a_clean_car(add_car, inspector):
    car = add_car()
    report = inspect(inspector.client, car["id"])
    assert report["status"] == "completed" and report["score"] == 100 and report["certified"]
    vehicle = data(inspector.client.get(f"/api/v1/catalog/vehicles/{car['id']}/"))
    assert vehicle["condition"] == "certified" and vehicle["mileage_km"] == 45100


def test_critical_failure_blocks_certification(add_car, inspector):
    car = add_car()
    report = inspect(inspector.client, car["id"], fail=("airbags",))
    assert report["score"] <= checklist.CRITICAL_CAP and not report["certified"]
    assert data(inspector.client.get(f"/api/v1/catalog/vehicles/{car['id']}/"))["condition"] == "used"


def test_report_needs_every_item_and_is_frozen_after(add_car, inspector):
    car = add_car()
    report = data(inspector.client.post(f"/api/v1/catalog/vehicles/{car['id']}/inspections/",
                                        {"odometer_km": 45000}, format="json"))
    data(inspector.client.put(f"/api/v1/catalog/inspections/{report['id']}/items/",
                              {"items": [{"code": "chassis_frame", "result": "pass"}]}, format="json"))
    incomplete = inspector.client.post(f"/api/v1/catalog/inspections/{report['id']}/complete/", {}, format="json")
    assert incomplete.status_code == 422
    assert incomplete.json()["error"]["details"]["missing_count"] == checklist.ITEM_COUNT - 1
    unknown = inspector.client.put(f"/api/v1/catalog/inspections/{report['id']}/items/",
                                   {"items": [{"code": "flux_capacitor", "result": "pass"}]}, format="json")
    assert unknown.status_code == 422
    second = inspector.client.post(f"/api/v1/catalog/vehicles/{car['id']}/inspections/", {"odometer_km": 1},
                                   format="json")
    assert second.status_code == 409  # one open inspection per car


def test_public_verification_by_code(listed_car, inspector):
    reports = data(inspector.client.get(f"/api/v1/catalog/vehicles/{listed_car['id']}/inspections/"))
    code = reports[0]["verify_code"]
    public = data(APIClient().get(f"/api/v1/catalog/doctor-check/verify/{code.lower()}/"))
    assert public["score"] == 100 and public["make"] == "Toyota" and "inspector_user_id" not in public
    assert APIClient().get("/api/v1/catalog/doctor-check/verify/NOTAREALCODE/").status_code == 404
    latest = data(APIClient().get(f"/api/v1/catalog/showroom/{listed_car['id']}/doctor-check/"))
    assert latest["grade"] == "A"


def test_inspectors_work_only_in_their_branch(add_car, make_staff, make_branch):
    car = add_car()
    other = make_branch("homs", name_en="Homs")
    outsider = make_staff("inspector", other, email="outsider@dm.test")
    assert outsider.client.post(f"/api/v1/catalog/vehicles/{car['id']}/inspections/", {"odometer_km": 1},
                                format="json").status_code == 404
    agent = make_staff("sales_agent", other, email="agent-homs@dm.test")
    assert agent.client.post(f"/api/v1/catalog/vehicles/{car['id']}/inspections/", {"odometer_km": 1},
                             format="json").status_code == 403


def test_item_photo(add_car, inspector):
    car = add_car()
    report = data(inspector.client.post(f"/api/v1/catalog/vehicles/{car['id']}/inspections/", {"odometer_km": 1},
                                        format="json"))
    url = f"/api/v1/catalog/inspections/{report['id']}/photo/"
    assert inspector.client.post(url, {"code": "rims", "image": jpeg()}, format="multipart").status_code == 404
    data(inspector.client.put(f"/api/v1/catalog/inspections/{report['id']}/items/",
                              {"items": [{"code": "rims", "result": "attention", "note": "curb rash"}]}, format="json"))
    assert data(inspector.client.post(url, {"code": "rims", "image": jpeg()}, format="multipart"))["photo_url"]
