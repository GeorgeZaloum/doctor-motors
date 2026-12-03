"""People: look-up, credentials check, own profile. Nobody edits another person's profile here."""
from collections.abc import Iterable

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from shared.exceptions import AuthenticationError, NotFound, RuleViolation

from ..models import User


def normalize_email(email: str) -> str:
    return User.objects.normalize_email(email.strip()).lower()


def get_user(*, user_id: int) -> User:
    user = User.objects.filter(pk=user_id).first()
    if user is None:
        raise NotFound("User not found.")
    return user


def get_users_by_ids(*, user_ids: Iterable[int]) -> list[User]:
    return list(User.objects.filter(pk__in=set(user_ids)))


def find_by_email(*, email: str) -> User | None:
    return User.objects.filter(email=normalize_email(email)).first()


def authenticate(*, email: str, password: str) -> User:
    user = find_by_email(email=email)
    if user is None:
        User().set_password(password)  # same time as a wrong password: no account enumeration by timing
        raise AuthenticationError("Invalid email or password.")
    if not user.is_active or not user.check_password(password):
        raise AuthenticationError("Invalid email or password.")
    return user


def set_password(*, user: User, password: str) -> None:
    """Validated against AUTH_PASSWORD_VALIDATORS. Changing it ends every session (the stamp changes)."""
    try:
        validate_password(password, user)
    except ValidationError as exc:
        raise RuleViolation("Password is too weak.", details=list(exc.messages)) from exc
    user.set_password(password)
    if user.pk is None:
        user.save()
    else:
        user.save(update_fields=["password"])


@transaction.atomic
def update_own_profile(*, user_id: int, full_name: str | None = None, phone: str | None = None,
                       preferred_language: str | None = None) -> User:
    user = get_user(user_id=user_id)
    changes = {"full_name": full_name, "phone": phone, "preferred_language": preferred_language}
    fields = [name for name, value in changes.items() if value is not None]
    for name in fields:
        setattr(user, name, changes[name].strip() if name != "preferred_language" else changes[name])
    if fields:
        user.save(update_fields=fields)
    return user
