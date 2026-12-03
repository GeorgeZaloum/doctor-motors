from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.rentals.models import Booking
from apps.rentals.services import bookings
from tests.support import data, jpeg

pytestmark = pytest.mark.django_db
RATE = {"daily": "40.00", "weekly_daily": "35.00", "monthly_daily": "28.00", "deposit": "300.00", "km_per_day": 200,
        "extra_km_fee": "0.20", "late_hour_fee": "6.00"}


def next_weekday_at(weekday: int, hour: int, weeks_ahead: int = 1) -> datetime:
    today = timezone.localdate()
    day = today + timedelta(days=(weekday - today.weekday()) % 7 or 7) + timedelta(weeks=weeks_ahead - 1)
    return timezone.make_aware(datetime.combine(day, datetime.min.time()).replace(hour=hour))


@pytest.fixture
def rental_manager(make_staff, branch):
    return make_staff("rental_manager", branch, email="fleet-boss@dm.test")


@pytest.fixture
def desk(make_staff, branch):
    return make_staff("rental_agent", branch)


@pytest.fixture
def accountant(make_staff):
    return make_staff("accountant", email="rental-accountant@dm.test")


@pytest.fixture
def fleet_car(make_listed_car, rental_manager):
    car = make_listed_car(usage="rental", vin="JTDBR32E720777001")
    data(rental_manager.client.put(f"/api/v1/rentals/manage/rates/{car['id']}/", RATE, format="json"))
    return car


def trip(car, **extra):
    return {"vehicle_id": car["id"], "pickup_branch_id": car["branch_id"], "return_branch_id": car["branch_id"],
            "pickup_at": next_weekday_at(0, 10).isoformat(),
            "return_at": (next_weekday_at(0, 10) + timedelta(days=2)).isoformat(), **extra}


def pay(customer, invoice_id, run_on_commit):
    with run_on_commit():
        payment = data(customer.client.post(f"/api/v1/billing/me/invoices/{invoice_id}/checkout/",
                                            {"return_path": "/ar/account"}, format="json"))
        data(customer.client.post(f"/api/v1/billing/me/payments/{payment['id']}/confirm/"))


def verify_license(customer, desk):
    data(customer.client.patch("/api/v1/customers/me/profile/", {
        "driving_license_number": "DL-9", "driving_license_expiry": str(date.today() + timedelta(days=400))},
        format="json"))
    customer.client.post("/api/v1/customers/me/documents/", {"kind": "driving_license", "file": jpeg()},
                         format="multipart")
    data(desk.client.post(f"/api/v1/customers/{customer.user_id}/verify-license/"))


def test_rate_rules_and_public_fleet(fleet_car, rental_manager):
    bad = rental_manager.client.put(f"/api/v1/rentals/manage/rates/{fleet_car['id']}/",
                                    {**RATE, "weekly_daily": "50.00"}, format="json")
    assert bad.status_code == 422  # a week may not cost more per day than a single day
    fleet = data(APIClient().get("/api/v1/rentals/fleet/"))
    assert [(c["vehicle_id"], c["daily"]) for c in fleet] == [(fleet_car["id"], "40.00")]


