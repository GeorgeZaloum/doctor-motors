from collections.abc import Iterable
from dataclasses import asdict
from decimal import Decimal

from django.utils import timezone

from ..services import loyalty, pricing, redemptions, referrals
from .dtos import CampaignSummaryDTO, DiscountLineDTO, PurchaseInput, QuoteDTO


def _dto(result) -> QuoteDTO:
    return QuoteDTO(amount=result.amount, total_discount=result.total_discount, final_amount=result.final_amount,
                    coupon_error=result.coupon_error, points_used=result.points_used,
                    lines=tuple(DiscountLineDTO(line.kind, line.label_ar, line.label_en, line.amount)
                                for line in result.lines))


def quote_price(*, purchase: PurchaseInput, coupon_code: str = "", loyalty_points: int = 0) -> QuoteDTO:
    """What the running offers, a coupon and points would take off. Nothing is recorded."""
    return _dto(pricing.quote(pricing.Purchase(**asdict(purchase)), coupon_code=coupon_code,
                              loyalty_points=loyalty_points))


def apply_offers(*, purchase: PurchaseInput, source_type: str, source_id: int, coupon_code: str = "",
                 loyalty_points: int = 0) -> QuoteDTO:
    """Recompute and record (coupon use, points spent) inside the caller's transaction.
    Raises RuleViolation for an unusable coupon, Conflict if offers were already applied to this source."""
    return _dto(redemptions.apply(purchase=pricing.Purchase(**asdict(purchase)), source_type=source_type,
                                  source_id=source_id, coupon_code=coupon_code, loyalty_points=loyalty_points))


def release_offers(*, source_type: str, source_id: int) -> None:
    """The deal or booking was cancelled before payment: the coupon use and the points come back."""
    redemptions.release(source_type=source_type, source_id=source_id)


def record_purchase(*, customer_user_id: int, amount_paid: Decimal, source_type: str, source_id: int) -> int:
    """Paid: earn loyalty points and reward a referral on a first purchase. Idempotent. Returns points earned."""
    return referrals.record_purchase(user_id=customer_user_id, amount=amount_paid, source_type=source_type,
                                     source_id=source_id)


def reverse_purchase(*, source_type: str, source_id: int) -> None:
    """A paid deal was refunded: take back the points it earned and give back the points it spent."""
    loyalty.reverse_earned(source_type=source_type, source_id=source_id)
    redemptions.release(source_type=source_type, source_id=source_id)


def _campaign(campaign, now) -> CampaignSummaryDTO:
    rules = list(campaign.rules.all())
    best = max(rules, key=lambda rule: (rule.kind == "percent", rule.value), default=None)
    return CampaignSummaryDTO(
        id=campaign.id, name_ar=campaign.name_ar, name_en=campaign.name_en, description_ar=campaign.description_ar,
        description_en=campaign.description_en, starts_at=campaign.starts_at, ends_at=campaign.ends_at,
        is_running=campaign.is_active and campaign.starts_at <= now < campaign.ends_at,
        has_ended=not campaign.is_active or campaign.ends_at <= now,
        applies_to=tuple(sorted({rule.applies_to for rule in rules})),
        headline_kind=best.kind if best else None, headline_value=best.value if best else None)


def get_campaigns_by_ids(*, campaign_ids: Iterable[int]) -> dict[int, CampaignSummaryDTO]:
    """Banner data for these campaigns, running or not. Unknown ids are absent."""
    now = timezone.now()
    return {campaign.id: _campaign(campaign, now) for campaign in pricing.campaigns_by_ids(campaign_ids=campaign_ids)}
