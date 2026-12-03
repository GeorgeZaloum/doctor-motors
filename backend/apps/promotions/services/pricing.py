"""The price engine: which offers apply to a purchase, and how they combine. Defined once, here.

Order: automatic campaigns (the best non-stackable one, plus every stackable one) -> a coupon (added to the
campaigns if it stacks with them, otherwise whichever of the two gives more) -> loyalty points (at most
LOYALTY_MAX_SHARE_PERCENT of what is left). Nothing ever takes the price below the seller's floor.
"""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone

from shared.money import ZERO, money, percent_of

from ..models import Campaign, Coupon, CouponRedemption, DiscountKind, DiscountRule, LoyaltyAccount


@dataclass(frozen=True)
class Purchase:
    usage: str  # sale | rental
    amount: Decimal
    customer_user_id: int | None = None
    make_id: int | None = None
    model_id: int | None = None
    body_type: str = ""
    fuel_type: str = ""
    condition: str = ""
    branch_id: int | None = None
    year: int | None = None
    rental_days: int | None = None
    floor_amount: Decimal | None = None
    at: datetime | None = None


@dataclass(frozen=True)
class QuoteLine:
    kind: str  # campaign | coupon | loyalty
    ref_id: int | None
    label_ar: str
    label_en: str
    amount: Decimal


@dataclass(frozen=True)
class Quote:
    amount: Decimal
    lines: tuple[QuoteLine, ...]
    total_discount: Decimal
    final_amount: Decimal
    coupon_id: int | None = None
    coupon_error: str | None = None
    points_used: int = 0
    notes: tuple[str, ...] = field(default_factory=tuple)


def _discount(kind: str, value: Decimal, max_discount: Decimal | None, amount: Decimal) -> Decimal:
    raw = percent_of(amount, value) if kind == DiscountKind.PERCENT else money(value)
    if max_discount is not None:
        raw = min(raw, max_discount)
    return min(raw, amount)


def _matches(rule: DiscountRule, p: Purchase) -> bool:
    checks = [
        rule.applies_to in (p.usage, "both"),
        rule.min_amount is None or p.amount >= rule.min_amount,
        rule.make_id is None or rule.make_id == p.make_id,
        rule.model_id is None or rule.model_id == p.model_id,
        not rule.body_type or rule.body_type == p.body_type,
        not rule.fuel_type or rule.fuel_type == p.fuel_type,
        not rule.condition or rule.condition == p.condition,
        rule.branch_id is None or rule.branch_id == p.branch_id,
        rule.min_year is None or (p.year or 0) >= rule.min_year,
        rule.max_year is None or (p.year or 9999) <= rule.max_year,
        rule.min_rental_days is None or (p.rental_days or 0) >= rule.min_rental_days,
    ]
    return all(checks)


def campaign_lines(p: Purchase) -> list[QuoteLine]:
    at = p.at or timezone.now()
    running = Campaign.objects.filter(is_active=True, starts_at__lte=at, ends_at__gt=at).prefetch_related("rules")
    best_single: QuoteLine | None = None
    stacked: list[QuoteLine] = []
    for campaign in running:
        amounts = [_discount(r.kind, r.value, r.max_discount, p.amount) for r in campaign.rules.all() if _matches(r, p)]
        if not amounts or max(amounts) <= ZERO:
            continue
        line = QuoteLine("campaign", campaign.id, campaign.name_ar, campaign.name_en, max(amounts))
        if campaign.stackable:
            stacked.append(line)
        elif best_single is None or line.amount > best_single.amount:
            best_single = line
    return ([best_single] if best_single else []) + stacked


def normalize_code(code: str) -> str:
    return (code or "").strip().upper()


def coupon_problem(coupon: Coupon | None, p: Purchase) -> str | None:
    """Why this coupon cannot be used on this purchase, as a stable code - or None."""
    at = p.at or timezone.now()
    if coupon is None or not coupon.is_active:
        return "coupon_unknown"
    if not coupon.starts_at <= at < coupon.ends_at:
        return "coupon_expired" if at >= coupon.ends_at else "coupon_not_started"
    if coupon.applies_to not in (p.usage, "both"):
        return "coupon_not_for_this"
    if coupon.min_amount is not None and p.amount < coupon.min_amount:
        return "coupon_minimum_not_met"
    if coupon.owner_user_id is not None and coupon.owner_user_id != p.customer_user_id:
        return "coupon_unknown"  # a personal coupon looks unknown to everyone else
    live = CouponRedemption.objects.filter(coupon=coupon, released_at__isnull=True)
    if coupon.max_redemptions is not None and live.count() >= coupon.max_redemptions:
        return "coupon_used_up"
    if p.customer_user_id is not None and \
            live.filter(user_id=p.customer_user_id).count() >= coupon.per_customer_limit:
        return "coupon_already_used"
    return None


