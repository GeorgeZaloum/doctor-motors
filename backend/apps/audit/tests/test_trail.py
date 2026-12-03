import pytest

from tests.support import data

pytestmark = pytest.mark.django_db


def test_staff_writes_are_recorded_without_bodies(admin, branch):
    data(admin.client.patch(f"/api/v1/branches/manage/{branch}/", {"phone": "+963111"}, format="json"))
    entries = data(admin.client.get("/api/v1/audit/"))
    paths = [entry["path"] for entry in entries]
    assert f"/api/v1/branches/manage/{branch}/" in paths
    assert all(set(entry) == {"id", "at", "user_id", "role", "branch_id", "method", "path", "status_code",
                              "ip_address"} for entry in entries)


def test_customer_actions_and_sign_ins_are_not_recorded(admin, customer):
    customer.client.patch("/api/v1/auth/me/", {"full_name": "Changed"}, format="json")
    paths = [entry["path"] for entry in data(admin.client.get("/api/v1/audit/"))]
    assert not any(path.startswith("/api/v1/auth/") for path in paths)


def test_only_the_admin_reads_the_trail(make_staff):
    accountant = make_staff("accountant")
    assert accountant.client.get("/api/v1/audit/").status_code == 403
