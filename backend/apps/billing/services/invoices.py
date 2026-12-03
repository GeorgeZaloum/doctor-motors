"""Invoices: issuing (idempotent per caller key), status, voiding, listing - the core of the archive."""
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.branches.public import get_branch
from apps.identity.public import get_user
from apps.messaging.public import publish_durable
from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import Conflict, NotFound, RuleViolation
from shared.money import ZERO, money

from ..models import Invoice, InvoiceKind, InvoiceLine, InvoiceStatus, LineKind, PaymentStatus
from ..domain_events import InvoiceIssued, InvoiceOverdue, InvoicePaid
from . import access, ledger
from .numbering import next_number

MAX_LINES = 50
MANUAL_LINE_KINDS = {LineKind.FEE, LineKind.OTHER, LineKind.DISCOUNT}


@dataclass(frozen=True)
class Line:
    kind: str
    description_ar: str
    description_en: str
    unit_price: Decimal
    quantity: Decimal = Decimal(1)


@transaction.atomic
def issue(*, external_key: str, kind: str, customer_user_id: int, branch_id: int, lines: list[Line],
          source_type: str = "", source_id: int | None = None, due_date: date | None = None, notes: str = "",
          created_by_user_id: int | None = None) -> Invoice:
    """Same key again returns the same invoice (a retried request never bills twice)."""
    existing = Invoice.objects.filter(external_key=external_key).first()
    if existing is not None:
        if existing.customer_user_id != customer_user_id or existing.kind != kind:
            raise Conflict("This invoice key is already used for something else.")
        return existing
    if not lines or len(lines) > MAX_LINES:
        raise RuleViolation(f"An invoice has 1 to {MAX_LINES} lines.")
    amounts = [money(line.unit_price * line.quantity) for line in lines]
    total = money(sum(amounts, ZERO))
    if total <= ZERO:
        raise RuleViolation("An invoice must be for more than zero.")
    today = timezone.localdate()
    invoice = Invoice.objects.create(
        number=next_number("INV"), external_key=external_key, kind=kind, customer_user_id=customer_user_id,
        branch_id=branch_id, source_type=source_type, source_id=source_id, currency=settings.CURRENCY,
        issue_date=today, due_date=due_date or today + timedelta(days=settings.INVOICE_DUE_DAYS), total=total,
        balance=total, notes=notes[:300], created_by_user_id=created_by_user_id,
    )
    InvoiceLine.objects.bulk_create([
        InvoiceLine(invoice=invoice, kind=line.kind, description_ar=line.description_ar[:200],
                    description_en=line.description_en[:200], quantity=line.quantity, unit_price=line.unit_price,
                    amount=amount) for line, amount in zip(lines, amounts, strict=True)
    ])
    ledger.book_invoice(invoice)
    publish(InvoiceIssued(invoice_id=invoice.id, number=invoice.number, kind=invoice.kind,
                          customer_user_id=invoice.customer_user_id, total=invoice.total, due_date=invoice.due_date))
    return invoice


def get_many(*, invoice_ids) -> list[Invoice]:
    return list(Invoice.objects.filter(pk__in=set(invoice_ids)))


def installments_due_on(*, day: date) -> list[Invoice]:
    return list(Invoice.objects.filter(kind=InvoiceKind.INSTALLMENT, due_date=day,
                                       status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]))


def locked(invoice_id: int) -> Invoice:
    invoice = Invoice.objects.select_for_update().filter(pk=invoice_id).first()
    if invoice is None:
        raise NotFound("Invoice not found.")
    return invoice


def refresh_status(invoice: Invoice, *, today: date | None = None) -> str:
    """Recompute the balance and status from the amounts (call with the row locked)."""
    today = today or timezone.localdate()
    net_paid = invoice.amount_paid - invoice.amount_refunded
    invoice.balance = max(invoice.total - net_paid, ZERO)
    if invoice.voided_at:
        invoice.status = InvoiceStatus.VOID
    elif invoice.total == ZERO and invoice.amount_refunded > ZERO:
        invoice.status = InvoiceStatus.REFUNDED
    elif invoice.balance == ZERO:
        invoice.status = InvoiceStatus.PAID
    elif invoice.due_date < today:
        invoice.status = InvoiceStatus.OVERDUE
    elif net_paid > ZERO:
        invoice.status = InvoiceStatus.PARTIALLY_PAID
    else:
        invoice.status = InvoiceStatus.ISSUED
    return invoice.status


def mark_paid_if_settled(invoice: Invoice) -> None:
    """Announce a fully paid invoice once (durably), in the transaction that paid it."""
    if invoice.status == InvoiceStatus.PAID and invoice.paid_at is None:
        invoice.paid_at = timezone.now()
        invoice.save(update_fields=["paid_at", "updated_at"])
        publish_durable(event=InvoicePaid(
            invoice_id=invoice.id, kind=invoice.kind, source_type=invoice.source_type, source_id=invoice.source_id,
            customer_user_id=invoice.customer_user_id, branch_id=invoice.branch_id, total=invoice.total,
            paid_at=invoice.paid_at,
        ))


