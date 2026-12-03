"""Money the company owes: the price of a car bought from a person, a sales agent's commission."""
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from shared.context import RequestContext
from shared.exceptions import AccessDenied, Conflict, NotFound, RuleViolation
from shared.money import ZERO

from ..models import Payable, PayableStatus, PaymentMethod
from . import access, ledger


@transaction.atomic
def create(*, external_key: str, kind: str, payee_user_id: int, branch_id: int, source_type: str, source_id: int,
           amount: Decimal, description: str = "") -> Payable:
    existing = Payable.objects.filter(external_key=external_key).first()
    if existing is not None:
        if existing.payee_user_id != payee_user_id or existing.amount != amount:
            raise Conflict("This payable key is already used for something else.")
        return existing
    if amount <= ZERO:
        raise RuleViolation("A payable must be above zero.")
    payable = Payable.objects.create(external_key=external_key, kind=kind, payee_user_id=payee_user_id,
                                     branch_id=branch_id, source_type=source_type, source_id=source_id,
                                     amount=amount, currency=settings.CURRENCY, description=description[:200])
    ledger.book_payable(kind=kind, amount=amount, day=timezone.localdate(), payable_id=payable.id, branch_id=branch_id)
    return payable


def _locked_for(actor: RequestContext, payable_id: int) -> Payable:
    if not access.may_handle_money(actor):
        raise AccessDenied("Only an accountant pays out money.")
    payable = Payable.objects.select_for_update().filter(pk=payable_id).first()
    if payable is None or (actor.branch_id is not None and payable.branch_id != actor.branch_id):
        raise NotFound("Payable not found.")
    return payable


@transaction.atomic
def pay(*, actor: RequestContext, payable_id: int, method: str, reference: str = "") -> Payable:
    payable = _locked_for(actor, payable_id)
    if payable.status != PayableStatus.OPEN:
        raise RuleViolation(f"This payable is {payable.status}.")
    if method == PaymentMethod.ONLINE_CARD:
        raise RuleViolation("Pay out in cash, by bank transfer or by cheque.")
    if method in (PaymentMethod.BANK_TRANSFER, PaymentMethod.CHEQUE) and not reference.strip():
        raise RuleViolation("Give the transfer or cheque reference.")
    payable.status, payable.method, payable.reference = PayableStatus.PAID, method, reference.strip()[:128]
    payable.paid_at, payable.paid_by_user_id = timezone.now(), actor.user_id
    payable.save(update_fields=["status", "method", "reference", "paid_at", "paid_by_user_id", "updated_at"])
    ledger.book_payable_paid(amount=payable.amount, method=method, day=timezone.localdate(), payable_id=payable.id,
                             branch_id=payable.branch_id)
    return payable


@transaction.atomic
def cancel(*, external_key: str) -> None:
    """The deal behind it fell through before anything was paid (called by the owning flow)."""
    payable = Payable.objects.select_for_update().filter(external_key=external_key).first()
    if payable is None or payable.status == PayableStatus.CANCELLED:
        return
    if payable.status == PayableStatus.PAID:
        raise RuleViolation("This payable was already paid out.")
    payable.status = PayableStatus.CANCELLED
    payable.save(update_fields=["status", "updated_at"])
    debit = "1200" if payable.kind == "vehicle_purchase" else "5100"
    ledger.post(day=timezone.localdate(), memo=f"Cancelled payable {payable.id}",
                lines=[("2100", payable.amount, ZERO), (debit, ZERO, payable.amount)], source_type="payable_cancel",
                source_id=payable.id, branch_id=payable.branch_id)


def listing(*, actor: RequestContext, status: str | None = None, kind: str | None = None) -> QuerySet[Payable]:
    if not access.may_handle_money(actor):
        return Payable.objects.none()
    rows = Payable.objects.all() if actor.branch_id is None else Payable.objects.filter(branch_id=actor.branch_id)
    if status:
        rows = rows.filter(status=status)
    if kind:
        rows = rows.filter(kind=kind)
    return rows


def for_payee(*, payee_user_id: int) -> QuerySet[Payable]:
    return Payable.objects.filter(payee_user_id=payee_user_id)
