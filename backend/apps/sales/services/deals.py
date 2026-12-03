"""Deals: one car, one customer, one price. Every money figure is computed here from the owners' answers
(the car's price from catalog, offers from promotions, the trade-in from acquisitions) - never taken from a client."""
from decimal import Decimal

from django.db import transaction
from django.db.models import QuerySet

from apps.acquisitions.public import get_usable_trade_in_credit
from apps.identity.public import get_user
from apps.promotions.public import PurchaseInput, quote_price
from shared.context import RequestContext
from shared.exceptions import Conflict, NotFound, RuleViolation
from shared.money import ZERO, money

from ..models import Deal, DealStatus as S, PaymentType, ReservationStatus
from . import access, reservations, stock

EDITABLE = (S.DRAFT, S.PENDING_APPROVAL)


def hold_key(deal_id: int) -> str:
    return f"sale_deal:{deal_id}"


def locked(actor: RequestContext, deal_id: int) -> Deal:
    deal = access.scope(actor, Deal.objects.select_for_update()).filter(pk=deal_id).first()
    if deal is None:
        raise NotFound("Deal not found.")
    return deal


@transaction.atomic
def open_deal(*, actor: RequestContext, customer_user_id: int, vehicle_id: int,
              reservation_id: int | None = None) -> Deal:
    access.ensure_team(actor)
    get_user(user_id=customer_user_id)
    vehicle = stock.car_on_sale(vehicle_id, statuses=("available", "reserved"))
    if actor.branch_id is not None and vehicle.branch_id != actor.branch_id:
        raise NotFound("Vehicle not found.")
    if Deal.objects.filter(vehicle_id=vehicle_id).exclude(status=S.CANCELLED).exists():
        raise Conflict("This car already has a deal.")
    deal = Deal.objects.create(customer_user_id=customer_user_id, vehicle_id=vehicle_id, branch_id=vehicle.branch_id,
                               agent_user_id=actor.user_id, list_price=vehicle.list_price,
                               floor_price=vehicle.floor_price, agreed_price=vehicle.list_price)
    if reservation_id is not None:
        reservation = reservations.active_for(reservation_id=reservation_id, customer_user_id=customer_user_id,
                                              vehicle_id=vehicle_id)
        stock.pass_hold(vehicle_id, reservations.hold_key(reservation.id), hold_key(deal.id))
        reservation.status = ReservationStatus.CONVERTED
        reservation.save(update_fields=["status", "updated_at"])
        deal.reservation, deal.deposit_credit = reservation, reservation.deposit
    else:
        stock.hold(vehicle_id, hold_key(deal.id))
    reprice(deal)
    deal.save()
    return deal


def purchase_of(deal: Deal, *, floor: Decimal | None = None) -> PurchaseInput:
    vehicle = stock.car(deal.vehicle_id)
    return PurchaseInput(usage="sale", amount=deal.agreed_price, customer_user_id=deal.customer_user_id,
                         make_id=vehicle.make_id, model_id=vehicle.model_id, body_type=vehicle.body_type,
                         fuel_type=vehicle.fuel_type, condition=vehicle.condition, branch_id=deal.branch_id,
                         year=vehicle.year, floor_amount=floor)


def floor_for(deal: Deal) -> Decimal | None:
    """Offers may not go under the floor - or under the agreed price when a manager approved going lower."""
    if deal.floor_price is None:
        return None
    return min(deal.floor_price, deal.agreed_price)


def apply_quote(deal: Deal, result) -> None:
    deal.discount_total = result.total_discount
    deal.discount_lines = [{"kind": l.kind, "label_ar": l.label_ar, "label_en": l.label_en, "amount": str(l.amount)}
                           for l in result.lines]
    deal.final_amount = money(result.final_amount - deal.trade_in_amount - deal.deposit_credit)
    if deal.final_amount <= ZERO:
        raise RuleViolation("The trade-in and deposit cover more than the price; lower the trade-in credit.")


