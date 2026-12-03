"""Installment reminders, a few days before each due date (the daily job)."""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.billing.public import get_installments_due_on

from .delivery import notify


def remind_installments() -> int:
    day = timezone.localdate() + timedelta(days=settings.INSTALLMENT_REMINDER_DAYS)
    reminded = 0
    for invoice in get_installments_due_on(day=day):
        reminded += notify(user_ids=[invoice.customer_user_id], kind="installment_reminder",
                           dedup=f"installment-{invoice.id}-{day}", values={
                               "balance": invoice.balance, "due_date": invoice.due_date.isoformat(),
                               "invoice_id": invoice.id})
    return reminded
