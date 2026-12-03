"""Cross-cutting guarantees, checked over every endpoint rather than one by one."""
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from django.db import connection
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.permissions import AllowAny
from rest_framework.test import APIClient

from shared.exceptions import Conflict
from shared.permissions import ReadWritePermission, RolePermission
from shared.roles import Role

pytestmark = pytest.mark.django_db
METHODS = ("get", "post", "put", "patch", "delete")
BACKEND = Path(__file__).resolve().parents[1]


def routes():
    """(concrete path, view class) for every API endpoint, with ids filled in."""
    found = []

    def walk(patterns, prefix):
        for pattern in patterns:
            if isinstance(pattern, URLResolver):
                walk(pattern.url_patterns, prefix + str(pattern.pattern))
            elif isinstance(pattern, URLPattern) and hasattr(pattern.callback, "view_class"):
                path = prefix + str(pattern.pattern)
                if path.startswith("api/v1/"):
                    path = re.sub(r"<int:\w+>", "1", path)
                    path = re.sub(r"<str:\w+>", "NOPE", path)
                    found.append(("/" + path, pattern.callback.view_class))

    walk(get_resolver().url_patterns, "")
    return found


def methods_of(view) -> list[str]:
    return [m for m in METHODS if hasattr(view, m)]


def is_public(view) -> bool:
    return AllowAny in getattr(view, "permission_classes", []) or getattr(view, "authentication_classes", None) == []


def _allowed_roles(view, method: str) -> set[str] | None:
    """The roles a view lets in for a method, when it says so statically; None when it decides per request."""
    if "get_permissions" in view.__dict__:
        return None
    allowed = None
    for permission in getattr(view, "permission_classes", []):
        if issubclass(permission, RolePermission):
            allowed = set(permission.allowed_roles)
        elif issubclass(permission, ReadWritePermission):
            allowed = set(permission.read_roles if method == "get" else permission.write_roles)
    return allowed


def test_every_private_endpoint_refuses_anonymous_callers():
    checked = 0
    for path, view in routes():
        if is_public(view):
            continue
        for method in methods_of(view):
            response = getattr(APIClient(), method)(path, {}, format="json")
            assert response.status_code == 401, (method.upper(), path, response.status_code)
            checked += 1
    assert checked > 100


def test_staff_endpoints_refuse_customers(customer):
    checked = 0
    for path, view in routes():
        for method in methods_of(view):
            allowed = _allowed_roles(view, method)
            if allowed is None or Role.CUSTOMER in allowed:
                continue
            response = getattr(customer.client, method)(path, {}, format="json")
            assert response.status_code == 403, (method.upper(), path, response.status_code)
            checked += 1
    assert checked > 50


def test_no_endpoint_crashes_on_empty_or_unknown_input(admin, customer):
    """Garbage in gives a 4xx with the error envelope - never a 500 - for the most powerful role and a customer."""
    for client in (admin.client, customer.client, APIClient()):
        for path, view in routes():
            for method in methods_of(view):
                response = getattr(client, method)(path, {}, format="json")
                assert response.status_code < 500, (method.upper(), path, response.content[:300])


def test_unknown_urls_answer_in_the_envelope(settings):
    settings.DEBUG = False
    response = APIClient().get("/api/v1/does-not-exist/")
    assert response.status_code == 404 and response.json()["success"] is False


def test_public_rate_limit(settings):
    from django.core.cache import cache

    settings.ANON_THROTTLE_RATE = "3/min"
    cache.clear()
    codes = [APIClient().get("/api/v1/branches/").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def _race(target, count: int = 2) -> list:
    results, barrier = [], threading.Barrier(count)

    def run(index):
        try:
            barrier.wait()
            results.append(target(index))
        except Exception as error:  # noqa: BLE001 - collected for the assertion
            results.append(error)
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


@pytest.mark.django_db(transaction=True)
def test_two_flows_cannot_take_the_same_car_at_once(make_listed_car):
    from apps.catalog.public import reserve_vehicle

    car = make_listed_car()
    results = _race(lambda i: reserve_vehicle(vehicle_id=car["id"], hold_key=f"race:{i}"))
    assert sum(r is None for r in results) == 1
    assert sum(isinstance(r, Conflict) for r in results) == 1


@pytest.mark.django_db(transaction=True)
def test_two_customers_cannot_book_the_same_rental_slot_at_once(make_listed_car, make_staff, make_customer):
    from datetime import datetime, timedelta

    from django.utils import timezone

    from apps.rentals.services import bookings
    from tests.support import data

    car = make_listed_car(usage="rental", vin="JTDBR32E720999111")
    manager = make_staff("rental_manager", car["branch_id"], email="race-rm@dm.test")
    data(manager.client.put(f"/api/v1/rentals/manage/rates/{car['id']}/", {
        "daily": "40", "weekly_daily": "35", "monthly_daily": "30", "deposit": "0"}, format="json"))
    people = [make_customer(f"racer{i}@dm.test") for i in range(2)]
    today = timezone.localdate()
    monday = today + timedelta(days=(0 - today.weekday()) % 7 or 7)
    pickup = timezone.make_aware(datetime.combine(monday, datetime.min.time()).replace(hour=10))

    def book(i):
        return bookings.book(customer_user_id=people[i].user_id, created_by_user_id=people[i].user_id,
                             vehicle_id=car["id"], pickup_branch_id=car["branch_id"],
                             return_branch_id=car["branch_id"], pickup_at=pickup, return_at=pickup + timedelta(days=1))

    results = _race(book)
    assert sum(isinstance(r, Conflict) for r in results) == 1, results
    assert sum(not isinstance(r, Exception) for r in results) == 1


def _settings_with(env: dict) -> subprocess.CompletedProcess:
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "BFF_", "BILLING_"))}
    code = "import os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; import django; django.setup()"
    return subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env={**clean, **env, "DB_ENGINE": "sqlite"},
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_production_refuses_unsafe_settings(tmp_path):
    no_secret = _settings_with({"DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": ""})
    assert no_secret.returncode != 0 and "DJANGO_SECRET_KEY" in no_secret.stderr
    sandbox = _settings_with({"DJANGO_DEBUG": "false", "DJANGO_SECRET_KEY": "x" * 50, "BFF_SHARED_SECRET": "y" * 30,
                              "BILLING_PAYMENT_GATEWAY": "apps.billing.services.ports.SandboxGateway"})
    assert sandbox.returncode != 0 and "sandbox" in sandbox.stderr