def reprice(deal: Deal):
    result = quote_price(purchase=purchase_of(deal, floor=floor_for(deal)), coupon_code=deal.coupon_code,
                         loyalty_points=deal.loyalty_points)
    apply_quote(deal, result)
    return result


@transaction.atomic
def set_terms(*, actor: RequestContext, deal_id: int, agreed_price: Decimal | None = None,
              coupon_code: str | None = None, loyalty_points: int | None = None, payment_type: str | None = None,
              down_payment: Decimal | None = None, months: int | None = None,
              annual_rate_percent: Decimal | None = None, trade_in_credit_id: int | None = None,
              trade_in_car: dict | None = None):
    deal = locked(actor, deal_id)
    if deal.status not in EDITABLE:
        raise RuleViolation("The terms are fixed once the contract is prepared.")
    if agreed_price is not None:
        if agreed_price <= ZERO or agreed_price > deal.list_price:
            raise RuleViolation("The agreed price is above zero and not above the list price.")
        deal.agreed_price, deal.approved_by_user_id, deal.status = agreed_price, None, S.DRAFT
    if coupon_code is not None:
        deal.coupon_code = coupon_code.strip().upper()
    if loyalty_points is not None:
        deal.loyalty_points = loyalty_points
    if trade_in_credit_id is not None:
        credit = get_usable_trade_in_credit(credit_id=trade_in_credit_id, customer_user_id=deal.customer_user_id)
        deal.trade_in_credit_id, deal.trade_in_amount = credit.id, credit.amount
        deal.trade_in_car = trade_in_car or {}
    if payment_type is not None:
        deal.payment_type = payment_type
    if deal.payment_type == PaymentType.INSTALLMENTS:
        deal.down_payment = down_payment if down_payment is not None else deal.down_payment
        deal.months = months or deal.months
        deal.annual_rate_percent = annual_rate_percent if annual_rate_percent is not None else deal.annual_rate_percent
    result = reprice(deal)
    deal.save()
    return deal, result


@transaction.atomic
def request_approval(*, actor: RequestContext, deal_id: int) -> Deal:
    """A price under the car's floor needs a sales manager's yes before the contract."""
    deal = locked(actor, deal_id)
    if deal.status != S.DRAFT or not needs_approval(deal):
        raise RuleViolation("This deal does not need an approval.")
    deal.status = S.PENDING_APPROVAL
    deal.save(update_fields=["status", "updated_at"])
    return deal


@transaction.atomic
def decide(*, actor: RequestContext, deal_id: int, approve: bool, note: str = "") -> Deal:
    access.ensure_manager(actor)
    deal = locked(actor, deal_id)
    if deal.status != S.PENDING_APPROVAL:
        raise RuleViolation("This deal is not waiting for a decision.")
    deal.approval_note = note[:200]
    if approve:
        deal.status, deal.approved_by_user_id = S.DRAFT, actor.user_id
    else:
        deal.status, deal.agreed_price = S.DRAFT, deal.list_price
        reprice(deal)
    deal.save()
    return deal


def needs_approval(deal: Deal) -> bool:
    return deal.floor_price is not None and deal.agreed_price < deal.floor_price and deal.approved_by_user_id is None


def listing(*, actor: RequestContext, status: str | None = None) -> QuerySet[Deal]:
    rows = access.scope(actor, Deal.objects.all())
    return rows.filter(status=status) if status else rows


def get(*, actor: RequestContext, deal_id: int) -> Deal:
    deal = access.scope(actor, Deal.objects.all()).filter(pk=deal_id).first()
    if deal is None:
        raise NotFound("Deal not found.")
    return deal


def mine(*, customer_user_id: int) -> QuerySet[Deal]:
    return Deal.objects.filter(customer_user_id=customer_user_id).exclude(status=S.DRAFT)


def own(*, customer_user_id: int, deal_id: int, for_update: bool = False) -> Deal:
    rows = Deal.objects.select_for_update() if for_update else Deal.objects.all()
    deal = rows.filter(pk=deal_id, customer_user_id=customer_user_id).exclude(status=S.DRAFT).first()
    if deal is None:
        raise NotFound("Deal not found.")
    return deal
