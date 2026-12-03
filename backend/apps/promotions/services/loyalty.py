"""Loyalty points: earned on what a customer pays, spent as a discount, never below zero.
Every automatic movement is recorded once per deal or booking (a unique constraint), so retries are safe."""
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F, QuerySet

from apps.identity.public import get_user
from shared.exceptions import RuleViolation

from ..models import LoyaltyAccount, LoyaltyEntry, LoyaltyReason


def account(*, user_id: int) -> LoyaltyAccount:
    return LoyaltyAccount.objects.get_or_create(user_id=user_id)[0]


def lock_account(*, user_id: int) -> LoyaltyAccount:
    account(user_id=user_id)
    return LoyaltyAccount.objects.select_for_update().get(user_id=user_id)


def balance(*, user_id: int) -> int:
    """Without creating an account: looking is not joining."""
    found = LoyaltyAccount.objects.filter(user_id=user_id).first()
    return found.balance if found else 0


def entries(*, user_id: int) -> QuerySet[LoyaltyEntry]:
    return LoyaltyEntry.objects.filter(account__user_id=user_id)


def move_points(*, user_id: int, points: int, reason: str, source_type: str = "", source_id: int | None = None,
          note: str = "", by_user_id: int | None = None) -> bool:
    """False when this movement was already recorded for this source."""
    holder = lock_account(user_id=user_id)
    if holder.balance + points < 0:
        raise RuleViolation("Not enough points.", details={"balance": holder.balance})
    try:
        with transaction.atomic():
            LoyaltyEntry.objects.create(account=holder, points=points, reason=reason, source_type=source_type,
                                        source_id=source_id, note=note[:200], by_user_id=by_user_id)
    except IntegrityError:
        return False
    LoyaltyAccount.objects.filter(pk=holder.pk).update(balance=F("balance") + points)
    return True


def points_for(amount) -> int:
    return int(amount // settings.LOYALTY_POINTS_PER_UNIT) if amount and amount > 0 else 0


@transaction.atomic
def earn(*, user_id: int, amount, source_type: str, source_id: int) -> int:
    points = points_for(amount)
    if points and move_points(user_id=user_id, points=points, reason=LoyaltyReason.EARNED, source_type=source_type,
                        source_id=source_id):
        return points
    return 0


def spend(*, user_id: int, points: int, source_type: str, source_id: int) -> None:
    if not move_points(user_id=user_id, points=-points, reason=LoyaltyReason.SPENT, source_type=source_type,
                 source_id=source_id):
        raise RuleViolation("Points were already spent on this.")


@transaction.atomic
def refund_spent(*, source_type: str, source_id: int) -> None:
    for spent in LoyaltyEntry.objects.filter(reason=LoyaltyReason.SPENT, source_type=source_type, source_id=source_id):
        move_points(user_id=spent.account.user_id, points=-spent.points, reason=LoyaltyReason.REFUNDED,
              source_type=source_type, source_id=source_id)


@transaction.atomic
def reverse_earned(*, source_type: str, source_id: int) -> None:
    """A paid deal was refunded: take back what it earned (as much as is left on the balance)."""
    for earned in LoyaltyEntry.objects.filter(reason=LoyaltyReason.EARNED, source_type=source_type,
                                              source_id=source_id).select_related("account"):
        holder = lock_account(user_id=earned.account.user_id)
        taken = min(earned.points, holder.balance)
        if taken:
            move_points(user_id=holder.user_id, points=-taken, reason=LoyaltyReason.REVERSED, source_type=source_type,
                  source_id=source_id)


@transaction.atomic
def adjust(*, actor_id: int, user_id: int, points: int, note: str) -> LoyaltyAccount:
    """A manager's correction, always with a reason; recorded with who made it."""
    if not note.strip():
        raise RuleViolation("Say why the points are adjusted.")
    get_user(user_id=user_id)  # NotFound for someone who does not exist
    move_points(user_id=user_id, points=points, reason=LoyaltyReason.ADJUSTMENT, note=note, by_user_id=actor_id)
    return account(user_id=user_id)
