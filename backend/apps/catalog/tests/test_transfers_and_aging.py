from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Vehicle
from tests.support import data

pytestmark = pytest.mark.django_db


def test_transfer_between_branches(listed_car, sales_manager, make_staff, make_branch):
    aleppo = make_branch("aleppo", name_en="Aleppo")
    transfer = data(sales_manager.client.post("/api/v1/catalog/transfers/", {
        "vehicle_id": listed_car["id"], "to_branch_id": aleppo}, format="json"))
    assert data(sales_manager.client.get(f"/api/v1/catalog/vehicles/{listed_car['id']}/"))["status"] == "in_transit"
    assert [r["id"] for r in data(APIClient().get("/api/v1/catalog/showroom/"))] == []  # not on sale while moving
    # The sending manager cannot confirm the arrival; someone at Aleppo does.
    assert sales_manager.client.post(f"/api/v1/catalog/transfers/{transfer['id']}/complete/").status_code == 404
    receiver = make_staff("sales_manager", aleppo, email="aleppo-manager@dm.test")
    data(receiver.client.post(f"/api/v1/catalog/transfers/{transfer['id']}/complete/"))
    car = data(receiver.client.get(f"/api/v1/catalog/vehicles/{listed_car['id']}/"))
    assert car["branch_id"] == aleppo and car["status"] == "available"


def test_transfer_rules(listed_car, sales_manager, make_branch, branch):
    rentals_only = make_branch("hama", name_en="Hama", offers_sales=False)
    to = lambda branch_id: sales_manager.client.post("/api/v1/catalog/transfers/", {
        "vehicle_id": listed_car["id"], "to_branch_id": branch_id}, format="json")
    assert to(branch).status_code == 422  # already there
    assert to(rentals_only).status_code == 422  # does not sell cars
    tartus = make_branch("tartus", name_en="Tartus")
    transfer = data(to(tartus))
    data(sales_manager.client.post(f"/api/v1/catalog/transfers/{transfer['id']}/cancel/"))
    assert data(sales_manager.client.get(f"/api/v1/catalog/vehicles/{listed_car['id']}/"))["status"] == "available"


def test_aging_report_suggests_a_markdown(listed_car, sales_manager, make_staff):
    Vehicle.objects.filter(pk=listed_car["id"]).update(listed_at=timezone.now() - timedelta(days=125))
    rows = data(sales_manager.client.get("/api/v1/catalog/vehicles/aging/"))
    assert rows[0]["days_listed"] == 125 and rows[0]["suggested_discount_percent"] == 9
    assert rows[0]["suggested_price"] == "17000.00"  # never below the floor price
    agent = make_staff("sales_agent", listed_car["branch_id"])
    assert agent.client.get("/api/v1/catalog/vehicles/aging/").status_code == 403
