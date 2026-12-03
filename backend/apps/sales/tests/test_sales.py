from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.sales.models import Reservation
from apps.sales.services import reservations
from tests.support import data, jpeg

pytestmark = pytest.mark.django_db
HANDOVER = {"keys": True, "registration_papers": True, "doctor_check_report": True, "features_explained": True}


@pytest.fixture
def agent(make_staff, branch):
    return make_staff("sales_agent", branch)


@pytest.fixture
def manager(make_staff, branch):
    return make_staff("sales_manager", branch, email="deal-manager@dm.test")


@pytest.fixture
def accountant(make_staff):
    return make_staff("accountant", email="deal-accountant@dm.test")


@pytest.fixture
def car(make_listed_car):
    return make_listed_car()


def pay(customer, invoice_id, run_on_commit):
    """Pay an invoice online (the sandbox gateway) and let the durable events run."""
    with run_on_commit():
        payment = data(customer.client.post(f"/api/v1/billing/me/invoices/{invoice_id}/checkout/",
                                            {"return_path": "/ar/account"}, format="json"))
        data(customer.client.post(f"/api/v1/billing/me/payments/{payment['id']}/confirm/"))


def car_status(agent, vehicle_id):
    return data(agent.client.get(f"/api/v1/catalog/vehicles/{vehicle_id}/"))["status"]


def sign(customer, deal):
    return data(customer.client.post(f"/api/v1/sales/me/deals/{deal['id']}/sign/",
                                     {"contract_sha256": deal["contract_sha256"]}, format="json"))


def test_reservation_holds_the_car_and_becomes_active_when_paid(customer, make_customer, car, agent, run_on_commit):
    reservation = data(customer.client.post("/api/v1/sales/me/reservations/", {"vehicle_id": car["id"]}, format="json"))
    assert reservation["status"] == "pending_payment" and car_status(agent, car["id"]) == "reserved"
    other = make_customer("other@dm.test")
    taken = other.client.post("/api/v1/sales/me/reservations/", {"vehicle_id": car["id"]}, format="json")
    assert taken.status_code == 422  # not available any more
    pay(customer, reservation["invoice_id"], run_on_commit)
    active = data(customer.client.get("/api/v1/sales/me/reservations/"))[0]
    assert active["status"] == "active" and active["paid_at"]


def test_unpaid_reservation_expires_and_releases_the_car(customer, car, agent):
    reservation = data(customer.client.post("/api/v1/sales/me/reservations/", {"vehicle_id": car["id"]}, format="json"))
    Reservation.objects.filter(pk=reservation["id"]).update(expires_at=timezone.now() - timedelta(minutes=1))
    assert reservations.expire_due() == 1
    assert car_status(agent, car["id"]) == "available"
    invoice = data(customer.client.get(f"/api/v1/billing/me/invoices/{reservation['invoice_id']}/"))
    assert invoice["status"] == "void"


def test_full_sale_from_reservation_to_handover(customer, car, agent, manager, accountant, run_on_commit):
    reservation = data(customer.client.post("/api/v1/sales/me/reservations/", {"vehicle_id": car["id"]}, format="json"))
    pay(customer, reservation["invoice_id"], run_on_commit)
    deal = data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id, "vehicle_id": car["id"],
                                                           "reservation_id": reservation["id"]}, format="json"))
    assert deal["deposit_credit"] == "500.00" and deal["final_amount"] == "18000.00"
    priced = data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/terms/", {"agreed_price": "18000"},
                                    format="json"))["deal"]
    assert priced["final_amount"] == "17500.00"
    contract = data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/"))
    assert contract["status"] == "awaiting_signature" and "17500.00" in contract["contract_en"]
    wrong = customer.client.post(f"/api/v1/sales/me/deals/{deal['id']}/sign/", {"contract_sha256": "0" * 64},
                                 format="json")
    assert wrong.status_code == 422
    signed = sign(customer, contract)
    assert signed["status"] == "awaiting_payment" and signed["invoice_id"]
    invoice = data(customer.client.get(f"/api/v1/billing/me/invoices/{signed['invoice_id']}/"))
    assert invoice["total"] == "17500.00" and [l["kind"] for l in invoice["lines"]] == ["vehicle", "deposit_credit"]
    pay(customer, signed["invoice_id"], run_on_commit)
    paid = data(agent.client.get(f"/api/v1/sales/deals/{deal['id']}/"))
    assert paid["status"] == "paid" and paid["commission_amount"] == "175.00"
    assert car_status(agent, car["id"]) == "sold"
    assert data(customer.client.get("/api/v1/promotions/me/loyalty/"))["balance"] == 1750
    commissions = [p for p in data(accountant.client.get("/api/v1/billing/payables/")) if p["kind"] == "commission"]
    assert [(c["payee_user_id"], c["amount"]) for c in commissions] == [(agent.user_id, "175.00")]
    missing = agent.client.post(f"/api/v1/sales/deals/{deal['id']}/deliver/", {"checklist": {"keys": True}},
                                format="json")
    assert missing.status_code == 422
    assert data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/deliver/", {"checklist": HANDOVER},
                                  format="json"))["status"] == "delivered"