def _points_room(p: Purchase, after_discounts: Decimal, requested: int) -> int:
    if requested <= 0 or p.customer_user_id is None:
        return 0
    account = LoyaltyAccount.objects.filter(user_id=p.customer_user_id).first()
    balance = account.balance if account else 0
    value = Decimal(settings.LOYALTY_POINT_VALUE)
    by_share = int(percent_of(after_discounts, Decimal(settings.LOYALTY_MAX_SHARE_PERCENT)) / value)
    room = after_discounts - (p.floor_amount or ZERO)
    by_floor = int(max(room, ZERO) / value)
    return max(0, min(requested, balance, by_share, by_floor))


def quote(p: Purchase, *, coupon_code: str = "", loyalty_points: int = 0, coupon: Coupon | None = None) -> Quote:
    lines = campaign_lines(p)
    coupon_error = None
    coupon_id = None
    if coupon_code:
        coupon = coupon or Coupon.objects.filter(code=normalize_code(coupon_code)).first()
        coupon_error = coupon_problem(coupon, p)
        if coupon_error is None:
            coupon_line = QuoteLine("coupon", coupon.id, coupon.description or coupon.code,
                                    coupon.description or coupon.code,
                                    _discount(coupon.kind, coupon.value, coupon.max_discount, p.amount))
            if coupon.stacks_with_campaigns:
                lines.append(coupon_line)
            elif coupon_line.amount >= sum((line.amount for line in lines), ZERO):
                lines = [coupon_line]
            else:
                coupon_error = "coupon_less_than_offer"  # the running offer already gives more
            coupon_id = coupon.id if coupon_line in lines else None
    notes = []
    ceiling = p.amount - (p.floor_amount or ZERO)
    discount = min(sum((line.amount for line in lines), ZERO), max(ceiling, ZERO), p.amount)
    if discount < sum((line.amount for line in lines), ZERO):
        notes.append("capped_at_floor_price")
        lines = _scale(lines, discount)
    points = _points_room(p, p.amount - discount, loyalty_points)
    if points:
        points_amount = money(Decimal(points) * Decimal(settings.LOYALTY_POINT_VALUE))
        lines.append(QuoteLine("loyalty", None, "نقاط الولاء", "Loyalty points", points_amount))
        discount += points_amount
    return Quote(amount=p.amount, lines=tuple(lines), total_discount=money(discount),
                 final_amount=money(p.amount - discount), coupon_id=coupon_id, coupon_error=coupon_error,
                 points_used=points, notes=tuple(notes))


def _scale(lines: list[QuoteLine], total: Decimal) -> list[QuoteLine]:
    """Shrink the lines to `total`, last ones first, so the cap shows where it bit."""
    left = total
    scaled = []
    for line in lines:
        part = min(line.amount, left)
        left -= part
        if part > ZERO:
            scaled.append(QuoteLine(line.kind, line.ref_id, line.label_ar, line.label_en, part))
    return scaled


def coupon_usage_counts(coupon_ids: list[int]) -> dict[int, int]:
    rows = (CouponRedemption.objects.filter(coupon_id__in=coupon_ids, released_at__isnull=True)
            .values("coupon_id").annotate(n=Count("id")))
    return {row["coupon_id"]: row["n"] for row in rows}


def running_campaigns(*, usage: str | None = None):
    now = timezone.now()
    rows = Campaign.objects.filter(is_active=True, starts_at__lte=now, ends_at__gt=now).prefetch_related("rules")
    if usage:
        rows = rows.filter(Q(rules__applies_to=usage) | Q(rules__applies_to="both")).distinct()
    return rows


@dataclass(frozen=True)
class CouponCheck:
    valid: bool
    reason: str | None
    description: str
    kind: str | None
    value: Decimal | None


def check_coupon(*, code: str, usage: str, customer_user_id: int) -> CouponCheck:
    """For the checkout page, before a price is known: is this code usable by this person for this?
    Minimum amounts are checked later, on the real price."""
    coupon = Coupon.objects.filter(code=normalize_code(code)).first()
    problem = coupon_problem(coupon, Purchase(usage=usage, amount=Decimal("999999999"),
                                              customer_user_id=customer_user_id))
    if problem:
        return CouponCheck(False, problem, "", None, None)
    return CouponCheck(True, None, coupon.description, coupon.kind, coupon.value)


def campaigns_by_ids(*, campaign_ids) -> list[Campaign]:
    return list(Campaign.objects.filter(pk__in=set(campaign_ids)).prefetch_related("rules"))
