"""Sign-in, tokens and sign-out.

Every token carries a stamp: an HMAC over the password hash, the session generation and the current staff
role and branch. Changing the password, signing out everywhere, deactivation or any change of role or
branch changes the stamp - and every token issued before stops working on the next request.
"""
from dataclasses import dataclass

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from shared.exceptions import AccessDenied, AuthenticationError

from ..models import LoginEvent, StaffAssignment, User
from ..roles import Role
from . import links, mfa
from .users import authenticate, find_by_email, get_user, set_password

STAMP_CLAIM = "stamp"
MFA_SALT = "identity.mfa-challenge"


@dataclass(frozen=True)
class Session:
    access: str
    refresh: str
    user: User
    role: str
    branch_id: int | None


@dataclass(frozen=True)
class MfaChallenge:
    challenge: str


class EmailNotVerified(AccessDenied):
    code = "email_not_verified"


def _assignment(user_id: int) -> StaffAssignment | None:
    return StaffAssignment.objects.filter(user_id=user_id).first()


def _role_and_branch(user_id: int) -> tuple[str, int | None]:
    assignment = _assignment(user_id)
    return (assignment.role, assignment.branch_id) if assignment else (Role.CUSTOMER.value, None)


def session_stamp(user: User, role: str, branch_id: int | None) -> str:
    material = f"{user.password}:{user.session_generation}:{role}:{branch_id}"
    return salted_hmac("identity.session-stamp", material).hexdigest()[:32]


def stamp_is_current(*, user_id: int, stamp: str | None) -> bool:
    user = User.objects.filter(pk=user_id, is_active=True).only("id", "password", "session_generation").first()
    if user is None or not stamp:
        return False
    role, branch_id = _role_and_branch(user_id)
    return constant_time_compare(stamp, session_stamp(user, role, branch_id))


def _issue(user: User) -> Session:
    role, branch_id = _role_and_branch(user.id)
    refresh = RefreshToken.for_user(user)
    refresh[STAMP_CLAIM] = session_stamp(user, role, branch_id)
    refresh["role"] = role
    refresh["branch_id"] = branch_id
    return Session(access=str(refresh.access_token), refresh=str(refresh), user=user, role=role, branch_id=branch_id)


def _log(user: User, succeeded: bool, ip: str | None, agent: str | None) -> None:
    LoginEvent.objects.create(user=user, succeeded=succeeded, ip_address=(ip or "")[:64],
                              user_agent=(agent or "")[:200])


def _open(user: User, ip: str | None, agent: str | None) -> Session:
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    _log(user, True, ip, agent)
    return _issue(user)


def login(*, email: str, password: str, ip: str | None = None, agent: str | None = None) -> Session | MfaChallenge:
    """Not one transaction on purpose: a failed attempt must stay in the person's sign-in history."""
    try:
        user = authenticate(email=email, password=password)
    except AuthenticationError:
        failed = find_by_email(email=email)
        if failed is not None:
            _log(failed, False, ip, agent)
        raise
    if user.email_verified_at is None:
        raise EmailNotVerified("Confirm your email first. We sent you a link.")
    if mfa.is_enabled(user):
        stamp = session_stamp(user, *_role_and_branch(user.id))
        return MfaChallenge(challenge=signing.dumps({"u": user.id, "s": stamp}, salt=MFA_SALT))
    return _open(user, ip, agent)


def complete_mfa_login(*, challenge: str, code: str, ip: str | None = None, agent: str | None = None) -> Session:
    try:
        data = signing.loads(challenge, salt=MFA_SALT, max_age=settings.MFA_CHALLENGE_MINUTES * 60)
    except signing.BadSignature as exc:
        raise AuthenticationError("The sign-in step expired. Sign in again.") from exc
    if not stamp_is_current(user_id=data.get("u"), stamp=data.get("s")):
        raise AuthenticationError("The sign-in step expired. Sign in again.")
    user = get_user(user_id=data["u"])
    with transaction.atomic():
        accepted = mfa.verify(user=user, code=code)
    if not accepted:
        _log(user, False, ip, agent)
        raise AuthenticationError("The code is not right.")
    return _open(user, ip, agent)


def challenge_user(*, challenge: str) -> int | None:
    """Whose challenge this is (for throttling), if it is genuine."""
    try:
        return signing.loads(challenge, salt=MFA_SALT).get("u")
    except signing.BadSignature:
        return None


def refresh_access(*, refresh: str) -> str:
    try:
        token = RefreshToken(refresh)
    except TokenError as exc:
        raise AuthenticationError("Refresh token is invalid or expired.") from exc
    if not stamp_is_current(user_id=token.get("user_id"), stamp=token.get(STAMP_CLAIM)):
        raise AuthenticationError("Your session ended. Sign in again.")
    return str(token.access_token)


def refresh_token_user(*, refresh: str) -> int | None:
    try:
        return RefreshToken(str(refresh)).get("user_id")
    except TokenError:
        return None


def end_all_sessions(*, user_id: int) -> None:
    User.objects.filter(pk=user_id).update(session_generation=F("session_generation") + 1)


@transaction.atomic
def sign_out_everywhere(*, user_id: int) -> None:
    end_all_sessions(user_id=user_id)
    links.close_open(user_id=user_id)


@transaction.atomic
def change_password(*, user_id: int, current_password: str, new_password: str) -> Session:
    """Every other session ends; this one continues with fresh tokens."""
    user = get_user(user_id=user_id)
    if not user.check_password(current_password):
        raise mfa.WrongPassword("The current password is not right.")
    set_password(user=user, password=new_password)
    links.close_open(user_id=user.id)
    return _issue(user)


def login_history(*, user_id: int, limit: int = 20) -> list[LoginEvent]:
    return list(LoginEvent.objects.filter(user_id=user_id)[:limit])
