"""Billing owns every money record. Nothing here is ever deleted: a cancelled invoice is voided, a returned
payment is a refund, a mistake is corrected by a new entry. That is the company's payment archive."""
from django.db import models

from shared.models import TimeStampedModel


class NumberSequence(models.Model):
    """Gap-free yearly numbering for invoices and receipts (row-locked while a number is taken)."""

    name = models.CharField(max_length=20)
    year = models.PositiveSmallIntegerField()
    last = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["name", "year"], name="billing_unique_sequence")]


class InvoiceKind(models.TextChoices):
    SALE = "sale"  # a car sold
    RESERVATION_DEPOSIT = "reservation_deposit"  # holds a car for a customer
    DOWN_PAYMENT = "down_payment"  # first part of an installment purchase
    INSTALLMENT = "installment"
    RENTAL = "rental"
    SECURITY_DEPOSIT = "security_deposit"  # held during a rental, returned after the check-in
    RENTAL_CHARGES = "rental_charges"  # damage, fuel, late return, extra km
    OTHER = "other"


class InvoiceStatus(models.TextChoices):
    ISSUED = "issued"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    OVERDUE = "overdue"
    VOID = "void"
    REFUNDED = "refunded"


class Invoice(TimeStampedModel):
    number = models.CharField(max_length=24, unique=True)
    external_key = models.CharField(max_length=80, unique=True)  # the caller's idempotency key
    kind = models.CharField(max_length=20, choices=InvoiceKind.choices)
    status = models.CharField(max_length=16, choices=InvoiceStatus.choices, default=InvoiceStatus.ISSUED,
                              db_index=True)
    customer_user_id = models.BigIntegerField(db_index=True)  # owned by identity
    branch_id = models.BigIntegerField(db_index=True)  # owned by branches
    source_type = models.CharField(max_length=20, blank=True)  # e.g. sale_deal, rental_booking
    source_id = models.BigIntegerField(null=True, blank=True)
    currency = models.CharField(max_length=3)
    issue_date = models.DateField()
    due_date = models.DateField()
    total = models.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_refunded = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    balance = models.DecimalField(max_digits=12, decimal_places=2)
    notes = models.CharField(max_length=300, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=200, blank=True)
    created_by_user_id = models.BigIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-issue_date", "-id"]
        indexes = [models.Index(fields=["source_type", "source_id"], name="billing_invoice_source_idx")]
        constraints = [
            models.CheckConstraint(condition=models.Q(balance__gte=0), name="billing_balance_not_negative"),
            models.CheckConstraint(condition=models.Q(amount_paid__gte=0), name="billing_paid_not_negative"),
        ]


class LineKind(models.TextChoices):
    VEHICLE = "vehicle"
    DISCOUNT = "discount"
    TRADE_IN_CREDIT = "trade_in_credit"
    DEPOSIT_CREDIT = "deposit_credit"  # a reservation deposit already paid, deducted from the sale
    RENTAL_DAYS = "rental_days"
    EXTRA = "extra"  # GPS, child seat, driver ...
    INSURANCE = "insurance"
    FEE = "fee"  # one-way return, delivery, registration
    DAMAGE = "damage"
    FUEL = "fuel"
    LATE_RETURN = "late_return"
    EXTRA_KM = "extra_km"
    DEPOSIT = "deposit"
    INSTALLMENT = "installment"
    INTEREST = "interest"
    LATE_FEE = "late_fee"
    CREDIT_NOTE = "credit_note"  # money given back after payment (a refund)
    OTHER = "other"


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    kind = models.CharField(max_length=16, choices=LineKind.choices)
    description_ar = models.CharField(max_length=200)
    description_en = models.CharField(max_length=200)
    quantity = models.DecimalField(max_digits=8, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=12, decimal_places=2)  # negative for discounts and credits

    class Meta:
        ordering = ["id"]


class PaymentMethod(models.TextChoices):
    ONLINE_CARD = "online_card"  # Stripe hosted checkout
    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"
    POS_CARD = "pos_card"  # card machine at the branch
    CHEQUE = "cheque"


class PaymentStatus(models.TextChoices):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class Payment(TimeStampedModel):
    """One attempt to pay an invoice - kept whether it succeeded or not."""

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    customer_user_id = models.BigIntegerField(db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=14, choices=PaymentMethod.choices)
    status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    receipt_number = models.CharField(max_length=24, blank=True)
    reference = models.CharField(max_length=128, blank=True)  # bank ref, cheque no., provider payment id
    checkout_session_id = models.CharField(max_length=255, blank=True, db_index=True)
    checkout_url = models.URLField(max_length=1000, blank=True)
    checkout_expires_at = models.DateTimeField(null=True, blank=True)
    received_by_user_id = models.BigIntegerField(null=True, blank=True)
    branch_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    succeeded_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    amount_refunded = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            # one undecided online attempt per invoice at a time
            models.UniqueConstraint(fields=["invoice"], condition=models.Q(status="pending"),
                                    name="billing_one_pending_payment"),
        ]


