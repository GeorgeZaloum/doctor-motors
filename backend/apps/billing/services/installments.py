"""In-house installments: a down payment now, then equal monthly installments with flat interest.

Every installment is its own invoice from day one, so the customer sees the whole schedule, pays each one
like any invoice, and a late one turns overdue (and, after the grace days, gets a one-time late fee).
"""
import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from shared.context import RequestContext
from shared.exceptions import NotFound, RuleViolation
from shared.money import ZERO, money, percent_of

from ..models import Installment, InstallmentPlan, Invoice, InvoiceKind, InvoiceLine, InvoiceStatus, LineKind, PlanStatus
from . import access, ledger
from .invoices import Line, issue, locked, refresh_status, void


@dataclass(frozen=True)
class Schedule:
    financed: Decimal
    total_interest: Decimal
    monthly_amount: Decimal
    installments: tuple[tuple[date, Decimal, Decimal], ...]  # (due date, principal part, interest part)


def add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    return day.replace(year=year, month=month, day=min(day.day, calendar.monthrange(year, month)[1]))


def check_terms(*, price: Decimal, down_payment: Decimal, months: int, annual_rate_percent: Decimal) -> None:
    problems = {}
    if not 1 <= months <= settings.INSTALLMENT_MAX_MONTHS:
        problems["months"] = f"Between 1 and {settings.INSTALLMENT_MAX_MONTHS} months."
    if down_payment < percent_of(price, Decimal(settings.INSTALLMENT_MIN_DOWN_PERCENT)):
        problems["down_payment"] = f"At least {settings.INSTALLMENT_MIN_DOWN_PERCENT}% of the price."
    if down_payment >= price:
        problems["down_payment"] = "Less than the price (otherwise there is nothing to finance)."
    if not ZERO <= annual_rate_percent <= 50:
        problems["annual_rate_percent"] = "Between 0 and 50."
    if problems:
        raise RuleViolation("These installment terms are not allowed.", details=problems)


def schedule(*, price: Decimal, down_payment: Decimal, months: int, annual_rate_percent: Decimal,
             first_due_date: date) -> Schedule:
    """Flat interest on the financed amount; the last installment absorbs the rounding."""
    check_terms(price=price, down_payment=down_payment, months=months, annual_rate_percent=annual_rate_percent)
    financed = money(price - down_payment)
    interest = money(financed * annual_rate_percent / 100 * months / 12)
    principal_part = (financed / months).quantize(Decimal("0.01"), ROUND_DOWN)
    interest_part = (interest / months).quantize(Decimal("0.01"), ROUND_DOWN)
    rows = []
    for number in range(months):
        last = number == months - 1
        principal = financed - principal_part * (months - 1) if last else principal_part
        part = interest - interest_part * (months - 1) if last else interest_part
        rows.append((add_months(first_due_date, number), principal, part))
    return Schedule(financed=financed, total_interest=interest, monthly_amount=principal_part + interest_part,
                    installments=tuple(rows))


@transaction.atomic
def create_plan(*, external_key: str, customer_user_id: int, branch_id: int, source_type: str, source_id: int,
                price: Decimal, down_payment: Decimal, months: int, annual_rate_percent: Decimal,
                first_due_date: date | None = None, description_ar: str = "", description_en: str = "") -> InstallmentPlan:
    """Issues the down-payment invoice and one invoice per installment. Same key again: the same plan."""
    existing = InstallmentPlan.objects.filter(external_key=external_key).first()
    if existing is not None:
        return existing
    first_due_date = first_due_date or add_months(timezone.localdate(), 1)
    plan_rows = schedule(price=price, down_payment=down_payment, months=months,
                         annual_rate_percent=annual_rate_percent, first_due_date=first_due_date)
    common = {"customer_user_id": customer_user_id, "branch_id": branch_id, "source_type": source_type,
              "source_id": source_id}
    down = issue(external_key=f"{external_key}-down", kind=InvoiceKind.DOWN_PAYMENT, **common, lines=[
        Line(LineKind.VEHICLE, f"دفعة أولى {description_ar}".strip(), f"Down payment {description_en}".strip(),
             down_payment)])
    plan = InstallmentPlan.objects.create(
        external_key=external_key, **common, price=price, down_payment=down_payment, financed=plan_rows.financed,
        months=months, annual_rate_percent=annual_rate_percent, total_interest=plan_rows.total_interest,
        monthly_amount=plan_rows.monthly_amount, first_due_date=first_due_date, down_payment_invoice=down,
    )
    rows = []
    for number, (due, principal, interest) in enumerate(plan_rows.installments, start=1):
        lines = [Line(LineKind.INSTALLMENT, f"القسط {number} من {months}", f"Installment {number} of {months}", principal)]
        if interest > ZERO:
            lines.append(Line(LineKind.INTEREST, "فائدة التقسيط", "Installment interest", interest))
        invoice = issue(external_key=f"{external_key}-{number}", kind=InvoiceKind.INSTALLMENT, **common, lines=lines,
                        due_date=due)
        rows.append(Installment(plan=plan, number=number, due_date=due, amount=principal + interest, invoice=invoice))
    Installment.objects.bulk_create(rows)
    return plan