def test_price_under_the_floor_needs_a_manager(customer, car, agent, manager):
    deal = data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id,
                                                           "vehicle_id": car["id"]}, format="json"))
    data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/terms/", {"agreed_price": "16000"}, format="json"))
    assert agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/").status_code == 422
    data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/request-approval/"))
    assert agent.client.post(f"/api/v1/sales/deals/{deal['id']}/decision/", {"approve": True},
                             format="json").status_code == 403
    data(manager.client.post(f"/api/v1/sales/deals/{deal['id']}/decision/", {"approve": True, "note": "Loyal client"},
                             format="json"))
    assert data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/"))["status"] == "awaiting_signature"


def test_offers_apply_but_never_under_the_floor(customer, car, agent, make_staff):
    sales_manager = make_staff("sales_manager", email="offers@dm.test")
    now = timezone.now()
    data(sales_manager.client.post("/api/v1/promotions/campaigns/", {
        "name_ar": "عرض", "name_en": "Big offer", "starts_at": (now - timedelta(days=1)).isoformat(),
        "ends_at": (now + timedelta(days=5)).isoformat(),
        "rules": [{"applies_to": "sale", "kind": "fixed", "value": "3000"}]}, format="json"))
    deal = data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id,
                                                           "vehicle_id": car["id"]}, format="json"))
    assert deal["final_amount"] == "17000.00"  # 18500 - 3000 would go under the 17000 floor
    assert deal["discount_lines"][0]["label_en"] == "Big offer"


