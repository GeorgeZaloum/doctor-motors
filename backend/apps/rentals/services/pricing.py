"""What a rental costs: days x the tier rate (daily / from 7 days / from 30 days), each day raised or lowered by
its season, plus extras, plus the one-way fee - then the running offers (promotions)."""
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.utils import timezone

from apps.branches.public import ensure_branch_offers, is_branch_open_at
from apps.promotions.public import PurchaseInput, QuoteDTO, quote_price
from shared.exceptions import RuleViolation
from shared.money import ZERO, money, percent_of

from ..models import Extra, ExtraKind, RentalRate, Season
from . import driving, fleet
from .driving import DrivingTerms


@dataclass(frozen=True)
class RentalQuote:
    days: int
    daily_rate: Decimal
    lines: list[dict]  # {kind, label_ar, label_en, quantity, unit_price, amount}
    rental_amount: Decimal  # what offers apply to (a prepaid tank is never discounted)
    offers: QuoteDTO
    total: Decimal
    deposit: Decimal
    fuel_amount: Decimal = ZERO  # a prepaid tank, added after the offers
    driving: DrivingTerms | None = None


def count_days(pickup_at: datetime, return_at: datetime) -> int:
    hours = (return_at - pickup_at).total_seconds() / 3600
    return max(1, math.ceil(hours / 24 - 1e-9))


def tier_rate(rate: RentalRate, days: int) -> Decimal:
    return rate.monthly_daily if days >= 30 else rate.weekly_daily if days >= 7 else rate.daily


def check_times(*, vehicle_branch_id: int, pickup_branch_id: int, return_branch_id: int, pickup_at: datetime,
                return_at: datetime, rate: RentalRate) -> int:
    if pickup_branch_id != vehicle_branch_id:
        raise RuleViolation("The car is picked up where it is parked.", details={"branch_id": vehicle_branch_id})
    ensure_branch_offers(branch_id=return_branch_id, service="rentals")
    if return_at <= pickup_at or pickup_at < timezone.now():
        raise RuleViolation("The return is after the pickup, and the pickup is not in the past.")
    days = count_days(pickup_at, return_at)
    if days < rate.min_days or days > settings.RENTAL_MAX_DAYS:
        raise RuleViolation(f"This car is rented for {rate.min_days} to {settings.RENTAL_MAX_DAYS} days.")
    if not is_branch_open_at(branch_id=pickup_branch_id, at=pickup_at):
        raise RuleViolation("The pickup branch is closed at that time.")
    if not is_branch_open_at(branch_id=return_branch_id, at=return_at):
        raise RuleViolation("The return branch is closed at that time.")
    return days


def _season_lines(base: Decimal, pickup_at: datetime, days: int) -> list[dict]:
    first = timezone.localtime(pickup_at).date()
    span = [first + timedelta(days=i) for i in range(days)]
    lines = []
    for season in Season.objects.filter(starts_on__lte=span[-1], ends_on__gte=span[0]):
        hit = sum(1 for day in span if season.starts_on <= day <= season.ends_on)
        amount = money(percent_of(base, season.percent) * hit)
        if amount:
            lines.append({"kind": "rental_days", "label_ar": season.name_ar, "label_en": season.name_en,
                          "quantity": hit, "unit_price": str(percent_of(base, season.percent)), "amount": str(amount)})
    return lines


def _extra_lines(chosen: dict[str, int], days: int) -> list[dict]:
    found = {extra.code: extra for extra in Extra.objects.filter(code__in=chosen, is_active=True)}
    unknown = set(chosen) - set(found)
    if unknown:
        raise RuleViolation("Unknown extras.", details={"codes": sorted(unknown)})
    lines = []
    for code, quantity in chosen.items():
        extra = found[code]
        if not 1 <= quantity <= extra.max_quantity:
            raise RuleViolation(f"{extra.name_en}: 1 to {extra.max_quantity}.")
        units = quantity * (days if extra.kind == ExtraKind.PER_DAY else 1)
        lines.append({"kind": "insurance" if extra.is_insurance else "extra", "label_ar": extra.name_ar,
                      "label_en": extra.name_en, "quantity": units, "unit_price": str(extra.price),
                      "amount": str(money(extra.price * units))})
    return lines


def quote(*, customer_user_id: int | None, vehicle_id: int, pickup_branch_id: int, return_branch_id: int,
          pickup_at: datetime, return_at: datetime, extras: dict[str, int] | None = None, coupon_code: str = "",
          loyalty_points: int = 0) -> RentalQuote:
    vehicle = fleet.car(vehicle_id)
    rate = fleet.rate_of(vehicle_id)
    days = check_times(vehicle_branch_id=vehicle.branch_id, pickup_branch_id=pickup_branch_id,
                       return_branch_id=return_branch_id, pickup_at=pickup_at, return_at=return_at, rate=rate)
    daily = tier_rate(rate, days)
    lines = [{"kind": "rental_days", "label_ar": f"{vehicle.title_ar} - {days} يوم",
              "label_en": f"{vehicle.title_en} - {days} day(s)", "quantity": days, "unit_price": str(daily),
              "amount": str(money(daily * days))}]
    lines += _season_lines(daily, pickup_at, days)
    lines += _extra_lines(extras or {}, days)
    if return_branch_id != pickup_branch_id:
        fee = money(Decimal(settings.RENTAL_ONE_WAY_FEE))
        lines.append({"kind": "fee", "label_ar": "تسليم في فرع آخر", "label_en": "One-way return", "quantity": 1,
                      "unit_price": str(fee), "amount": str(fee)})
    amount = money(sum((Decimal(line["amount"]) for line in lines), ZERO))
    terms = driving.terms(rate, vehicle, None)
    fuel = driving.prepaid_line(terms)
    fuel_amount = Decimal(fuel["amount"]) if fuel else ZERO
    if fuel:
        lines.append(fuel)
    offers = quote_price(purchase=PurchaseInput(
        usage="rental", amount=amount, customer_user_id=customer_user_id, make_id=vehicle.make_id,
        model_id=vehicle.model_id, body_type=vehicle.body_type, fuel_type=vehicle.fuel_type, branch_id=vehicle.branch_id,
        year=vehicle.year, rental_days=days), coupon_code=coupon_code, loyalty_points=loyalty_points)
    return RentalQuote(days=days, daily_rate=daily, lines=lines, rental_amount=amount, offers=offers,
                       total=money(offers.final_amount + fuel_amount), deposit=rate.deposit, fuel_amount=fuel_amount,
                       driving=terms)
