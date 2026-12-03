"""Double-entry bookkeeping. Every money event posts one balanced journal entry; nothing is edited later.

Simplified on purpose: revenue is recognised when it is invoiced, deposits and advances are liabilities
until they are used or returned, refunds go to a contra-income account.
"""
from collections.abc import Iterable
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum

from shared.exceptions import RuleViolation
from shared.money import ZERO

from ..models import AccountType, Invoice, InvoiceKind, JournalEntry, JournalLine, LedgerAccount, LineKind

CHART = [
    ("1000", "الصندوق", "Cash", AccountType.ASSET),
    ("1010", "البنك", "Bank", AccountType.ASSET),
    ("1020", "مقاصة البطاقات", "Card clearing", AccountType.ASSET),
    ("1100", "ذمم العملاء", "Accounts receivable", AccountType.ASSET),
    ("1200", "مخزون السيارات", "Vehicle inventory", AccountType.ASSET),
    ("2000", "تأمينات العملاء", "Customer security deposits", AccountType.LIABILITY),
    ("2010", "دفعات مقدمة من العملاء", "Customer advances", AccountType.LIABILITY),
    ("2100", "ذمم دائنة", "Accounts payable", AccountType.LIABILITY),
    ("4000", "إيرادات بيع السيارات", "Vehicle sales", AccountType.INCOME),
    ("4100", "إيرادات الإيجار", "Rental income", AccountType.INCOME),
    ("4200", "رسوم وغرامات", "Fees and charges", AccountType.INCOME),
    ("4300", "إيراد فوائد التقسيط", "Installment interest", AccountType.INCOME),
    ("4900", "إيرادات أخرى", "Other income", AccountType.INCOME),
    ("4950", "مردودات ومبالغ مستردة", "Refunds and returns", AccountType.INCOME),
    ("5100", "عمولات المبيعات", "Sales commissions", AccountType.EXPENSE),
]
CASH_ACCOUNT = {"cash": "1000", "bank_transfer": "1010", "cheque": "1010", "online_card": "1020", "pos_card": "1020"}
DEPOSIT_ACCOUNT = {InvoiceKind.SECURITY_DEPOSIT: "2000", InvoiceKind.RESERVATION_DEPOSIT: "2010"}
LINE_ACCOUNT = {
    LineKind.VEHICLE: "4000", LineKind.DISCOUNT: "4000", LineKind.TRADE_IN_CREDIT: "1200",
    LineKind.DEPOSIT_CREDIT: "2010", LineKind.RENTAL_DAYS: "4100", LineKind.EXTRA: "4100",
    LineKind.INSURANCE: "4100", LineKind.FEE: "4200", LineKind.DAMAGE: "4200", LineKind.FUEL: "4200",
    LineKind.LATE_RETURN: "4200", LineKind.EXTRA_KM: "4200", LineKind.LATE_FEE: "4200",
    LineKind.INSTALLMENT: "4000", LineKind.INTEREST: "4300", LineKind.CREDIT_NOTE: "4950", LineKind.OTHER: "4900",
}


def ensure_chart() -> dict[str, LedgerAccount]:
    """Create the accounts of CHART that are missing - two queries, whatever the chart's size."""
    known = set(LedgerAccount.objects.values_list("code", flat=True))
    missing = [LedgerAccount(code=code, name_ar=name_ar, name_en=name_en, type=kind)
               for code, name_ar, name_en, kind in CHART if code not in known]
    if missing:
        LedgerAccount.objects.bulk_create(missing, ignore_conflicts=True)
    return {account.code: account for account in LedgerAccount.objects.all()}


@transaction.atomic
def post(*, day: date, memo: str, lines: Iterable[tuple[str, Decimal, Decimal]], source_type: str = "",
         source_id: int | None = None, branch_id: int | None = None) -> JournalEntry:
    """`lines`: (account code, debit, credit). Raises RuleViolation unless debits equal credits."""
    rows = [(code, Decimal(dr), Decimal(cr)) for code, dr, cr in lines if dr or cr]
    if not rows or sum(r[1] for r in rows) != sum(r[2] for r in rows):
        raise RuleViolation("A journal entry must balance.")
    accounts = ensure_chart()
    entry = JournalEntry.objects.create(date=day, memo=memo[:200], source_type=source_type, source_id=source_id,
                                        branch_id=branch_id)
    JournalLine.objects.bulk_create([JournalLine(entry=entry, account=accounts[code], debit=dr, credit=cr)
                                     for code, dr, cr in rows])
    return entry


