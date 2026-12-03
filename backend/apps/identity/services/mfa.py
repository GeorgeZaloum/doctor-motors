"""Two-step sign-in with an authenticator app. Only the person themself can set it up or turn it off,
and both need the current password; nobody else (the system admin included) can see or reset it."""
import hashlib
import secrets
from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from shared.exceptions import Conflict, RuleViolation
from shared.secrets import decrypt, encrypt

from ..models import MfaDevice, User
from . import totp
from .users import get_user

RECOVERY_CODES = 8


class WrongCode(RuleViolation):
    code = "wrong_code"


class WrongPassword(RuleViolation):
    """422, not 401: the session is fine - only the password typed to confirm is not."""

    code = "wrong_password"


@dataclass(frozen=True)
class MfaSetup:
    secret: str
    provisioning_uri: str


def _hash(code: str) -> str:
    return hashlib.sha256(code.strip().lower().encode()).hexdigest()


def _check_password(user: User, password: str) -> None:
    if not user.check_password(password):
        raise WrongPassword("The password is not right.")


def is_enabled(user: User) -> bool:
    device = MfaDevice.objects.filter(user=user).first()
    return device is not None and device.confirmed_at is not None


@transaction.atomic
def start_setup(*, user_id: int, password: str) -> MfaSetup:
    user = get_user(user_id=user_id)
    _check_password(user, password)
    if is_enabled(user):
        raise Conflict("Two-step sign-in is already on. Turn it off first to use a new device.")
    secret = totp.new_secret()
    MfaDevice.objects.update_or_create(user=user, defaults={
        "secret_encrypted": encrypt(secret), "confirmed_at": None, "last_used_step": 0, "recovery_code_hashes": [],
    })
    return MfaSetup(secret=secret, provisioning_uri=totp.provisioning_uri(secret=secret, account=user.email))


@transaction.atomic
def confirm_setup(*, user_id: int, code: str) -> list[str]:
    """Turns it on and returns one-time recovery codes (shown once, stored hashed)."""
    device = MfaDevice.objects.select_for_update().filter(user_id=user_id, confirmed_at__isnull=True).first()
    if device is None:
        raise RuleViolation("Start the setup first.")
    step = totp.matching_step(decrypt(device.secret_encrypted), code, after_step=device.last_used_step)
    if step is None:
        raise WrongCode("The code is not right.")
    recovery = [secrets.token_hex(5) for _ in range(RECOVERY_CODES)]
    device.confirmed_at = timezone.now()
    device.last_used_step = step
    device.recovery_code_hashes = [_hash(code) for code in recovery]
    device.save()
    return recovery


@transaction.atomic
def disable(*, user_id: int, password: str, code: str) -> None:
    user = get_user(user_id=user_id)
    _check_password(user, password)
    if not verify(user=user, code=code):
        raise WrongCode("The code is not right.")
    MfaDevice.objects.filter(user=user).delete()


def verify(*, user: User, code: str) -> bool:
    """A fresh authenticator code, or an unused recovery code (spent on use)."""
    device = MfaDevice.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
    if device is None:
        return False
    step = totp.matching_step(decrypt(device.secret_encrypted), code, after_step=device.last_used_step)
    if step is not None:
        device.last_used_step = step
        device.save(update_fields=["last_used_step", "updated_at"])
        return True
    hashed = _hash(code or "")
    if hashed in device.recovery_code_hashes:
        device.recovery_code_hashes = [h for h in device.recovery_code_hashes if h != hashed]
        device.save(update_fields=["recovery_code_hashes", "updated_at"])
        return True
    return False
