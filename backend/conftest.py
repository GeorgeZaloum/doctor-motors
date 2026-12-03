"""Shared test fixtures. People and branches are set up through the real API flows."""
import io
from types import SimpleNamespace

import pytest
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APIClient

from tests.support import PASSWORD, client_for, data, jpeg, link_token, login


@pytest.fixture(autouse=True)
def query_guard():
    """Every query a test makes must stay inside the module that issued it (tools/architecture/query_guard.py)."""
    from django.db import connection
    from django.db.backends.signals import connection_created

    from tools.architecture.query_guard import QueryGuard

    guard = QueryGuard()

    def guard_new_connection(sender, connection, **kwargs):
        connection.execute_wrappers.append(guard)

    connection_created.connect(guard_new_connection)
    try:
        with connection.execute_wrapper(guard):
            yield guard
    finally:
        connection_created.disconnect(guard_new_connection)
    assert not guard.violations, "cross-module queries were made (and swallowed):\n" + "\n".join(guard.violations)


@pytest.fixture(autouse=True)
def _relaxed_auth_throttle(settings):
    """Fixtures sign many people in from one address; the throttles themselves are tested separately."""
    settings.AUTH_THROTTLE_RATE = settings.AUTH_ACCOUNT_THROTTLE_RATE = "10000/min"
    settings.SIGNUP_THROTTLE_RATE = settings.PASSWORD_RESET_THROTTLE_RATE = "10000/min"
    settings.ANON_THROTTLE_RATE = "10000/min"
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _no_real_payment_provider(settings):
    """Tests never reach Stripe, even when backend/.env holds test keys: the sandbox answers."""
    settings.BILLING_PAYMENT_GATEWAY = "apps.billing.services.ports.SandboxGateway"
    settings.STRIPE_SECRET_KEY = ""
    settings.STRIPE_WEBHOOK_SECRET = ""


@pytest.fixture(autouse=True)
def _private_media(settings, tmp_path):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def run_on_commit(django_capture_on_commit_callbacks):
    """Run on-commit work (emails, events) at the end of the block, as a real request would."""
    return lambda: django_capture_on_commit_callbacks(execute=True)


@pytest.fixture
def admin(db) -> SimpleNamespace:
    call_command("create_system_admin", email="admin@dm.test", full_name="Admin", password=PASSWORD,
                 stdout=io.StringIO())
    session = login("admin@dm.test")
    return SimpleNamespace(client=client_for(session["access"]), user_id=session["user"]["id"], session=session)


@pytest.fixture
def make_branch(admin):
    def _make(code: str = "damascus-mezzeh", **overrides) -> int:
        payload = {
            "code": code, "name_ar": "فرع المزة", "name_en": "Mezzeh", "city_ar": "دمشق", "city_en": "Damascus",
            "address_ar": "أوتوستراد المزة", "address_en": "Mezzeh Highway", **overrides,
        }
        branch_id = data(admin.client.post("/api/v1/branches/manage/", payload, format="json"))["id"]
        week = [{"weekday": d, "opens": "09:00", "closes": "21:00"} for d in (0, 1, 2, 3, 5, 6)]
        data(admin.client.put(f"/api/v1/branches/manage/{branch_id}/hours/", {"days": week}, format="json"))
        return branch_id

    return _make


@pytest.fixture
def branch(make_branch) -> int:
    return make_branch()


@pytest.fixture
def corolla_ids(db) -> tuple[int, int]:
    """Toyota / Corolla ids, created by the catalog's own seed command and read through its public API."""
    call_command("seed_catalog", stdout=io.StringIO())
    makes = APIClient().get("/api/v1/catalog/makes/").json()["data"]
    toyota = next(m for m in makes if m["slug"] == "toyota")
    models = APIClient().get(f"/api/v1/catalog/makes/{toyota['id']}/models/").json()["data"]
    return toyota["id"], next(m for m in models if m["slug"] == "corolla")["id"]


