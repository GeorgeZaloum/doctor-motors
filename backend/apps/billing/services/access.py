"""Which invoices a staff member may see and handle. Out of reach answers 404, never 403."""
from django.db.models import QuerySet

from shared.context import RequestContext
from shared.roles import Role

from ..models import Invoice, InvoiceKind

SALE_KINDS = {InvoiceKind.SALE, InvoiceKind.RESERVATION_DEPOSIT, InvoiceKind.DOWN_PAYMENT, InvoiceKind.INSTALLMENT}
RENTAL_KINDS = {InvoiceKind.RENTAL, InvoiceKind.SECURITY_DEPOSIT, InvoiceKind.RENTAL_CHARGES}
SEES = {
    Role.SYSTEM_ADMIN: set(InvoiceKind),
    Role.ACCOUNTANT: set(InvoiceKind),
    Role.SALES_MANAGER: SALE_KINDS,
    Role.RENTAL_MANAGER: RENTAL_KINDS,
}
HANDLES_MONEY = {Role.ACCOUNTANT, Role.SYSTEM_ADMIN}


def visible_invoices(actor: RequestContext, rows: QuerySet[Invoice]) -> QuerySet[Invoice]:
    rows = rows.filter(kind__in=SEES.get(actor.role, set()))
    return rows if actor.branch_id is None else rows.filter(branch_id=actor.branch_id)


def may_handle_money(actor: RequestContext) -> bool:
    return actor.role in HANDLES_MONEY