def test_installment_deal_is_paid_by_its_down_payment(customer, car, agent, run_on_commit):
    deal = data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id,
                                                           "vehicle_id": car["id"]}, format="json"))
    bad = agent.client.post(f"/api/v1/sales/deals/{deal['id']}/terms/", {
        "payment_type": "installments", "down_payment": "1000", "months": 24, "annual_rate_percent": "6"}, format="json")
    assert bad.status_code == 200
    assert agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/").status_code == 422  # down payment < 20 %
    data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/terms/", {"down_payment": "5000"}, format="json"))
    signed = sign(customer, data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/")))
    plans = data(customer.client.get("/api/v1/billing/me/installment-plans/"))
    assert len(plans[0]["installments"]) == 24 and plans[0]["financed"] == "13500.00"
    pay(customer, signed["invoice_id"], run_on_commit)
    assert data(agent.client.get(f"/api/v1/sales/deals/{deal['id']}/"))["status"] == "paid"


def test_trade_in_pays_part_and_enters_the_stock(customer, car, agent, manager, corolla_ids, branch, run_on_commit):
    make_id, model_id = corolla_ids
    request = data(customer.client.post("/api/v1/acquisitions/me/requests/", {
        "branch_id": branch, "purpose": "trade_in", "make_id": make_id, "model_id": model_id, "year": 2015,
        "mileage_km": 150000, "fuel_type": "petrol", "transmission": "manual", "self_condition": "fair"},
        format="json"))
    data(manager.client.post(f"/api/v1/acquisitions/requests/{request['id']}/appraise/",
                             {"mileage_km": 150500, "appraised_value": "6000"}, format="json"))
    data(manager.client.post(f"/api/v1/acquisitions/requests/{request['id']}/offer/", {"amount": "6000"}, format="json"))
    data(customer.client.post(f"/api/v1/acquisitions/me/requests/{request['id']}/offer/answer/", {"accept": True},
                              format="json"))
    credit = data(customer.client.get("/api/v1/acquisitions/me/trade-in-credits/"))[0]
    deal = data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id,
                                                           "vehicle_id": car["id"]}, format="json"))
    priced = data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/terms/", {
        "trade_in_credit_id": credit["id"],
        "trade_in_car": {"vin": "JTDBR32E150000099", "body_type": "sedan", "drivetrain": "fwd",
                         "engine_capacity_cc": 1600}}, format="json"))["deal"]
    assert priced["final_amount"] == "12500.00"
    signed = sign(customer, data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/")))
    pay(customer, signed["invoice_id"], run_on_commit)
    traded = data(manager.client.get(f"/api/v1/acquisitions/requests/{request['id']}/"))
    assert traded["status"] == "credited" and traded["vehicle_id"]
    car_in_stock = data(manager.client.get(f"/api/v1/catalog/vehicles/{traded['vehicle_id']}/"))
    assert car_in_stock["source"] == "trade_in" and car_in_stock["status"] == "draft"


def test_cancel_before_payment_puts_everything_back(customer, car, agent, make_staff, run_on_commit):
    sales_manager = make_staff("sales_manager", email="coupon-mgr@dm.test")
    now = timezone.now()
    data(sales_manager.client.post("/api/v1/promotions/coupons/", {
        "code": "ONEUSE", "applies_to": "sale", "kind": "fixed", "value": "200", "max_redemptions": 1,
        "starts_at": (now - timedelta(days=1)).isoformat(), "ends_at": (now + timedelta(days=5)).isoformat()},
        format="json"))
    reservation = data(customer.client.post("/api/v1/sales/me/reservations/", {"vehicle_id": car["id"]}, format="json"))
    pay(customer, reservation["invoice_id"], run_on_commit)
    deal = data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id, "vehicle_id": car["id"],
                                                           "reservation_id": reservation["id"]}, format="json"))
    data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/terms/", {"coupon_code": "oneuse"}, format="json"))
    signed = sign(customer, data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/")))
    assert agent.client.post(f"/api/v1/sales/deals/{deal['id']}/cancel/", {"reason": ""}, format="json").status_code == 400
    data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/cancel/", {"reason": "Customer changed mind"},
                           format="json"))
    assert car_status(agent, car["id"]) == "available"
    assert data(customer.client.get(f"/api/v1/billing/me/invoices/{signed['invoice_id']}/"))["status"] == "void"
    deposit = data(customer.client.get(f"/api/v1/billing/me/invoices/{reservation['invoice_id']}/"))
    assert deposit["status"] == "refunded"
    check = data(customer.client.post("/api/v1/promotions/coupons/check/", {"code": "ONEUSE", "usage": "sale"},
                                      format="json"))
    assert check["valid"]  # the single use came back


def test_paid_deal_cancel_is_for_managers_and_refunds(customer, car, agent, manager, run_on_commit):
    deal = data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id,
                                                           "vehicle_id": car["id"]}, format="json"))
    signed = sign(customer, data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/")))
    pay(customer, signed["invoice_id"], run_on_commit)
    assert agent.client.post(f"/api/v1/sales/deals/{deal['id']}/cancel/", {"reason": "x"}, format="json").status_code == 403
    data(manager.client.post(f"/api/v1/sales/deals/{deal['id']}/cancel/", {"reason": "Financing fell through"},
                             format="json"))
    assert data(customer.client.get(f"/api/v1/billing/me/invoices/{signed['invoice_id']}/"))["status"] == "refunded"
    assert car_status(agent, car["id"]) == "available"
    assert data(customer.client.get("/api/v1/promotions/me/loyalty/"))["balance"] == 0


def test_one_live_deal_per_car_and_branch_limits(customer, car, agent, make_staff, make_branch):
    data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id, "vehicle_id": car["id"]},
                           format="json"))
    again = agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id, "vehicle_id": car["id"]},
                              format="json")
    assert again.status_code == 409
    away = make_staff("sales_agent", make_branch("daraa", name_en="Daraa"), email="daraa@dm.test")
    assert away.client.get("/api/v1/sales/deals/").json()["data"] == []
    assert make_staff("rental_agent", car["branch_id"]).client.get("/api/v1/sales/deals/").status_code == 403