@transaction.atomic
def void(*, invoice_id: int, reason: str, actor: RequestContext | None = None) -> Invoice:
    """Only an invoice nobody has paid anything on (refund first otherwise)."""
    invoice = locked(invoice_id)
    if actor is not None and not access.visible_invoices(actor, Invoice.objects.filter(pk=invoice.pk)).exists():
        raise NotFound("Invoice not found.")
    if invoice.status == InvoiceStatus.VOID:
        return invoice
    if invoice.amount_paid - invoice.amount_refunded > ZERO:
        raise RuleViolation("Money was paid on this invoice: refund it first.")
    if invoice.payments.filter(status=PaymentStatus.PENDING).exists():
        raise Conflict("A payment on this invoice is still in progress.")
    invoice.voided_at, invoice.void_reason = timezone.now(), reason[:200]
    refresh_status(invoice)
    invoice.save(update_fields=["voided_at", "void_reason", "status", "balance", "updated_at"])
    ledger.book_void(invoice, timezone.localdate())
    return invoice


def get_for_customer(*, customer_user_id: int, invoice_id: int) -> Invoice:
    invoice = (Invoice.objects.prefetch_related("lines", "payments__refunds")
               .filter(pk=invoice_id, customer_user_id=customer_user_id).first())
    if invoice is None:
        raise NotFound("Invoice not found.")
    return invoice


def get_for_staff(*, actor: RequestContext, invoice_id: int) -> Invoice:
    rows = access.visible_invoices(actor, Invoice.objects.prefetch_related("lines", "payments__refunds"))
    invoice = rows.filter(pk=invoice_id).first()
    if invoice is None:
        raise NotFound("Invoice not found.")
    return invoice


# A bill the customer can still pay (shown under "due" in the account).
OPEN_STATUSES = (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE)


def customer_invoices(*, customer_user_id: int, status: str | None = None, source_type: str | None = None,
                      ids: list[int] | None = None, open: bool = False) -> QuerySet[Invoice]:
    """Only the customer's own bills: an id that belongs to someone else is simply not in the answer."""
    rows = Invoice.objects.filter(customer_user_id=customer_user_id).prefetch_related("lines")
    if status:
        rows = rows.filter(status=status)
    if source_type:
        rows = rows.filter(source_type=source_type)
    if ids is not None:
        rows = rows.filter(pk__in=ids)
    if open:
        rows = rows.filter(status__in=OPEN_STATUSES, balance__gt=0).order_by("due_date", "id")
    return rows


def staff_invoices(*, actor: RequestContext, status: str | None = None, kind: str | None = None,
                   customer_user_id: int | None = None, branch_id: int | None = None, source_type: str | None = None,
                   source_id: int | None = None, since: date | None = None, until: date | None = None,
                   search: str | None = None) -> QuerySet[Invoice]:
    rows = access.visible_invoices(actor, Invoice.objects.all())
    for name, value in (("status", status), ("kind", kind), ("customer_user_id", customer_user_id),
                        ("branch_id", branch_id), ("source_type", source_type), ("source_id", source_id)):
        if value not in (None, ""):
            rows = rows.filter(**{name: value})
    if since:
        rows = rows.filter(issue_date__gte=since)
    if until:
        rows = rows.filter(issue_date__lte=until)
    if search:
        rows = rows.filter(Q(number__icontains=search.strip()))
    return rows


@transaction.atomic
def issue_manual(*, actor: RequestContext, customer_user_id: int, branch_id: int, lines: list[dict],
                 due_date: date | None = None, notes: str = "") -> Invoice:
    """An accountant's one-off invoice (kind OTHER), e.g. a registration service."""
    if not access.may_handle_money(actor) or (actor.branch_id is not None and actor.branch_id != branch_id):
        raise NotFound("Branch not found.")
    if any(line["kind"] not in MANUAL_LINE_KINDS for line in lines):
        raise RuleViolation("A manual invoice holds fees, other items and discounts only.")
    get_user(user_id=customer_user_id)
    get_branch(branch_id=branch_id)
    key = f"manual-{uuid.uuid4().hex}"
    return issue(external_key=key, kind=InvoiceKind.OTHER, customer_user_id=customer_user_id, branch_id=branch_id,
                 lines=[Line(**line) for line in lines], due_date=due_date, notes=notes,
                 created_by_user_id=actor.user_id)


def mark_overdue(*, today: date | None = None) -> int:
    today = today or timezone.localdate()
    changed = 0
    late = Invoice.objects.filter(status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID], due_date__lt=today)
    for invoice_id in list(late.values_list("id", flat=True)):
        with transaction.atomic():
            invoice = locked(invoice_id)
            before = invoice.status
            if refresh_status(invoice, today=today) != before:
                invoice.save(update_fields=["status", "balance", "updated_at"])
                changed += 1
                if invoice.status == InvoiceStatus.OVERDUE:
                    publish(InvoiceOverdue(invoice_id=invoice.id, number=invoice.number, kind=invoice.kind,
                                           customer_user_id=invoice.customer_user_id, balance=invoice.balance,
                                           due_date=invoice.due_date))
    return changed
