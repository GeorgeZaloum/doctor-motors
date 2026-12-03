"""Money figures for the dashboards."""
from datetime import date

from django.db.models import Count, Sum
from django.utils import timezone

from shared.money import ZERO

from ..models import Invoice, InvoiceStatus, Payment, PaymentStatus, Refund, RefundStatus


def revenue(*, since: date, until: date, branch_id: int | None = None) -> dict:
    invoices = Invoice.objects.filter(issue_date__gte=since, issue_date__lte=until).exclude(status=InvoiceStatus.VOID)
    payments = Payment.objects.filter(status=PaymentStatus.SUCCEEDED, succeeded_at__date__gte=since,
                                      succeeded_at__date__lte=until)
    refunds = Refund.objects.filter(status=RefundStatus.SUCCEEDED, created_at__date__gte=since,
                                    created_at__date__lte=until)
    open_rows = Invoice.objects.filter(status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID,
                                                   InvoiceStatus.OVERDUE])
    if branch_id is not None:
        invoices, payments = invoices.filter(branch_id=branch_id), payments.filter(branch_id=branch_id)
        refunds, open_rows = refunds.filter(payment__branch_id=branch_id), open_rows.filter(branch_id=branch_id)
    by_kind = {row["kind"]: row["total"] for row in invoices.values("kind").annotate(total=Sum("total"))}
    by_method = {row["method"]: row["total"] for row in payments.values("method").annotate(total=Sum("amount"))}
    overdue = open_rows.filter(due_date__lt=timezone.localdate()).aggregate(n=Count("id"), owed=Sum("balance"))
    return {
        "invoiced": sum(by_kind.values(), ZERO), "invoiced_by_kind": by_kind,
        "collected": sum(by_method.values(), ZERO), "collected_by_method": by_method,
        "refunded": refunds.aggregate(total=Sum("amount"))["total"] or ZERO,
        "receivable": open_rows.aggregate(total=Sum("balance"))["total"] or ZERO,
        "overdue_count": overdue["n"] or 0, "overdue_amount": overdue["owed"] or ZERO,
    }
