"""Applying a quote to a real deal or booking (inside the caller's transaction), and undoing it.

The quote is always recomputed here: what a client sent is never trusted. The coupon row is locked while
its limits are counted, so two customers cannot both take the last use.
"""
from django.db import transaction
from django.utils import timezone

from shared.exceptions import Conflict, RuleViolation

from ..models import Coupon, CouponRedemption, LoyaltyEntry, LoyaltyReason
from . import loyalty
from .pricing import Purchase, Quote, normalize_code, quote


@transaction.atomic
def apply(*, purchase: Purchase, source_type: str, source_id: int, coupon_code: str = "",
          loyalty_points: int = 0) -> Quote:
    if CouponRedemption.objects.filter(source_type=source_type, source_id=source_id, released_at__isnull=True).exists() \
            or LoyaltyEntry.objects.filter(reason=LoyaltyReason.SPENT, source_type=source_type,
                                           source_id=source_id).exists():
        raise Conflict("Offers were already applied to this; release them first.")
    coupon = None
    if coupon_code:
        coupon = Coupon.objects.select_for_update().filter(code=normalize_code(coupon_code)).first()
    if loyalty_points and purchase.customer_user_id:
        loyalty.lock_account(user_id=purchase.customer_user_id)
    result = quote(purchase, coupon_code=coupon_code, loyalty_points=loyalty_points, coupon=coupon)
    if coupon_code and result.coupon_error:
        raise RuleViolation("This coupon cannot be used here.", details={"reason": result.coupon_error})
    if result.coupon_id is not None:
        line = next(line for line in result.lines if line.kind == "coupon")
        CouponRedemption.objects.create(coupon_id=result.coupon_id, user_id=purchase.customer_user_id or 0,
                                        source_type=source_type, source_id=source_id, amount=line.amount)
    if result.points_used:
        loyalty.spend(user_id=purchase.customer_user_id, points=result.points_used, source_type=source_type,
                      source_id=source_id)
    return result


@transaction.atomic
def release(*, source_type: str, source_id: int) -> None:
    """The deal or booking was cancelled: the coupon use and the spent points come back. Safe to repeat."""
    CouponRedemption.objects.filter(source_type=source_type, source_id=source_id,
                                    released_at__isnull=True).update(released_at=timezone.now())
    loyalty.refund_spent(source_type=source_type, source_id=source_id)
