"""Choosing a password from a link (invitation or reset). Either way every older session ends."""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from ..models import LinkPurpose, User
from . import account_mail, links
from .users import find_by_email, set_password

RESET_LIFETIME = timedelta(hours=1)


@transaction.atomic
def request_reset(*, email: str) -> None:
    """Silent whatever the email: the answer never tells whether an account exists."""
    user = find_by_email(email=email)
    if user is None or not user.is_active or not user.has_usable_password():
        return
    token = links.issue(user=user, purpose=LinkPurpose.RESET_PASSWORD, lifetime=RESET_LIFETIME)
    account_mail.send(user=user, kind="reset_password", token=token)


@transaction.atomic
def set_password_from_link(*, token: str, password: str) -> User:
    link = links.consume(token=token, purposes=[LinkPurpose.SET_PASSWORD, LinkPurpose.RESET_PASSWORD])
    user = link.user
    set_password(user=user, password=password)
    if user.email_verified_at is None:  # the link reached this inbox: the address is proven
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at"])
    links.close_open(user_id=user.id)
    return user
