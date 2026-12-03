import pytest

from tests.support import data

pytestmark = pytest.mark.django_db


def test_each_role_sees_its_own_panels(admin, make_staff, make_listed_car, branch):
    make_listed_car()
    full = data(admin.client.get("/api/v1/insights/dashboard/"))
    assert {"sales", "rentals", "money", "stock", "buying"} <= set(full)
    assert full["stock"]["for_sale"] == 1 and full["stock"]["stock_value"] == "18500.00" or \
        str(full["stock"]["stock_value"]) in ("18500.00", "18500")
    accountant = make_staff("accountant")
    money_only = data(accountant.client.get("/api/v1/insights/dashboard/"))
    assert "money" in money_only and "sales" not in money_only and "stock" not in money_only
    rental_manager = make_staff("rental_manager", branch, email="dash-rm@dm.test")
    rentals = data(rental_manager.client.get("/api/v1/insights/dashboard/?branch_id=999"))
    assert rentals["branch_id"] == branch and "rentals" in rentals and "money" not in rentals
    assert make_staff("sales_agent", branch).client.get("/api/v1/insights/dashboard/").status_code == 403


def test_period_is_checked(admin):
    assert admin.client.get("/api/v1/insights/dashboard/?since=2026-05-01&until=2026-01-01").status_code == 422
    assert admin.client.get("/api/v1/insights/dashboard/?since=2020-01-01&until=2026-01-01").status_code == 422
