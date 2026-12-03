from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.acquisitions.models import PurchaseOffer, TradeInCredit
from apps.acquisitions.services import offers, purchase
from shared.exceptions import RuleViolation
from tests.support import data, jpeg

pytestmark = pytest.mark.django_db


def next_monday_at(hour: int) -> datetime:
    today = timezone.localdate()
    monday = today + timedelta(days=(0 - today.weekday()) % 7 or 7)
    return timezone.make_aware(datetime.combine(monday, datetime.min.time()).replace(hour=hour))


@pytest.fixture
def manager(make_staff, branch):
    return make_staff("sales_manager", branch)


def submit(customer, corolla_ids, branch, **extra):
    make_id, model_id = corolla_ids
    return data(customer.client.post("/api/v1/acquisitions/me/requests/", {
        "branch_id": branch, "purpose": "sell", "make_id": make_id, "model_id": model_id, "year": 2019,
        "mileage_km": 90000, "fuel_type": "petrol", "transmission": "automatic", "self_condition": "good",
        "exterior_color": "Silver", **extra}, format="json"))


def through_offer(manager, request_id, amount="11000"):
    data(manager.client.post(f"/api/v1/acquisitions/requests/{request_id}/schedule/",
                             {"at": next_monday_at(11).isoformat()}, format="json"))
    data(manager.client.post(f"/api/v1/acquisitions/requests/{request_id}/appraise/",
                             {"mileage_km": 91000, "appraised_value": "11500", "findings": "Tyres worn"}, format="json"))
    return data(manager.client.post(f"/api/v1/acquisitions/requests/{request_id}/offer/", {"amount": amount},
                                    format="json"))


def test_instant_estimate_from_reference_table(manager, corolla_ids):
    make_id, model_id = corolla_ids
    data(manager.client.post("/api/v1/acquisitions/valuation-bases/", {
        "make_id": make_id, "model_id": model_id, "year": 2019, "retail_value": "15000"}, format="json"))
    estimate = data(APIClient().post("/api/v1/acquisitions/estimate/", {
        "make_id": make_id, "model_id": model_id, "year": 2019, "mileage_km": 90000, "self_condition": "good"},
        format="json"))
    assert estimate["basis"] == "table"
    low, high = Decimal(estimate["low"]), Decimal(estimate["high"])
    assert low < high < Decimal("15000") and low % 50 == 0
    worse = data(APIClient().post("/api/v1/acquisitions/estimate/", {
        "make_id": make_id, "model_id": model_id, "year": 2019, "mileage_km": 90000, "self_condition": "poor",
        "accident_history": "major"}, format="json"))
    assert Decimal(worse["high"]) < low
    unknown = APIClient().post("/api/v1/acquisitions/estimate/", {
        "make_id": make_id, "model_id": 999999, "year": 2019, "mileage_km": 1, "self_condition": "good"}, format="json")
    assert unknown.status_code == 404


def test_no_estimate_without_any_reference(customer, corolla_ids, branch):
    found = submit(customer, corolla_ids, branch)
    assert found["estimate_basis"] == "none" and found["estimate_low"] is None and found["status"] == "submitted"


def test_sell_flow_end_to_end(customer, corolla_ids, branch, manager, make_staff):
    found = submit(customer, corolla_ids, branch)
    offer = through_offer(manager, found["id"])
    assert offer["status"] == "open" and len(offer["terms_sha256"]) == 64
    answered = data(customer.client.post(f"/api/v1/acquisitions/me/requests/{found['id']}/offer/answer/",
                                         {"accept": True}, format="json"))
    assert answered["status"] == "accepted"
    completed = data(manager.client.post(f"/api/v1/acquisitions/requests/{found['id']}/complete/", {
        "vin": "JTDBR32E819000001", "body_type": "sedan", "drivetrain": "fwd", "engine_capacity_cc": 1600},
        format="json"))
    assert completed["status"] == "purchased" and completed["vehicle_id"]
    # The car is now a draft in our stock at its cost, and the seller is owed the price.
    car = data(manager.client.get(f"/api/v1/catalog/vehicles/{completed['vehicle_id']}/"))
    assert car["status"] == "draft" and car["source"] == "bought_from_customer" and car["cost_price"] == "11000.00"
    accountant = make_staff("accountant")
    owed = data(accountant.client.get("/api/v1/billing/payables/"))
    assert [(p["payee_user_id"], p["amount"], p["status"]) for p in owed] == [(customer.user_id, "11000.00", "open")]


def test_purchase_is_all_or_nothing(customer, corolla_ids, branch, manager, make_staff):
    found = submit(customer, corolla_ids, branch)
    through_offer(manager, found["id"])
    data(customer.client.post(f"/api/v1/acquisitions/me/requests/{found['id']}/offer/answer/", {"accept": True},
                              format="json"))
    bad_vin = manager.client.post(f"/api/v1/acquisitions/requests/{found['id']}/complete/", {
        "vin": "BAD", "body_type": "sedan", "drivetrain": "fwd", "engine_capacity_cc": 1600}, format="json")
    assert bad_vin.status_code == 422
    accountant = make_staff("accountant")
    assert data(accountant.client.get("/api/v1/billing/payables/")) == []  # no payable without the car
    assert data(manager.client.get(f"/api/v1/acquisitions/requests/{found['id']}/"))["status"] == "accepted"


