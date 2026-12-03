"""Single-use emailed tokens. Only the hash is stored; issuing a new one closes the open ones."""
import hashlib
import secrets
from datetime import timedelta

from django.utils import timezone

from shared.exceptions import RuleViolation

from ..models import OneTimeLink, User


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue(*, user: User, purpose: str, lifetime: timedelta) -> str:
    close_open(user_id=user.id, purposes=[purpose])
    raw = secrets.token_urlsafe(32)
    OneTimeLink.objects.create(user=user, purpose=purpose, token_hash=_hash(raw),
                               expires_at=timezone.now() + lifetime)
    return raw


def consume(*, token: str, purposes: list[str]) -> OneTimeLink:
    """Locks the link row; the caller must be inside a transaction."""
    link = (OneTimeLink.objects.select_for_update().select_related("user")
            .filter(token_hash=_hash(token), purpose__in=purposes).first())
    if link is None or link.used_at or link.expires_at < timezone.now():
        raise RuleViolation("This link is invalid or has expired.")
    link.used_at = timezone.now()
    link.save(update_fields=["used_at", "updated_at"])
    return link


def close_open(*, user_id: int, purposes: list[str] | None = None) -> None:
    now = timezone.now()
    links = OneTimeLink.objects.filter(user_id=user_id, used_at__isnull=True, expires_at__gt=now)
    if purposes is not None:
        links = links.filter(purpose__in=purposes)
    links.update(expires_at=now)
