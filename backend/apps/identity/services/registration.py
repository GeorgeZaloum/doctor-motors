"""Customer self sign-up and email verification.

The answer to a sign-up never says whether the email already had an account: the owner of an existing
account gets a notice instead of a second account, and the caller always sees the same 202.
"""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ..models import CustomerProfile, LinkPurpose, User
from . import account_mail, links
from .users import find_by_email, normalize_email, set_password


@transaction.atomic
def sign_up(*, email: str, password: str, full_name: str, phone: str = "", preferred_language: str = "ar") -> None:
    existing = find_by_email(email=email)
    if existing is not None:
        User().set_password(password)  # same work as a real sign-up: the timing tells nothing either
        if existing.is_active:
            account_mail.send(user=existing, kind="already_registered")
        return
    user = User(email=normalize_email(email), full_name=full_name.strip(), phone=phone.strip(),
                preferred_language=preferred_language)
    set_password(user=user, password=password)  # validates, then saves the new user
    CustomerProfile.objects.create(user=user)
    _send_verification(user)


def _send_verification(user: User) -> None:
    token = links.issue(user=user, purpose=LinkPurpose.VERIFY_EMAIL,
                        lifetime=timedelta(hours=settings.EMAIL_VERIFICATION_TTL_HOURS))
    account_mail.send(user=user, kind="verify_email", token=token)


@transaction.atomic
def verify_email(*, token: str) -> User:
    link = links.consume(token=token, purposes=[LinkPurpose.VERIFY_EMAIL])
    user = link.user
    if user.email_verified_at is None:
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at"])
    return user


@transaction.atomic
def resend_verification(*, email: str) -> None:
    """Silent for unknown or already verified addresses."""
    user = find_by_email(email=email)
    if user is not None and user.is_active and user.email_verified_at is None and user.has_usable_password():
        _send_verification(user)
