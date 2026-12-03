"""After the signature: the payment arrives, the car is handed over - or the deal is cancelled.

`invoice_paid` runs from the durable InvoicePaid event (and from the reconcile job), so it must be idempotent:
the car is marked sold, the trade-in enters our stock, loyalty points are earned and the agent's commission is
owed - each step keyed to this deal, so a second run changes nothing.
"""
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.acquisitions.public import use_trade_in_credit
from apps.billing.public import (
    cancel_installment_plan,
    cancel_payable,
    create_payable,
    get_invoices_by_ids,
    refund_invoice,
    void_invoice,
)
from apps.promotions.public import record_purchase, release_offers, reverse_purchase
from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import AccessDenied, RuleViolation
from shared.money import ZERO, percent_of

from ..models import Deal, DealStatus as S
from ..public.events import DealPaid
from . import access, reservations, stock
from .deals import hold_key, locked

HANDOVER_ITEMS = ("keys", "registration_papers", "doctor_check_report", "features_explained")


def invoice_paid(*, deal_id: int, invoice_id: int) -> bool:
    """True when this call moved the deal to paid. Call inside a transaction."""
    deal = Deal.objects.select_for_update().filter(pk=deal_id).first()
    if deal is None or deal.invoice_id != invoice_id or deal.status != S.AWAITING_PAYMENT:
        return False
    stock.sold(deal.vehicle_id, hold_key(deal.id))
    if deal.trade_in_credit_id:
        use_trade_in_credit(credit_id=deal.trade_in_credit_id, customer_user_id=deal.customer_user_id,
                            source_type="sale_deal", source_id=deal.id, by_user_id=deal.agent_user_id,
                            vin=deal.trade_in_car["vin"], body_type=deal.trade_in_car["body_type"],
                            drivetrain=deal.trade_in_car["drivetrain"],
                            engine_capacity_cc=deal.trade_in_car.get("engine_capacity_cc"),
                            battery_kwh=deal.trade_in_car.get("battery_kwh"))
    record_purchase(customer_user_id=deal.customer_user_id, amount_paid=deal.final_amount, source_type="sale_deal",
                    source_id=deal.id)
    deal.commission_amount = percent_of(deal.final_amount, Decimal(settings.SALES_COMMISSION_PERCENT))
    if deal.commission_amount > ZERO:
        create_payable(external_key=f"commission-deal-{deal.id}", kind="commission", payee_user_id=deal.agent_user_id,
                       branch_id=deal.branch_id, source_type="sale_deal", source_id=deal.id,
                       amount=deal.commission_amount, description=f"Commission on deal {deal.id}")
    deal.status, deal.paid_at = S.PAID, timezone.now()
    deal.save(update_fields=["status", "paid_at", "commission_amount", "updated_at"])
    publish(DealPaid(deal_id=deal.id, customer_user_id=deal.customer_user_id, agent_user_id=deal.agent_user_id,
                     final_amount=deal.final_amount))
    return True


@transaction.atomic
def deliver(*, actor: RequestContext, deal_id: int, checklist: dict[str, bool]) -> Deal:
    deal = locked(actor, deal_id)
    if deal.status != S.PAID:
        raise RuleViolation("A car is handed over after it is paid.")
    missing = [item for item in HANDOVER_ITEMS if not checklist.get(item)]
    if missing:
        raise RuleViolation("Finish the handover checklist.", details={"missing": missing})
    deal.status, deal.delivered_at, deal.delivery_checklist = S.DELIVERED, timezone.now(), checklist
    deal.save(update_fields=["status", "delivered_at", "delivery_checklist", "updated_at"])
    return deal


def _undo_billing(deal: Deal, reason: str) -> None:
    if deal.plan_id:
        cancel_installment_plan(plan_id=deal.plan_id, reason=reason)
    if deal.invoice_id:
        invoice = get_invoices_by_ids(invoice_ids=[deal.invoice_id])[deal.invoice_id]
        paid = invoice.total - invoice.balance
        if paid > ZERO:
            refund_invoice(invoice_id=deal.invoice_id, amount=paid, reason=reason)
        if invoice.status not in ("void", "refunded", "paid"):
            void_invoice(invoice_id=deal.invoice_id, reason=reason)
    if deal.reservation is not None and deal.reservation.paid_at is not None:
        refund_invoice(invoice_id=deal.reservation.invoice_id, amount=deal.reservation.deposit, reason=reason)


@transaction.atomic
def cancel(*, actor: RequestContext, deal_id: int, reason: str) -> Deal:
    """Before payment: the agent may cancel. After payment and before handover: a manager, with a full refund.
    A paid deal that used a trade-in is undone by hand (the traded car is already ours)."""
    deal = locked(actor, deal_id)
    if not reason.strip():
        raise RuleViolation("Say why the deal is cancelled.")
    if deal.status in (S.DELIVERED, S.CANCELLED):
        raise RuleViolation(f"A {deal.status} deal cannot be cancelled.")
    if deal.status == S.PAID:
        if actor.role not in access.MANAGERS:
            raise AccessDenied("Only a sales manager cancels a paid deal.")
        if deal.trade_in_credit_id:
            raise RuleViolation("This deal used a trade-in: cancel it with the accountant by hand.")
        reverse_purchase(source_type="sale_deal", source_id=deal.id)
        cancel_payable(external_key=f"commission-deal-{deal.id}")
    else:
        release_offers(source_type="sale_deal", source_id=deal.id)
    _undo_billing(deal, reason.strip())
    stock.let_go(deal.vehicle_id, hold_key(deal.id))
    deal.status, deal.cancelled_at, deal.cancel_reason = S.CANCELLED, timezone.now(), reason.strip()[:200]
    deal.save(update_fields=["status", "cancelled_at", "cancel_reason", "updated_at"])
    return deal


def reconcile() -> int:
    """Safety net next to the durable event: deals and reservations whose invoice is paid but were not moved on."""
    moved = 0
    waiting = list(Deal.objects.filter(status=S.AWAITING_PAYMENT).values_list("id", "invoice_id"))
    paid = get_invoices_by_ids(invoice_ids=[i for _, i in waiting if i])
    for deal_id, invoice_id in waiting:
        if invoice_id in paid and paid[invoice_id].status == "paid":
            with transaction.atomic():
                moved += invoice_paid(deal_id=deal_id, invoice_id=invoice_id)
    moved += reservations.reconcile()
    return moved