class RefundStatus(models.TextChoices):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class Refund(TimeStampedModel):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=RefundStatus.choices)
    reference = models.CharField(max_length=128, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    refunded_by_user_id = models.BigIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class PlanStatus(models.TextChoices):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class InstallmentPlan(TimeStampedModel):
    """In-house financing: a down payment, then equal monthly installments (flat interest)."""

    external_key = models.CharField(max_length=80, unique=True)
    customer_user_id = models.BigIntegerField(db_index=True)
    branch_id = models.BigIntegerField(db_index=True)
    source_type = models.CharField(max_length=20)
    source_id = models.BigIntegerField()
    price = models.DecimalField(max_digits=12, decimal_places=2)
    down_payment = models.DecimalField(max_digits=12, decimal_places=2)
    financed = models.DecimalField(max_digits=12, decimal_places=2)
    months = models.PositiveSmallIntegerField()
    annual_rate_percent = models.DecimalField(max_digits=5, decimal_places=2)
    total_interest = models.DecimalField(max_digits=12, decimal_places=2)
    monthly_amount = models.DecimalField(max_digits=12, decimal_places=2)
    first_due_date = models.DateField()
    status = models.CharField(max_length=10, choices=PlanStatus.choices, default=PlanStatus.ACTIVE)
    down_payment_invoice = models.OneToOneField(Invoice, on_delete=models.PROTECT, related_name="+")


class Installment(models.Model):
    plan = models.ForeignKey(InstallmentPlan, on_delete=models.CASCADE, related_name="installments")
    number = models.PositiveSmallIntegerField()
    due_date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    invoice = models.OneToOneField(Invoice, on_delete=models.PROTECT, related_name="installment")
    late_fee_applied = models.BooleanField(default=False)

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["plan", "number"], name="billing_unique_installment")]


class DepositStatus(models.TextChoices):
    AWAITING_PAYMENT = "awaiting_payment"
    HELD = "held"
    RELEASED = "released"  # returned in full or in part after the deductions


class SecurityDeposit(TimeStampedModel):
    """Money held during a rental. On return: deductions are kept, the rest goes back to the customer."""

    invoice = models.OneToOneField(Invoice, on_delete=models.PROTECT, related_name="security_deposit")
    status = models.CharField(max_length=18, choices=DepositStatus.choices, default=DepositStatus.AWAITING_PAYMENT)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    kept_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    kept_reason = models.CharField(max_length=200, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)


class PayableKind(models.TextChoices):
    VEHICLE_PURCHASE = "vehicle_purchase"  # the company bought a car from a person
    COMMISSION = "commission"  # owed to a sales agent


class PayableStatus(models.TextChoices):
    OPEN = "open"
    PAID = "paid"
    CANCELLED = "cancelled"


class Payable(TimeStampedModel):
    """Money the company owes someone."""

    external_key = models.CharField(max_length=80, unique=True)
    kind = models.CharField(max_length=18, choices=PayableKind.choices)
    payee_user_id = models.BigIntegerField(db_index=True)
    branch_id = models.BigIntegerField(db_index=True)
    source_type = models.CharField(max_length=20)
    source_id = models.BigIntegerField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=10, choices=PayableStatus.choices, default=PayableStatus.OPEN)
    method = models.CharField(max_length=14, choices=PaymentMethod.choices, blank=True)
    reference = models.CharField(max_length=128, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by_user_id = models.BigIntegerField(null=True, blank=True)
    description = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class AccountType(models.TextChoices):
    ASSET = "asset"
    LIABILITY = "liability"
    INCOME = "income"
    EXPENSE = "expense"
    EQUITY = "equity"


class LedgerAccount(models.Model):
    code = models.CharField(max_length=8, unique=True)
    name_ar = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    type = models.CharField(max_length=10, choices=AccountType.choices)

    class Meta:
        ordering = ["code"]


class JournalEntry(models.Model):
    """One balanced booking (debits = credits, checked in the service)."""

    date = models.DateField(db_index=True)
    memo = models.CharField(max_length=200)
    source_type = models.CharField(max_length=20, blank=True)
    source_id = models.BigIntegerField(null=True, blank=True)
    branch_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [models.Index(fields=["source_type", "source_id"], name="billing_journal_source_idx")]


class JournalLine(models.Model):
    entry = models.ForeignKey(JournalEntry, on_delete=models.CASCADE, related_name="lines")
    account = models.ForeignKey(LedgerAccount, on_delete=models.PROTECT, related_name="lines")
    debit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ["id"]
