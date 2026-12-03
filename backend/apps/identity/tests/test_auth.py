import pytest
from rest_framework.test import APIClient

from apps.identity.services import totp
from tests.support import PASSWORD, client_for, data, link_token, login

pytestmark = pytest.mark.django_db
anon = APIClient


def signup(email="new@dm.test", **extra):
    return anon().post("/api/v1/auth/signup/", {"email": email, "password": PASSWORD, "full_name": "New Person",
                                                **extra}, format="json")


def test_sign_up_needs_a_confirmed_email_before_sign_in(mailoutbox, run_on_commit):
    with run_on_commit():
        assert signup().status_code == 202
    blocked = anon().post("/api/v1/auth/login/", {"email": "new@dm.test", "password": PASSWORD}, format="json")
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "email_not_verified"
    data(anon().post("/api/v1/auth/verify-email/", {"token": link_token(mailoutbox, "new@dm.test")}, format="json"))
    session = login("new@dm.test")
    assert session["role"] == "customer" and session["branch_id"] is None


def test_sign_up_never_reveals_an_existing_account(customer, mailoutbox, run_on_commit):
    mailoutbox.clear()
    with run_on_commit():
        response = signup(email=customer.email)
    assert response.status_code == 202
    assert len(mailoutbox) == 1 and "token=" not in mailoutbox[0].body  # a notice to the owner, no new account
    assert login(customer.email)["user"]["id"] == customer.user_id  # the password did not change


def test_weak_password_is_refused(db):
    response = signup(password="12345678")
    assert response.status_code == 422


def test_verification_link_works_once(mailoutbox, run_on_commit):
    with run_on_commit():
        signup()
    token = link_token(mailoutbox, "new@dm.test")
    data(anon().post("/api/v1/auth/verify-email/", {"token": token}, format="json"))
    assert anon().post("/api/v1/auth/verify-email/", {"token": token}, format="json").status_code == 422


def test_wrong_password_and_unknown_email_look_the_same(customer):
    wrong = anon().post("/api/v1/auth/login/", {"email": customer.email, "password": "nope-nope-nope"}, format="json")
    unknown = anon().post("/api/v1/auth/login/", {"email": "ghost@dm.test", "password": "nope-nope-nope"}, format="json")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"] == unknown.json()["error"]


def test_failed_attempts_show_in_the_persons_own_history(customer):
    anon().post("/api/v1/auth/login/", {"email": customer.email, "password": "nope-nope-nope"}, format="json")
    history = data(customer.client.get("/api/v1/auth/me/login-history/"))
    assert [event["succeeded"] for event in history][:2] == [False, True]


def test_changing_the_password_ends_every_other_session(customer):
    other_device = client_for(login(customer.email)["access"])
    fresh = data(customer.client.post("/api/v1/auth/password/change/", {
        "current_password": PASSWORD, "new_password": "An0ther-Strong-Pass!",
    }, format="json"))
    assert other_device.get("/api/v1/auth/me/").status_code == 401
    assert client_for(fresh["access"]).get("/api/v1/auth/me/").status_code == 200


def test_refresh_token_dies_with_sign_out_everywhere(customer):
    refresh = customer.session["refresh"]
    assert anon().post("/api/v1/auth/refresh/", {"refresh": refresh}, format="json").status_code == 200
    assert customer.client.post("/api/v1/auth/sign-out-everywhere/").status_code == 204
    assert anon().post("/api/v1/auth/refresh/", {"refresh": refresh}, format="json").status_code == 401
    assert customer.client.get("/api/v1/auth/me/").status_code == 401


def test_password_reset_is_silent_and_single_use(customer, mailoutbox, run_on_commit):
    mailoutbox.clear()
    with run_on_commit():
        assert anon().post("/api/v1/auth/password/reset/", {"email": customer.email}, format="json").status_code == 202
        assert anon().post("/api/v1/auth/password/reset/", {"email": "ghost@dm.test"}, format="json").status_code == 202
    assert len(mailoutbox) == 1
    token = link_token(mailoutbox, customer.email)
    new = {"token": token, "password": "Brand-New-Pass-2026"}
    data(anon().post("/api/v1/auth/password/set/", new, format="json"))
    assert anon().post("/api/v1/auth/password/set/", new, format="json").status_code == 422
    assert customer.client.get("/api/v1/auth/me/").status_code == 401  # old sessions ended
    login(customer.email, "Brand-New-Pass-2026")


def test_own_profile_update_only_touches_allowed_fields(customer):
    updated = data(customer.client.patch("/api/v1/auth/me/", {
        "full_name": "Sami K.", "preferred_language": "en", "email": "hijack@dm.test",
    }, format="json"))
    assert updated["full_name"] == "Sami K." and updated["email"] == customer.email


def _enable_mfa(person) -> str:
    setup = data(person.client.post("/api/v1/auth/mfa/setup/", {"password": PASSWORD}, format="json"))
    code = totp.code_at(setup["secret"], totp.current_step())
    codes = data(person.client.post("/api/v1/auth/mfa/confirm/", {"code": code}, format="json"))["recovery_codes"]
    assert len(codes) == 8
    return setup["secret"], codes


def test_two_step_sign_in(customer):
    secret, recovery = _enable_mfa(customer)
    step = anon().post("/api/v1/auth/login/", {"email": customer.email, "password": PASSWORD}, format="json")
    assert step.status_code == 202 and "access" not in step.json()["data"]
    challenge = step.json()["data"]["challenge"]
    used = totp.code_at(secret, totp.current_step())  # already spent when confirming the setup
    assert anon().post("/api/v1/auth/login/mfa/", {"challenge": challenge, "code": used}, format="json").status_code == 401
    session = data(anon().post("/api/v1/auth/login/mfa/", {"challenge": challenge, "code": recovery[0]}, format="json"))
    assert session["access"]
    again = anon().post("/api/v1/auth/login/mfa/", {"challenge": challenge, "code": recovery[0]}, format="json")
    assert again.status_code == 401  # a recovery code works once


def test_mfa_challenge_cannot_be_forged(customer):
    _enable_mfa(customer)
    response = anon().post("/api/v1/auth/login/mfa/", {"challenge": "eyJ1IjoxfQ:fake:sig", "code": "123456"},
                           format="json")
    assert response.status_code == 401


def test_turning_mfa_off_needs_password_and_code(customer):
    secret, recovery = _enable_mfa(customer)
    bad = customer.client.post("/api/v1/auth/mfa/disable/", {"password": "wrong-password", "code": recovery[0]},
                               format="json")
    assert bad.status_code == 422
    assert customer.client.post("/api/v1/auth/mfa/disable/", {"password": PASSWORD, "code": recovery[1]},
                                format="json").status_code == 204
    assert data(customer.client.get("/api/v1/auth/mfa/"))["enabled"] is False


def test_login_throttle_per_account(settings, customer):
    from django.core.cache import cache

    settings.AUTH_ACCOUNT_THROTTLE_RATE = "3/min"
    cache.clear()
    codes = [anon().post("/api/v1/auth/login/", {"email": customer.email, "password": "x" * 12}, format="json")
             .status_code for _ in range(4)]
    assert codes == [401, 401, 401, 429]


def test_totp_matches_the_rfc_test_vector():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # RFC 6238 SHA-1 seed "12345678901234567890"
    assert totp.code_at(secret, 59 // 30) == "287082"
    assert totp.code_at(secret, 1111111109 // 30) == "081804"