def test_public_fleet_shows_photos_specs_and_availability_for_a_stay(customer, fleet_car):
    """Browsing the fleet: each car brings its photos and renter specs; with dates it says if it is free."""
    plain = data(APIClient().get("/api/v1/rentals/fleet/"))[0]
    assert plain["photos"] and plain["photos"][0].startswith("/media/")
    assert plain["transmission"] and plain["seats"] >= 1 and plain["available"] is None
    data(customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json"))
    pickup = next_weekday_at(0, 10)
    during = {"since": (pickup + timedelta(days=1)).isoformat(), "until": (pickup + timedelta(days=4)).isoformat()}
    after = {"since": (pickup + timedelta(days=3)).isoformat(), "until": (pickup + timedelta(days=5)).isoformat()}
    assert data(APIClient().get("/api/v1/rentals/fleet/", during))[0]["available"] is False
    assert data(APIClient().get("/api/v1/rentals/fleet/", after))[0]["available"] is True
    half = APIClient().get("/api/v1/rentals/fleet/", {"since": during["since"]})
    backwards = APIClient().get("/api/v1/rentals/fleet/", {"since": during["until"], "until": during["since"]})
    assert half.status_code == 422 and backwards.status_code == 422


def test_quote_with_extras_one_way_and_season(customer, fleet_car, rental_manager, make_branch):
    data(rental_manager.client.post("/api/v1/rentals/manage/extras/", {
        "code": "gps", "name_ar": "جهاز ملاحة", "name_en": "GPS", "kind": "per_day", "price": "5.00"}, format="json"))
    plain = data(customer.client.post("/api/v1/rentals/quote/", trip(fleet_car), format="json"))
    assert plain["days"] == 2 and plain["total"] == "80.00" and plain["deposit"] == "300.00"
    with_gps = data(customer.client.post("/api/v1/rentals/quote/", trip(fleet_car, extras={"gps": 1}), format="json"))
    assert with_gps["total"] == "90.00"
    other = make_branch("homs-rent", name_en="Homs")
    one_way = data(customer.client.post("/api/v1/rentals/quote/", trip(fleet_car, return_branch_id=other),
                                        format="json"))
    assert one_way["total"] == "130.00"
    monday = next_weekday_at(0, 10).date()
    data(rental_manager.client.post("/api/v1/rentals/manage/seasons/", {
        "name_ar": "العيد", "name_en": "Eid", "starts_on": str(monday), "ends_on": str(monday), "percent": "25"},
        format="json"))
    eid = data(customer.client.post("/api/v1/rentals/quote/", trip(fleet_car), format="json"))
    assert eid["total"] == "90.00"  # one of the two days is 25 % dearer
    friday = customer.client.post("/api/v1/rentals/quote/", trip(fleet_car, pickup_at=next_weekday_at(4, 10).isoformat(),
                                                                 return_at=(next_weekday_at(4, 10) + timedelta(days=3)).isoformat()),
                                  format="json")
    assert friday.status_code == 422  # branch closed on Fridays


def test_full_rental_cycle(customer, fleet_car, desk, accountant, run_on_commit):
    booking = data(customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json"))
    assert booking["status"] == "pending_payment" and booking["deposit_invoice_id"]
    clash = customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json")
    assert clash.status_code == 409
    calendar = data(APIClient().get(f"/api/v1/rentals/fleet/{fleet_car['id']}/calendar/", {
        "since": timezone.now().isoformat(), "until": (timezone.now() + timedelta(days=30)).isoformat()}))
    assert len(calendar) == 1 and set(calendar[0]) == {"pickup_at", "return_at"}
    pay(customer, booking["invoice_id"], run_on_commit)
    assert data(customer.client.get("/api/v1/rentals/me/bookings/"))[0]["status"] == "confirmed"
    assert data(customer.client.get("/api/v1/promotions/me/loyalty/"))["balance"] == 8
    Booking.objects.filter(pk=booking["id"]).update(pickup_at=timezone.now() + timedelta(minutes=30))
    out = lambda: desk.client.post(f"/api/v1/rentals/bookings/{booking['id']}/check-out/",
                                   {"odometer_km": 45000, "fuel_eighths": 8}, format="json")
    assert out().status_code == 422  # deposit not paid
    data(accountant.client.post(f"/api/v1/billing/invoices/{booking['deposit_invoice_id']}/payments/",
                                {"amount": "300.00", "method": "pos_card"}, format="json"))
    assert out().status_code == 422  # license not checked
    verify_license(customer, desk)
    assert data(out())["status"] == "active"
    assert data(desk.client.get(f"/api/v1/catalog/vehicles/{fleet_car['id']}/"))["status"] == "rented"
    data(desk.client.post(f"/api/v1/rentals/bookings/{booking['id']}/photos/",
                          {"stage": "check_out", "image": jpeg()}, format="multipart"))
    back = data(desk.client.post(f"/api/v1/rentals/bookings/{booking['id']}/check-in/", {
        "odometer_km": 45600, "fuel_eighths": 6, "damage_amount": "50.00", "damage_notes": "Scratch on rear bumper"},
        format="json"))
    kinds = {c["kind"]: c["amount"] for c in back["charges"]}
    assert kinds == {"extra_km": "40.00", "fuel": "16.00", "damage": "50.00"}  # 200 km over at 0.20; 2/8 tank
    assert back["status"] == "completed" and back["charges_invoice_id"] is None  # all inside the deposit
    deposit = data(customer.client.get(f"/api/v1/billing/me/invoices/{booking['deposit_invoice_id']}/"))
    assert deposit["total"] == "106.00"  # 300 paid, 194 returned
    car = data(desk.client.get(f"/api/v1/catalog/vehicles/{fleet_car['id']}/"))
    assert car["status"] == "available" and car["mileage_km"] == 45600


def test_charges_beyond_the_deposit_are_invoiced(customer, fleet_car, desk, accountant, run_on_commit):
    booking = data(customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json"))
    pay(customer, booking["invoice_id"], run_on_commit)
    data(accountant.client.post(f"/api/v1/billing/invoices/{booking['deposit_invoice_id']}/payments/",
                                {"amount": "300.00", "method": "cash"}, format="json"))
    verify_license(customer, desk)
    Booking.objects.filter(pk=booking["id"]).update(pickup_at=timezone.now() + timedelta(minutes=5))
    data(desk.client.post(f"/api/v1/rentals/bookings/{booking['id']}/check-out/", {"odometer_km": 45000,
                                                                                   "fuel_eighths": 8}, format="json"))
    no_note = desk.client.post(f"/api/v1/rentals/bookings/{booking['id']}/check-in/", {
        "odometer_km": 45100, "fuel_eighths": 8, "damage_amount": "500.00"}, format="json")
    assert no_note.status_code == 422
    back = data(desk.client.post(f"/api/v1/rentals/bookings/{booking['id']}/check-in/", {
        "odometer_km": 45100, "fuel_eighths": 8, "damage_amount": "500.00", "damage_notes": "Broken mirror"},
        format="json"))
    extra = data(customer.client.get(f"/api/v1/billing/me/invoices/{back['charges_invoice_id']}/"))
    assert extra["total"] == "200.00" and extra["kind"] == "rental_charges"


def test_free_cancellation_gives_everything_back(customer, fleet_car, run_on_commit):
    booking = data(customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json"))
    pay(customer, booking["invoice_id"], run_on_commit)
    data(customer.client.post(f"/api/v1/rentals/me/bookings/{booking['id']}/cancel/"))
    rental = data(customer.client.get(f"/api/v1/billing/me/invoices/{booking['invoice_id']}/"))
    deposit = data(customer.client.get(f"/api/v1/billing/me/invoices/{booking['deposit_invoice_id']}/"))
    assert rental["status"] == "refunded" and deposit["status"] == "void"
    again = customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json")
    assert again.status_code == 201  # the slot is free again


def test_late_cancellation_keeps_one_day(customer, fleet_car, run_on_commit):
    booking = data(customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json"))
    pay(customer, booking["invoice_id"], run_on_commit)
    Booking.objects.filter(pk=booking["id"]).update(pickup_at=timezone.now() + timedelta(hours=3))
    data(customer.client.post(f"/api/v1/rentals/me/bookings/{booking['id']}/cancel/"))
    rental = data(customer.client.get(f"/api/v1/billing/me/invoices/{booking['invoice_id']}/"))
    assert rental["total"] == "40.00" and rental["status"] == "paid"


def test_unpaid_booking_expires(customer, fleet_car):
    booking = data(customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json"))
    Booking.objects.filter(pk=booking["id"]).update(pay_by=timezone.now() - timedelta(minutes=1))
    assert bookings.run_due_jobs() == (1, 0)
    assert data(customer.client.get(f"/api/v1/billing/me/invoices/{booking['invoice_id']}/"))["status"] == "void"


def test_staff_scope_and_customer_privacy(customer, make_customer, fleet_car, make_staff, make_branch, desk):
    booking = data(customer.client.post("/api/v1/rentals/me/bookings/", trip(fleet_car), format="json"))
    other = make_customer("other@dm.test")
    assert data(other.client.get("/api/v1/rentals/me/bookings/")) == []
    assert other.client.post(f"/api/v1/rentals/me/bookings/{booking['id']}/cancel/").status_code == 404
    far = make_staff("rental_agent", make_branch("qamishli", name_en="Qamishli"), email="far@dm.test")
    assert far.client.post(f"/api/v1/rentals/bookings/{booking['id']}/check-out/", {"odometer_km": 1, "fuel_eighths": 8},
                           format="json").status_code == 404
    assert make_staff("sales_agent", fleet_car["branch_id"]).client.get("/api/v1/rentals/bookings/").status_code == 403
    assert [b["id"] for b in data(desk.client.get("/api/v1/rentals/bookings/"))] == [booking["id"]]
    assert Decimal(booking["total"]) == Decimal("80.00")


def rent_and_return(customer, car, desk, accountant, run_on_commit, *, km: int, fuel_eighths: int):
    """Book, pay, hand over full at 45,000 km, take back after `km` with `fuel_eighths` in the tank."""
    booking = data(customer.client.post("/api/v1/rentals/me/bookings/", trip(car), format="json"))
    pay(customer, booking["invoice_id"], run_on_commit)
    data(accountant.client.post(f"/api/v1/billing/invoices/{booking['deposit_invoice_id']}/payments/",
                                {"amount": "300.00", "method": "cash"}, format="json"))
    verify_license(customer, desk)
    Booking.objects.filter(pk=booking["id"]).update(pickup_at=timezone.now() + timedelta(minutes=5))
    data(desk.client.post(f"/api/v1/rentals/bookings/{booking['id']}/check-out/",
                          {"odometer_km": 45000, "fuel_eighths": 8}, format="json"))
    back = data(desk.client.post(f"/api/v1/rentals/bookings/{booking['id']}/check-in/",
                                 {"odometer_km": 45000 + km, "fuel_eighths": fuel_eighths}, format="json"))
    return booking, {c["kind"]: c["amount"] for c in back["charges"]}


def test_missing_fuel_is_priced_from_the_tank_and_todays_fuel_price(customer, fleet_car, rental_manager, desk,
                                                                     accountant, run_on_commit):
    """Full-to-full: each missing eighth = tank/8 x fuel price x (1 + service %): 50 L / 8 x 1.10 x 1.20 = 8.25."""
    data(rental_manager.client.put(f"/api/v1/rentals/manage/rates/{fleet_car['id']}/",
                                   {**RATE, "tank_capacity": "50"}, format="json"))
    terms = data(APIClient().get("/api/v1/rentals/fleet/"))[0]["driving"]
    assert terms["fuel_policy"] == "full_to_full" and terms["fee_per_eighth"] == "8.25"
    _, charges = rent_and_return(customer, fleet_car, desk, accountant, run_on_commit, km=100, fuel_eighths=6)
    assert charges == {"fuel": "16.50"}


def test_prepaid_tank_is_sold_upfront_and_nothing_is_charged_at_return(customer, fleet_car, rental_manager, desk,
                                                                         accountant, run_on_commit):
    """Prepaid: a full tank (50 L x 1.10) joins the rental and is never discounted; unlimited km: no excess."""
    no_tank = rental_manager.client.put(f"/api/v1/rentals/manage/rates/{fleet_car['id']}/",
                                        {**RATE, "fuel_policy": "prepaid"}, format="json")
    assert no_tank.status_code == 422
    data(rental_manager.client.put(f"/api/v1/rentals/manage/rates/{fleet_car['id']}/", {
        **RATE, "fuel_policy": "prepaid", "tank_capacity": "50", "unlimited_km": True}, format="json"))
    quote = data(customer.client.post("/api/v1/rentals/quote/", trip(fleet_car), format="json"))
    assert quote["total"] == "135.00" and quote["lines"][-1]["amount"] == "55.00"  # 2 days x 40 + 55
    booking, charges = rent_and_return(customer, fleet_car, desk, accountant, run_on_commit, km=2000, fuel_eighths=1)
    assert charges == {} and booking["unlimited_km"] is True and booking["fuel_policy"] == "prepaid"


def test_only_rental_managers_set_fuel_prices(rental_manager, desk):
    assert desk.client.put("/api/v1/rentals/manage/fuel-prices/petrol/", {"price": "1.250"},
                           format="json").status_code == 403
    data(rental_manager.client.put("/api/v1/rentals/manage/fuel-prices/petrol/", {"price": "1.250"}, format="json"))
    prices = {row["energy"]: row["price"] for row in data(rental_manager.client.get("/api/v1/rentals/manage/fuel-prices/"))}
    assert prices["petrol"] == "1.250" and prices["electricity"] == "0.200"
    assert rental_manager.client.put("/api/v1/rentals/manage/fuel-prices/plutonium/", {"price": "1"},
                                     format="json").status_code == 404