def _signed(code: str, amount: Decimal) -> tuple[str, Decimal, Decimal]:
    """A credit for a positive amount, a debit for a negative one."""
    return (code, -amount, ZERO) if amount < 0 else (code, ZERO, amount)


def book_invoice(invoice: Invoice) -> None:
    lines = [("1100", invoice.total, ZERO)]
    for line in invoice.lines.all():
        code = DEPOSIT_ACCOUNT.get(invoice.kind) if line.kind == LineKind.DEPOSIT else LINE_ACCOUNT[line.kind]
        lines.append(_signed(code or "4900", line.amount))
    post(day=invoice.issue_date, memo=f"Invoice {invoice.number}", lines=lines, source_type="invoice",
         source_id=invoice.id, branch_id=invoice.branch_id)


def book_payment(*, invoice: Invoice, amount: Decimal, method: str, day: date, payment_id: int) -> None:
    post(day=day, memo=f"Payment on {invoice.number}", lines=[(CASH_ACCOUNT[method], amount, ZERO),
                                                              ("1100", ZERO, amount)],
         source_type="payment", source_id=payment_id, branch_id=invoice.branch_id)


def book_refund(*, invoice: Invoice, amount: Decimal, method: str, day: date, refund_id: int) -> None:
    debit = DEPOSIT_ACCOUNT.get(invoice.kind, "4950")
    post(day=day, memo=f"Refund on {invoice.number}", lines=[(debit, amount, ZERO), (CASH_ACCOUNT[method], ZERO, amount)],
         source_type="refund", source_id=refund_id, branch_id=invoice.branch_id)


def book_kept_deposit(*, invoice: Invoice, amount: Decimal, day: date) -> None:
    post(day=day, memo=f"Kept from deposit {invoice.number}", lines=[("2000", amount, ZERO), ("4200", ZERO, amount)],
         source_type="invoice", source_id=invoice.id, branch_id=invoice.branch_id)


def book_void(invoice: Invoice, day: date) -> None:
    """Reverse the invoice's own entry."""
    entry = JournalEntry.objects.filter(source_type="invoice", source_id=invoice.id).order_by("id").first()
    if entry is None:
        return
    post(day=day, memo=f"Void {invoice.number}", lines=[(l.account.code, l.credit, l.debit) for l in entry.lines.all()],
         source_type="invoice_void", source_id=invoice.id, branch_id=invoice.branch_id)


def book_payable(*, kind: str, amount: Decimal, day: date, payable_id: int, branch_id: int) -> None:
    debit = "1200" if kind == "vehicle_purchase" else "5100"
    post(day=day, memo=f"Payable {payable_id}", lines=[(debit, amount, ZERO), ("2100", ZERO, amount)],
         source_type="payable", source_id=payable_id, branch_id=branch_id)


def book_payable_paid(*, amount: Decimal, method: str, day: date, payable_id: int, branch_id: int) -> None:
    post(day=day, memo=f"Paid payable {payable_id}", lines=[("2100", amount, ZERO), (CASH_ACCOUNT[method], ZERO, amount)],
         source_type="payable_paid", source_id=payable_id, branch_id=branch_id)


def trial_balance(*, until: date | None = None, branch_id: int | None = None) -> list[dict]:
    ensure_chart()
    lines = Q()
    if until is not None:
        lines &= Q(lines__entry__date__lte=until)
    if branch_id is not None:
        lines &= Q(lines__entry__branch_id=branch_id)
    totals = LedgerAccount.objects.annotate(debit=Sum("lines__debit", filter=lines),
                                            credit=Sum("lines__credit", filter=lines))
    return [{"code": a.code, "name_ar": a.name_ar, "name_en": a.name_en, "type": a.type,
             "debit": a.debit or ZERO, "credit": a.credit or ZERO,
             "balance": (a.debit or ZERO) - (a.credit or ZERO)} for a in totals]


def journal(*, since: date | None = None, until: date | None = None, branch_id: int | None = None):
    rows = JournalEntry.objects.prefetch_related("lines__account")
    if since:
        rows = rows.filter(date__gte=since)
    if until:
        rows = rows.filter(date__lte=until)
    if branch_id is not None:
        rows = rows.filter(branch_id=branch_id)
    return rows
