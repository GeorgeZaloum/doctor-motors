"""Bring-a-friend: a customer shares a code; when the friend completes a first purchase or rental, both
get points. A person can be referred once, never by themself, and only before their first purchase."""
import secrets

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from shared.exceptions import Conflict, NotFound, RuleViolation

from ..models import LoyaltyEntry, LoyaltyReason, Referral, ReferralClaim
from . import loyalty

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def my_referral(*, user_id: int) -> Referral:
    found = Referral.objects.filter(referrer_user_id=user_id).first()
    while found is None:
        try:
            with transaction.atomic():
                found = Referral.objects.create(referrer_user_id=user_id,
                                                code="".join(secrets.choice(ALPHABET) for _ in range(8)))
        except IntegrityError:
            found = Referral.objects.filter(referrer_user_id=user_id).first()
    return found


@transaction.atomic
def claim(*, user_id: int, code: str) -> ReferralClaim:
    referral = Referral.objects.filter(code=(code or "").strip().upper()).first()
    if referral is None:
        raise NotFound("This invite code does not exist.")
    if referral.referrer_user_id == user_id:
        raise RuleViolation("You cannot use your own invite code.")
    if LoyaltyEntry.objects.filter(account__user_id=user_id, reason=LoyaltyReason.EARNED).exists():
        raise RuleViolation("Invite codes are for new customers, before their first purchase.")
    if ReferralClaim.objects.filter(referred_user_id=user_id).exists():
        raise Conflict("You already joined with an invite code.")
    return ReferralClaim.objects.create(referral=referral, referred_user_id=user_id)


def reward_first_purchase(*, user_id: int, source_type: str, source_id: int) -> bool:
    found = (ReferralClaim.objects.select_for_update().select_related("referral")
             .filter(referred_user_id=user_id, rewarded_at__isnull=True).first())
    if found is None:
        return False
    loyalty.move_points(user_id=found.referral.referrer_user_id, points=settings.REFERRAL_BONUS_POINTS,
                  reason=LoyaltyReason.REFERRAL_BONUS, source_type="referral", source_id=found.id)
    loyalty.move_points(user_id=user_id, points=settings.REFERRAL_WELCOME_POINTS, reason=LoyaltyReason.WELCOME,
                  source_type="referral", source_id=found.id)
    found.rewarded_at = timezone.now()
    found.rewarded_source_type, found.rewarded_source_id = source_type, source_id
    found.save(update_fields=["rewarded_at", "rewarded_source_type", "rewarded_source_id", "updated_at"])
    return True


@transaction.atomic
def record_purchase(*, user_id: int, amount, source_type: str, source_id: int) -> int:
    """A deal or booking was paid: earn points, and reward the referral if this was the first one."""
    earned = loyalty.earn(user_id=user_id, amount=amount, source_type=source_type, source_id=source_id)
    reward_first_purchase(user_id=user_id, source_type=source_type, source_id=source_id)
    return earned


def stats(*, user_id: int) -> dict:
    referral = my_referral(user_id=user_id)
    claims = referral.claims.all()
    return {"code": referral.code, "friends_joined": claims.count(),
            "friends_rewarded": claims.filter(rewarded_at__isnull=False).count()}