def test_offer_rules(customer, corolla_ids, branch, manager, make_staff):
    found = submit(customer, corolla_ids, branch)
    agent = make_staff("sales_agent", branch)
    early = manager.client.post(f"/api/v1/acquisitions/requests/{found['id']}/offer/", {"amount": "1"}, format="json")
    assert early.status_code == 422  # appraise first
    through_offer(manager, found["id"])
    assert agent.client.post(f"/api/v1/acquisitions/requests/{found['id']}/offer/", {"amount": "1"},
                             format="json").status_code == 403
    second = data(manager.client.post(f"/api/v1/acquisitions/requests/{found['id']}/offer/", {"amount": "10500"},
                                      format="json"))
    assert PurchaseOffer.objects.filter(request_id=found["id"], status="open").count() == 1
    assert second["amount"] == "10500.00"
    PurchaseOffer.objects.filter(pk=second["id"]).update(expires_at=timezone.now() - timedelta(minutes=1))
    late = customer.client.post(f"/api/v1/acquisitions/me/requests/{found['id']}/offer/answer/", {"accept": True},
                                format="json")
    assert late.status_code == 422
    assert offers.expire_due() == (1, 0)


def test_appointment_must_be_in_opening_hours(customer, corolla_ids, branch, manager):
    found = submit(customer, corolla_ids, branch)
    night = manager.client.post(f"/api/v1/acquisitions/requests/{found['id']}/schedule/",
                                {"at": next_monday_at(23).isoformat()}, format="json")
    assert night.status_code == 422


def test_other_customers_and_branches_cannot_see_a_request(customer, make_customer, corolla_ids, branch, make_branch,
                                                           make_staff):
    found = submit(customer, corolla_ids, branch)
    other = make_customer("other@dm.test")
    assert other.client.get(f"/api/v1/acquisitions/me/requests/{found['id']}/").status_code == 404
    elsewhere = make_staff("sales_agent", make_branch("latakia", name_en="Latakia"), email="lat@dm.test")
    assert elsewhere.client.get(f"/api/v1/acquisitions/requests/{found['id']}/").status_code == 404
    assert make_staff("rental_agent", branch).client.get("/api/v1/acquisitions/requests/").status_code == 403


def test_trade_in_becomes_a_credit_and_is_used_once(customer, corolla_ids, branch, manager):
    found = submit(customer, corolla_ids, branch, purpose="trade_in")
    through_offer(manager, found["id"], amount="9000")
    data(customer.client.post(f"/api/v1/acquisitions/me/requests/{found['id']}/offer/answer/", {"accept": True},
                              format="json"))
    credits = data(customer.client.get("/api/v1/acquisitions/me/trade-in-credits/"))
    assert [(c["amount"], c["status"]) for c in credits] == [("9000.00", "available")]
    assert manager.client.post(f"/api/v1/acquisitions/requests/{found['id']}/complete/", {
        "vin": "JTDBR32E819000002", "body_type": "sedan", "drivetrain": "fwd", "engine_capacity_cc": 1600},
        format="json").status_code == 422  # a trade-in is completed by the sale
    used = purchase.use_credit(credit_id=credits[0]["id"], customer_user_id=customer.user_id, source_type="sale_deal",
                               source_id=5, by_user_id=manager.user_id, vin="JTDBR32E819000002", body_type="sedan",
                               drivetrain="fwd", engine_capacity_cc=1600)
    again = purchase.use_credit(credit_id=credits[0]["id"], customer_user_id=customer.user_id, source_type="sale_deal",
                                source_id=5, by_user_id=manager.user_id, vin="JTDBR32E819000002", body_type="sedan",
                                drivetrain="fwd", engine_capacity_cc=1600)
    assert used.status == again.status == "used"
    with pytest.raises(RuleViolation):
        purchase.use_credit(credit_id=credits[0]["id"], customer_user_id=customer.user_id, source_type="sale_deal",
                            source_id=6, by_user_id=manager.user_id, vin="JTDBR32E819000003", body_type="sedan",
                            drivetrain="fwd", engine_capacity_cc=1600)
    TradeInCredit.objects.update(status="available", expires_at=timezone.now() - timedelta(days=1))
    assert offers.expire_due() == (0, 1)


def test_photos_are_images_and_limited(customer, corolla_ids, branch):
    found = submit(customer, corolla_ids, branch)
    url = f"/api/v1/acquisitions/me/requests/{found['id']}/photos/"
    assert customer.client.post(url, {"image": jpeg()}, format="multipart").status_code == 201
    data(customer.client.post(f"/api/v1/acquisitions/me/requests/{found['id']}/cancel/"))
    assert customer.client.post(url, {"image": jpeg()}, format="multipart").status_code == 422
