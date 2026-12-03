"""Binding offers: the manager names a price valid for ACQUISITION_OFFER_HOURS; the owner accepts or declines.

Accepting is the owner's signature: the exact terms (car, price, expiry) are hashed and kept with the time and
address of the answer. An accepted trade-in becomes a credit the customer can spend on one of our cars.
"""
import hashlib
import json
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import AccessDenied, NotFound, RuleViolation
from shared.roles import Role

from ..domain_events import PurchaseOfferMade
from ..models import CreditStatus, OfferStatus, Purpose, PurchaseOffer, RequestStatus as S, TradeInCredit
from .requests import own, staff_get

MAKES_OFFERS = {Role.SYSTEM_ADMIN, Role.SALES_MANAGER}


def terms_hash(sell_request, amount: Decimal, expires_at) -> str:
    terms = {"request": sell_request.id, "purpose": sell_request.purpose, "make": sell_request.make_id,
             "model": sell_request.model_id, "year": sell_request.year, "mileage_km": sell_request.mileage_km,
             "amount": str(amount),
             "expires_at": expires_at.isoformat(), "currency": settings.CURRENCY}
    return hashlib.sha256(json.dumps(terms, sort_keys=True).encode()).hexdigest()


@transaction.atomic
def make(*, actor: RequestContext, request_id: int, amount: Decimal) -> PurchaseOffer:
    if actor.role not in MAKES_OFFERS:
        raise AccessDenied("Only a sales manager makes binding offers.")
    found = staff_get(actor=actor, request_id=request_id, for_update=True)
    if found.status not in (S.APPRAISED, S.OFFERED, S.REJECTED, S.EXPIRED):
        raise RuleViolation("Appraise the car before making an offer.")
    if amount <= 0:
        raise RuleViolation("The offer must be above zero.")
    found.offers.filter(status=OfferStatus.OPEN).update(status=OfferStatus.WITHDRAWN)
    expires_at = timezone.now() + timedelta(hours=settings.ACQUISITION_OFFER_HOURS)
    offer = PurchaseOffer.objects.create(request=found, amount=amount, expires_at=expires_at,
                                         made_by_user_id=actor.user_id,
                                         terms_sha256=terms_hash(found, amount, expires_at))
    found.status = S.OFFERED
    found.save(update_fields=["status", "updated_at"])
    publish(PurchaseOfferMade(request_id=found.id, customer_user_id=found.customer_user_id, amount=amount,
                              expires_at=expires_at))
    return offer


def _open_offer(found) -> PurchaseOffer:
    offer = found.offers.select_for_update().filter(status=OfferStatus.OPEN).first()
    if offer is None:
        raise NotFound("There is no open offer.")
    if offer.expires_at <= timezone.now():  # the hourly job marks it expired
        raise RuleViolation("This offer has expired. Ask for a new one.")
    return offer


@transaction.atomic
def answer(*, customer_user_id: int, request_id: int, accept: bool, ip: str | None = None) -> PurchaseOffer:
    found = own(customer_user_id=customer_user_id, request_id=request_id, for_update=True)
    offer = _open_offer(found)
    offer.status = OfferStatus.ACCEPTED if accept else OfferStatus.REJECTED
    offer.responded_at, offer.response_ip = timezone.now(), (ip or "")[:64]
    offer.save(update_fields=["status", "responded_at", "response_ip", "updated_at"])
    found.status = S.ACCEPTED if accept else S.REJECTED
    found.save(update_fields=["status", "updated_at"])
    if accept and found.purpose == Purpose.TRADE_IN:
        TradeInCredit.objects.create(request=found, customer_user_id=customer_user_id, amount=offer.amount,
                                     expires_at=timezone.now() + timedelta(days=settings.TRADE_IN_CREDIT_DAYS))
    return offer


def expire_due() -> tuple[int, int]:
    """(offers expired, trade-in credits expired) - the hourly job."""
    now = timezone.now()
    offers = 0
    for offer_id in list(PurchaseOffer.objects.filter(status=OfferStatus.OPEN, expires_at__lte=now)
                         .values_list("id", flat=True)):
        with transaction.atomic():
            offer = PurchaseOffer.objects.select_for_update().select_related("request").get(pk=offer_id)
            if offer.status == OfferStatus.OPEN:
                offer.status = OfferStatus.EXPIRED
                offer.save(update_fields=["status", "updated_at"])
                offer.request.status = S.EXPIRED
                offer.request.save(update_fields=["status", "updated_at"])
                offers += 1
    credits = TradeInCredit.objects.filter(status=CreditStatus.AVAILABLE, expires_at__lte=now).update(
        status=CreditStatus.EXPIRED)
    return offers, credits
