import io

import pytest
from django.core.management import call_command

from apps.catalog import checklist
from apps.catalog.models import CarModel, Make
from tests.support import data, jpeg  # noqa: F401  (jpeg is re-used by this package's tests)


@pytest.fixture
def seeded(db):
    call_command("seed_catalog", stdout=io.StringIO())


@pytest.fixture
def corolla(seeded) -> tuple[int, int]:
    make = Make.objects.get(slug="toyota")
    return make.id, CarModel.objects.get(make=make, slug="corolla").id


def car_payload(make_model, branch_id, **overrides) -> dict:
    make_id, model_id = make_model
    return {
        "usage": "sale", "branch_id": branch_id, "make_id": make_id, "model_id": model_id,
        "vin": "JTDBR32E720123456", "year": 2021, "body_type": "sedan", "condition": "used", "fuel_type": "petrol",
        "transmission": "automatic", "drivetrain": "fwd", "engine_capacity_cc": 1600, "exterior_color": "White",
        "mileage_km": 45000, "list_price": "18500.00", "floor_price": "17000.00", "cost_price": "15000.00",
        "features": ["abs", "rear_camera"], **overrides,
    }


@pytest.fixture
def sales_manager(make_staff, branch):
    return make_staff("sales_manager", branch)


@pytest.fixture
def inspector(make_staff, branch):
    return make_staff("inspector", branch)


@pytest.fixture
def add_car(sales_manager, corolla, branch):
    def _add(client=None, **overrides) -> dict:
        return data((client or sales_manager.client).post("/api/v1/catalog/vehicles/",
                                                         car_payload(corolla, branch, **overrides), format="json"))
    return _add


def inspect(inspector_client, vehicle_id: int, *, fail: tuple[str, ...] = (), attention: tuple[str, ...] = ()) -> dict:
    report = data(inspector_client.post(f"/api/v1/catalog/vehicles/{vehicle_id}/inspections/",
                                        {"odometer_km": 45100}, format="json"))
    items = []
    for code, (category, _item) in checklist.ITEMS.items():
        result = "fail" if code in fail else "attention" if code in attention else "pass"
        items.append({"code": code, "result": "na" if category.code == "ev_hybrid" else result})
    data(inspector_client.put(f"/api/v1/catalog/inspections/{report['id']}/items/", {"items": items}, format="json"))
    return data(inspector_client.post(f"/api/v1/catalog/inspections/{report['id']}/complete/",
                                      {"summary_en": "Clean car"}, format="json"))


@pytest.fixture
def listed_car(add_car, sales_manager, inspector) -> dict:
    car = add_car()
    data(sales_manager.client.post(f"/api/v1/catalog/vehicles/{car['id']}/photos/", {"image": jpeg()},
                                   format="multipart"))
    inspect(inspector.client, car["id"])
    return data(sales_manager.client.post(f"/api/v1/catalog/vehicles/{car['id']}/move/", {"to_status": "available"},
                                          format="json"))
