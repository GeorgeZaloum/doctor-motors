"""Security deposits for rentals: invoiced and paid before the keys are handed over, returned after the car
comes back - minus what the check-in found (damage, fuel), which is kept and booked as income."""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from shared.exceptions import NotFound, RuleViolation
from shared.money import ZERO, money

from ..models import DepositStatus, InvoiceKind, InvoiceStatus, LineKind, SecurityDeposit
from . import ledger
from .invoices import Line, issue
from .refunds import refund_invoice


@transaction.atomic
def request(*, external_key: str, customer_user_id: int, branch_id: int, source_type: str, source_id: int,
            amount: Decimal) -> SecurityDeposit:
    invoice = issue(external_key=external_key, kind=InvoiceKind.SECURITY_DEPOSIT, customer_user_id=customer_user_id,
                    branch_id=branch_id, source_type=source_type, source_id=source_id,
                    lines=[Line(LineKind.DEPOSIT, "تأمين مسترد", "Refundable security deposit", amount)])
    return SecurityDeposit.objects.get_or_create(invoice=invoice, defaults={"amount": invoice.total})[0]


def _locked(source_type: str, source_id: int) -> SecurityDeposit:
    deposit = (SecurityDeposit.objects.select_for_update().select_related("invoice")
               .filter(invoice__source_type=source_type, invoice__source_id=source_id).first())
    if deposit is None:
        raise NotFound("Security deposit not found.")
    return deposit


def status(*, source_type: str, source_id: int) -> SecurityDeposit | None:
    deposit = (SecurityDeposit.objects.select_related("invoice")
               .filter(invoice__source_type=source_type, invoice__source_id=source_id).first())
    if deposit is not None and deposit.status == DepositStatus.AWAITING_PAYMENT \
            and deposit.invoice.status == InvoiceStatus.PAID:
        deposit.status = DepositStatus.HELD
        deposit.save(update_fields=["status", "updated_at"])
    return deposit


@transaction.atomic
def release(*, source_type: str, source_id: int, keep: Decimal, reason: str = "",
            by_user_id: int | None = None) -> SecurityDeposit:
    """Keep `keep` for what the check-in found and give the rest back. Safe to call once only."""
    deposit = _locked(source_type, source_id)
    if deposit.status == DepositStatus.RELEASED:
        return deposit
    if deposit.invoice.status != InvoiceStatus.PAID:
        raise RuleViolation("The deposit was never paid.")
    keep = money(keep)
    if keep < ZERO or keep > deposit.amount:
        raise RuleViolation("What is kept must be between zero and the deposit.")
    if keep > ZERO and not reason.strip():
        raise RuleViolation("Say why part of the deposit is kept.")
    back = deposit.amount - keep
    if back > ZERO:
        returned = refund_invoice(invoice_id=deposit.invoice_id, amount=back, by_user_id=by_user_id,
                                  reason="Security deposit returned")
        if returned != back:
            raise RuleViolation("The deposit could not be returned through the payment provider. Try again.")
    if keep > ZERO:
        ledger.book_kept_deposit(invoice=deposit.invoice, amount=keep, day=timezone.localdate())
    deposit.status, deposit.kept_amount, deposit.kept_reason = DepositStatus.RELEASED, keep, reason[:200]
    deposit.released_at = timezone.now()
    deposit.save(update_fields=["status", "kept_amount", "kept_reason", "released_at", "updated_at"])
    return deposit
