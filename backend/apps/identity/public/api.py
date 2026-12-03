from collections.abc import Iterable

from ..services import customers, sessions, users
from .dtos import UserDTO


def _dto(user) -> UserDTO:
    return UserDTO(id=user.id, email=user.email, full_name=user.full_name, phone=user.phone,
                   preferred_language=user.preferred_language, is_active=user.is_active)


def get_user(*, user_id: int) -> UserDTO:
    """Raises NotFound for an unknown id."""
    return _dto(users.get_user(user_id=user_id))


def session_is_current(*, user_id: int, stamp: str | None) -> bool:
    """False once the password, the session generation, the staff role or the branch changed since the token
    was issued, or the account was suspended."""
    return sessions.stamp_is_current(user_id=user_id, stamp=stamp)


def get_users_by_ids(*, user_ids: Iterable[int]) -> dict[int, UserDTO]:
    return {user.id: _dto(user) for user in users.get_users_by_ids(user_ids=user_ids)}


def has_verified_license(*, user_id: int) -> bool:
    """A staff member checked this person's driving license and it has not expired."""
    return customers.license_is_valid(user_id=user_id)