@pytest.fixture
def make_customer(db, mailoutbox, run_on_commit):
    """Sign up through the API, follow the emailed link, sign in."""

    def _make(email: str = "customer@dm.test", full_name: str = "Sami Customer", language: str = "ar"):
        with run_on_commit():
            response = APIClient().post("/api/v1/auth/signup/", {
                "email": email, "password": PASSWORD, "full_name": full_name, "phone": "+963900000001",
                "preferred_language": language,
            }, format="json")
        assert response.status_code == 202, response.content
        data(APIClient().post("/api/v1/auth/verify-email/", {"token": link_token(mailoutbox, email)}, format="json"))
        session = login(email)
        return SimpleNamespace(client=client_for(session["access"]), user_id=session["user"]["id"], email=email,
                               session=session)

    return _make


@pytest.fixture
def customer(make_customer):
    return make_customer()


@pytest.fixture
def make_staff(admin, mailoutbox, run_on_commit):
    """Invite through the admin API, choose a password from the emailed link, sign in."""

    def _make(role: str, branch_id: int | None = None, email: str | None = None):
        email = email or f"{role}-{branch_id or 'all'}@dm.test"
        with run_on_commit():
            invited = data(admin.client.post("/api/v1/staff/", {
                "email": email, "full_name": role.replace("_", " ").title(), "role": role, "branch_id": branch_id,
            }, format="json"))
        data(APIClient().post("/api/v1/auth/password/set/", {
            "token": link_token(mailoutbox, email), "password": PASSWORD,
        }, format="json"))
        session = login(email)
        return SimpleNamespace(client=client_for(session["access"]), user_id=invited["user_id"], email=email,
                               session=session)

    return _make


@pytest.fixture
def make_listed_car(make_staff, corolla_ids, branch):
    """A car taken all the way to the showroom through the API: added, photographed, Doctor-checked, listed."""
    people = {}

    def _make(vin: str = "JTDBR32E720123456", list_price: str = "18500.00", floor_price: str = "17000.00",
              usage: str = "sale", branch_id: int | None = None, **spec) -> dict:
        branch_id = branch_id or branch
        role = "sales_manager" if usage == "sale" else "rental_manager"
        key = (role, branch_id)
        if key not in people:
            people[key] = (make_staff(role, branch_id, email=f"{role}-{branch_id}-cars@dm.test"),
                           make_staff("inspector", branch_id, email=f"inspector-{branch_id}-cars@dm.test"))
        manager, inspector = people[key]
        make_id, model_id = corolla_ids
        car = data(manager.client.post("/api/v1/catalog/vehicles/", {
            "usage": usage, "branch_id": branch_id, "make_id": make_id, "model_id": model_id, "vin": vin,
            "year": 2021, "body_type": "sedan", "condition": "used", "fuel_type": "petrol", "transmission": "automatic",
            "drivetrain": "fwd", "engine_capacity_cc": 1600, "exterior_color": "White", "mileage_km": 45000,
            "list_price": list_price, "floor_price": floor_price, "cost_price": "15000.00", **spec}, format="json"))
        data(manager.client.post(f"/api/v1/catalog/vehicles/{car['id']}/photos/", {"image": jpeg()}, format="multipart"))
        report = data(inspector.client.post(f"/api/v1/catalog/vehicles/{car['id']}/inspections/",
                                            {"odometer_km": 45000}, format="json"))
        checklist = data(APIClient().get("/api/v1/catalog/options/"))["doctor_check"]
        items = [{"code": item["code"], "result": "na" if cat["code"] == "ev_hybrid" else "pass"}
                 for cat in checklist for item in cat["items"]]
        data(inspector.client.put(f"/api/v1/catalog/inspections/{report['id']}/items/", {"items": items}, format="json"))
        data(inspector.client.post(f"/api/v1/catalog/inspections/{report['id']}/complete/", {}, format="json"))
        return data(manager.client.post(f"/api/v1/catalog/vehicles/{car['id']}/move/", {"to_status": "available"},
                                        format="json"))

    return _make
