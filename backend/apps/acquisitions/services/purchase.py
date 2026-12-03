"""Taking the car: the seller brings it and the papers, the manager completes the purchase.

In one transaction the car enters our stock (catalog, as a draft) and the seller is owed the accepted price
(billing). If either step is refused, neither happens. Trade-ins are completed by the sale that uses the credit.
"""
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.billing.public import create_payable
from apps.catalog.public import register_acquired_vehicle
from shared.context import RequestContext
from shared.exceptions import AccessDenied, NotFound, RuleViolation
from shared.roles import Role

from ..models import CreditStatus, OfferStatus, Purpose, RequestStatus as S, SellRequest, TradeInCredit
from .requests import staff_get

COMPLETES = {Role.SYSTEM_ADMIN, Role.SALES_MANAGER}


def _accepted_price(found: SellRequest):
    offer = found.offers.filter(status=OfferStatus.ACCEPTED).order_by("-responded_at").first()
    if offer is None:
        raise RuleViolation("The owner has not accepted an offer.")
    return offer.amount


def _register(found: SellRequest, *, source: str, cost_price, by_user_id: int, car: dict) -> int:
    return register_acquired_vehicle(
        branch_id=found.branch_id, make_id=found.make_id, model_id=found.model_id, year=found.year,
        fuel_type=found.fuel_type, transmission=found.transmission, mileage_km=found.mileage_km,
        accident_history=found.accident_history, regional_spec=found.regional_spec, trim=found.trim,
        exterior_color=car.pop("exterior_color", "") or found.exterior_color, cost_price=cost_price, source=source,
        by_user_id=by_user_id, **car)


@transaction.atomic
def complete(*, actor: RequestContext, request_id: int, vin: str, body_type: str, drivetrain: str,
             exterior_color: str = "", engine_capacity_cc: int | None = None, battery_kwh=None) -> SellRequest:
    if actor.role not in COMPLETES:
        raise AccessDenied("Only a sales manager completes a purchase.")
    found = staff_get(actor=actor, request_id=request_id, for_update=True)
    if found.purpose != Purpose.SELL:
        raise RuleViolation("A trade-in is completed by the sale that uses its credit.")
    if found.status != S.ACCEPTED:
        raise RuleViolation("Only an accepted offer can be completed.")
    price = _accepted_price(found)
    car = {"vin": vin, "body_type": body_type, "drivetrain": drivetrain, "exterior_color": exterior_color,
           "engine_capacity_cc": engine_capacity_cc, "battery_kwh": battery_kwh}
    found.vehicle_id = _register(found, source="bought_from_customer", cost_price=price, by_user_id=actor.user_id,
                                 car=car)
    create_payable(external_key=f"acquisition-{found.id}", kind="vehicle_purchase", payee_user_id=found.customer_user_id,
                   branch_id=found.branch_id, source_type="sell_request", source_id=found.id, amount=price,
                   description=f"Car bought from customer (request {found.id})")
    found.status, found.purchased_at = S.PURCHASED, timezone.now()
    found.save(update_fields=["vehicle_id", "status", "purchased_at", "updated_at"])
    return found


def available_credits(*, customer_user_id: int) -> QuerySet[TradeInCredit]:
    return TradeInCredit.objects.filter(customer_user_id=customer_user_id, status=CreditStatus.AVAILABLE,
                                        expires_at__gt=timezone.now()).select_related("request")


@transaction.atomic
def use_credit(*, credit_id: int, customer_user_id: int, source_type: str, source_id: int, by_user_id: int,
               vin: str, body_type: str, drivetrain: str, engine_capacity_cc: int | None = None,
               battery_kwh=None) -> TradeInCredit:
    """The sale using the credit is completed: the traded car enters our stock. Same source again: no-op."""
    credit = TradeInCredit.objects.select_for_update().select_related("request").filter(
        pk=credit_id, customer_user_id=customer_user_id).first()
    if credit is None:
        raise NotFound("Trade-in credit not found.")
    if credit.status == CreditStatus.USED and (credit.used_source_type, credit.used_source_id) == (source_type, source_id):
        return credit
    if credit.status != CreditStatus.AVAILABLE or credit.expires_at <= timezone.now():
        raise RuleViolation("This trade-in credit can no longer be used.")
    found = credit.request
    car = {"vin": vin, "body_type": body_type, "drivetrain": drivetrain, "engine_capacity_cc": engine_capacity_cc,
           "battery_kwh": battery_kwh}
    found.vehicle_id = _register(found, source="trade_in", cost_price=credit.amount, by_user_id=by_user_id, car=car)
    found.status, found.purchased_at = S.CREDITED, timezone.now()
    found.save(update_fields=["vehicle_id", "status", "purchased_at", "updated_at"])
    credit.status, credit.used_at = CreditStatus.USED, timezone.now()
    credit.used_source_type, credit.used_source_id = source_type, source_id
    credit.save(update_fields=["status", "used_at", "used_source_type", "used_source_id", "updated_at"])
    return credit
