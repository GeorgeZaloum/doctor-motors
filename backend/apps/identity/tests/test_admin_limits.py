"""The system admin runs the staff, but never reaches into anyone's account."""
import pytest
from django.urls import get_resolver

from tests.support import PASSWORD, data, login

pytestmark = pytest.mark.django_db

SECURITY_KEYS = {"password", "stamp", "session_generation", "secret", "recovery_codes", "last_login",
                 "secret_encrypted", "recovery_code_hashes", "token", "token_hash"}


def keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys(v)}
    if isinstance(value, list):
        return {k for item in value for k in keys(item)}
    return set()


def test_staff_and_customer_lists_hold_no_security_data(admin, make_staff, branch, customer):
    make_staff("sales_agent", branch)
    staff = admin.client.get("/api/v1/staff/").json()
    customers = admin.client.get("/api/v1/customers/").json()
    assert not keys(staff) & SECURITY_KEYS
    assert not keys(customers) & SECURITY_KEYS
    assert customer.user_id in [row["id"] for row in customers["data"]]


def test_no_endpoint_lets_anyone_edit_or_impersonate_another_person():
    routes = [str(p.pattern) for p in get_resolver().url_patterns]
    joined = " ".join(routes)
    for forbidden in ("impersonate", "login-as", "set-password-for"):
        assert forbidden not in joined


def test_admin_cannot_change_another_persons_profile_or_password(admin, customer):
    for method, url in [("patch", f"/api/v1/customers/{customer.user_id}/"),
                        ("put", f"/api/v1/customers/{customer.user_id}/"),
                        ("patch", f"/api/v1/staff/{customer.user_id}/"),
                        ("post", f"/api/v1/staff/accounts/{customer.user_id}/password/")]:
        response = getattr(admin.client, method)(url, {"full_name": "Hacked", "password": "x"}, format="json")
        assert response.status_code in (400, 404, 405), (url, response.status_code)
    login(customer.email)  # password unchanged
    assert data(customer.client.get("/api/v1/auth/me/"))["user"]["full_name"] == "Sami Customer"


def test_admin_cannot_read_anyone_elses_login_history(admin, customer):
    history = data(admin.client.get("/api/v1/auth/me/login-history/"))
    assert history and all(set(event) == {"at", "succeeded", "ip_address", "user_agent"} for event in history)
    assert len(history) == 1  # only the admin's own sign-in


def test_role_rules(admin, branch):
    def invite(role, branch_id=None):
        return admin.client.post("/api/v1/staff/", {"email": f"{role}@dm.test", "full_name": "X", "role": role,
                                                    "branch_id": branch_id}, format="json")

    assert invite("sales_agent").status_code == 422  # branch-bound role without a branch
    assert invite("system_admin", branch).status_code == 422  # company-wide role tied to a branch
    assert invite("sales_manager", 999999).status_code == 404  # unknown branch
    assert invite("sales_manager").status_code == 201  # managers may work across branches


def test_role_change_ends_the_persons_sessions(admin, make_staff, branch):
    agent = make_staff("sales_agent", branch)
    data(admin.client.patch(f"/api/v1/staff/{agent.user_id}/", {"role": "sales_manager", "branch_id": None},
                            format="json"))
    assert agent.client.get("/api/v1/auth/me/").status_code == 401
    assert login(agent.email)["role"] == "sales_manager"


def test_suspending_ends_sessions_and_blocks_sign_in(admin, customer):
    data(admin.client.post(f"/api/v1/staff/accounts/{customer.user_id}/suspend/"))
    assert customer.client.get("/api/v1/auth/me/").status_code == 401
    from rest_framework.test import APIClient

    assert APIClient().post("/api/v1/auth/login/", {"email": customer.email, "password": PASSWORD},
                            format="json").status_code == 401
    data(admin.client.post(f"/api/v1/staff/accounts/{customer.user_id}/restore/"))
    login(customer.email)


def test_the_last_admin_stays(admin):
    assert admin.client.post(f"/api/v1/staff/accounts/{admin.user_id}/suspend/").status_code == 422
    assert admin.client.patch(f"/api/v1/staff/{admin.user_id}/", {"role": "accountant"}, format="json").status_code == 422
    assert admin.client.delete(f"/api/v1/staff/{admin.user_id}/").status_code == 422


def test_inviting_an_existing_customer_keeps_their_own_details(admin, customer, mailoutbox, run_on_commit):
    with run_on_commit():
        data(admin.client.post("/api/v1/staff/", {"email": customer.email, "full_name": "Typed By Admin",
                                                  "role": "accountant"}, format="json"))
    assert "token=" not in mailoutbox[-1].body  # a notice, never a password link
    session = login(customer.email)
    assert session["role"] == "accountant" and session["user"]["full_name"] == "Sami Customer"


def test_only_the_admin_manages_staff(make_staff, branch, customer):
    manager = make_staff("sales_manager")
    for person in (manager, customer):
        assert person.client.get("/api/v1/staff/").status_code == 403
        assert person.client.post("/api/v1/staff/", {"email": "x@dm.test", "full_name": "X",
                                                     "role": "system_admin"}, format="json").status_code == 403


def test_staff_records_are_not_reachable_through_the_customer_endpoints(admin, make_staff, branch):
    agent = make_staff("rental_agent", branch)
    assert admin.client.get(f"/api/v1/customers/{agent.user_id}/").status_code == 404