def next_monday_at(hour: int) -> datetime:
    today = timezone.localdate()
    monday = today + timedelta(days=(0 - today.weekday()) % 7 or 7)
    return timezone.make_aware(datetime.combine(monday, datetime.min.time()).replace(hour=hour))


def test_test_drive_needs_open_hours_no_clash_and_a_checked_license(customer, make_customer, car, agent):
    at = next_monday_at(10)
    drive = data(customer.client.post("/api/v1/sales/me/test-drives/", {"vehicle_id": car["id"],
                                                                         "starts_at": at.isoformat()}, format="json"))
    other = make_customer("other@dm.test")
    clash = other.client.post("/api/v1/sales/me/test-drives/", {"vehicle_id": car["id"],
                                                                "starts_at": (at + timedelta(minutes=15)).isoformat()},
                              format="json")
    assert clash.status_code == 409
    night = other.client.post("/api/v1/sales/me/test-drives/", {"vehicle_id": car["id"],
                                                                "starts_at": next_monday_at(22).isoformat()},
                              format="json")
    assert night.status_code == 422
    assert agent.client.post(f"/api/v1/sales/test-drives/{drive['id']}/move/", {"to_status": "confirmed"},
                             format="json").status_code == 422  # license not checked
    data(customer.client.patch("/api/v1/customers/me/profile/", {
        "driving_license_number": "DL-1", "driving_license_expiry": str(timezone.localdate() + timedelta(days=300))},
        format="json"))
    customer.client.post("/api/v1/customers/me/documents/", {"kind": "driving_license", "file": jpeg()},
                         format="multipart")
    data(agent.client.post(f"/api/v1/customers/{customer.user_id}/verify-license/"))
    assert data(agent.client.post(f"/api/v1/sales/test-drives/{drive['id']}/move/", {"to_status": "confirmed"},
                                  format="json"))["status"] == "confirmed"


def test_public_lead_and_wishlist(customer, car, agent, branch):
    response = APIClient().post("/api/v1/sales/leads/public/", {
        "branch_id": branch, "full_name": "Huda", "phone": "+963 944 000 111", "vehicle_id": car["id"],
        "message": "Is it still available?"}, format="json")
    assert response.status_code == 201
    assert [lead["full_name"] for lead in data(agent.client.get("/api/v1/sales/leads/"))] == ["Huda"]
    bad_phone = APIClient().post("/api/v1/sales/leads/public/", {"branch_id": branch, "full_name": "x",
                                                                  "phone": "<script>"}, format="json")
    assert bad_phone.status_code == 400
    data(customer.client.post("/api/v1/sales/me/wishlist/", {"vehicle_id": car["id"]}, format="json"))
    data(customer.client.post("/api/v1/sales/me/wishlist/", {"vehicle_id": car["id"]}, format="json"))  # once only
    assert len(data(customer.client.get("/api/v1/sales/me/wishlist/"))) == 1
    saved = data(customer.client.post("/api/v1/sales/me/saved-searches/", {
        "name": "Hybrid SUVs", "filters": {"fuel_type": "hybrid", "body_type": "suv"}}, format="json"))
    assert saved["notify"] is True


def test_customers_only_see_and_sign_their_own_deals(customer, make_customer, car, agent):
    deal = data(agent.client.post("/api/v1/sales/deals/", {"customer_user_id": customer.user_id,
                                                           "vehicle_id": car["id"]}, format="json"))
    contract = data(agent.client.post(f"/api/v1/sales/deals/{deal['id']}/contract/"))
    other = make_customer("other@dm.test")
    assert data(other.client.get("/api/v1/sales/me/deals/")) == []
    assert other.client.post(f"/api/v1/sales/me/deals/{deal['id']}/sign/",
                             {"contract_sha256": contract["contract_sha256"]}, format="json").status_code == 404
    seen = data(customer.client.get("/api/v1/sales/me/deals/"))[0]
    assert "commission_amount" not in seen and "floor_price" not in seen
    assert Decimal(seen["final_amount"]) == Decimal("18500.00")