def installment_paid(*, invoice_id: int) -> None:
    """Called when an installment invoice is fully paid: close the plan after its last one."""
    installment = Installment.objects.select_related("plan").filter(invoice_id=invoice_id).first()
    if installment is None:
        return
    plan = installment.plan
    open_left = plan.installments.exclude(invoice__status__in=[InvoiceStatus.PAID, InvoiceStatus.VOID]).exists()
    if not open_left and plan.status == PlanStatus.ACTIVE:
        plan.status = PlanStatus.COMPLETED
        plan.save(update_fields=["status", "updated_at"])


@transaction.atomic
def cancel_plan(*, plan_id: int, reason: str) -> InstallmentPlan:
    """Void every unpaid installment (e.g. the car went back). Paid ones are kept for the refund decision."""
    plan = InstallmentPlan.objects.select_for_update().filter(pk=plan_id).first()
    if plan is None:
        raise NotFound("Installment plan not found.")
    for installment in plan.installments.select_related("invoice"):
        invoice = installment.invoice
        if invoice.amount_paid - invoice.amount_refunded == ZERO and invoice.status != InvoiceStatus.VOID:
            void(invoice_id=invoice.id, reason=reason)
    plan.status = PlanStatus.CANCELLED
    plan.save(update_fields=["status", "updated_at"])
    return plan


def apply_late_fees(*, today: date | None = None) -> int:
    """One late fee per installment, once it is overdue past the grace days."""
    today = today or timezone.localdate()
    cutoff = today - timedelta(days=settings.INSTALLMENT_GRACE_DAYS)
    due = Installment.objects.filter(late_fee_applied=False, due_date__lt=cutoff,
                                     invoice__status__in=[InvoiceStatus.OVERDUE, InvoiceStatus.ISSUED,
                                                          InvoiceStatus.PARTIALLY_PAID])
    applied = 0
    for installment_id in list(due.values_list("id", flat=True)):
        with transaction.atomic():
            installment = Installment.objects.select_for_update().get(pk=installment_id)
            invoice = locked(installment.invoice_id)
            fee = percent_of(installment.amount, Decimal(settings.INSTALLMENT_LATE_FEE_PERCENT))
            if installment.late_fee_applied or fee <= ZERO or invoice.balance == ZERO:
                continue
            InvoiceLine.objects.create(invoice=invoice, kind=LineKind.LATE_FEE, description_ar="غرامة تأخير",
                                       description_en="Late fee", unit_price=fee, amount=fee)
            invoice.total += fee
            refresh_status(invoice, today=today)
            invoice.save(update_fields=["total", "balance", "status", "updated_at"])
            ledger.post(day=today, memo=f"Late fee {invoice.number}", lines=[("1100", fee, ZERO), ("4200", ZERO, fee)],
                        source_type="late_fee", source_id=invoice.id, branch_id=invoice.branch_id)
            installment.late_fee_applied = True
            installment.save(update_fields=["late_fee_applied"])
            applied += 1
    return applied


def customer_plans(*, customer_user_id: int) -> QuerySet[InstallmentPlan]:
    return InstallmentPlan.objects.filter(customer_user_id=customer_user_id).prefetch_related("installments__invoice")


def preview(*, price: Decimal, down_payment: Decimal, months: int, annual_rate_percent: Decimal,
            first_due_date: date | None = None) -> Schedule:
    return schedule(price=price, down_payment=down_payment, months=months, annual_rate_percent=annual_rate_percent,
                    first_due_date=first_due_date or add_months(timezone.localdate(), 1))


def staff_plans(*, actor: RequestContext, status: str | None = None) -> QuerySet[InstallmentPlan]:
    visible = access.visible_invoices(actor, Invoice.objects.all())
    rows = InstallmentPlan.objects.filter(down_payment_invoice__in=visible).prefetch_related("installments__invoice")
    return rows.filter(status=status) if status else rows
