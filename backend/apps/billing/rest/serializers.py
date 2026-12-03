from decimal import Decimal

from rest_framework import serializers

from ..models import (
    Installment,
    InstallmentPlan,
    Invoice,
    InvoiceKind,
    InvoiceLine,
    InvoiceStatus,
    LineKind,
    Payable,
    PayableKind,
    PayableStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Refund,
)

AMOUNT = {"max_digits": 12, "decimal_places": 2}
CENT = Decimal("0.01")


class LineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["kind", "description_ar", "description_en", "quantity", "unit_price", "amount"]


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = ["id", "amount", "reason", "status", "reference", "failure_reason", "created_at"]


class PaymentSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)
    refunds = RefundSerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "invoice_id", "invoice_number", "amount", "method", "status", "receipt_number", "reference",
                  "checkout_url", "branch_id", "succeeded_at", "failure_reason", "amount_refunded", "created_at",
                  "refunds"]


class InvoiceSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Invoice
        fields = ["id", "number", "kind", "status", "customer_user_id", "branch_id", "source_type", "source_id",
                  "currency", "issue_date", "due_date", "total", "amount_paid", "amount_refunded", "balance", "paid_at"]


class InvoiceDetailSerializer(InvoiceSummarySerializer):
    lines = LineSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)

    class Meta(InvoiceSummarySerializer.Meta):
        fields = [*InvoiceSummarySerializer.Meta.fields, "notes", "void_reason", "voided_at", "lines", "payments"]


class InvoiceFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=InvoiceStatus.choices, required=False)
    kind = serializers.ChoiceField(choices=InvoiceKind.choices, required=False)
    customer_user_id = serializers.IntegerField(min_value=1, required=False)
    branch_id = serializers.IntegerField(min_value=1, required=False)
    source_type = serializers.CharField(max_length=20, required=False)
    source_id = serializers.IntegerField(min_value=1, required=False)
    since = serializers.DateField(required=False)
    until = serializers.DateField(required=False)
    search = serializers.CharField(max_length=30, required=False)


class MyInvoiceFilterSerializer(serializers.Serializer):
    """The customer's own archive: by status, by what the bill is for, or exactly the bills a page needs (`ids`)."""

    status = serializers.ChoiceField(choices=InvoiceStatus.choices, required=False)
    source_type = serializers.CharField(max_length=20, required=False)
    open = serializers.BooleanField(required=False, help_text="Only bills with something left to pay, soonest due first.")
    ids = serializers.CharField(max_length=1200, required=False, help_text="Comma-separated invoice ids, at most 100.")

    def validate_ids(self, value: str) -> list[int]:
        parts = [part.strip() for part in value.split(",") if part.strip()]
        if len(parts) > 100 or not all(part.isdigit() for part in parts):
            raise serializers.ValidationError("Up to 100 invoice ids, separated by commas.")
        return [int(part) for part in parts]


class ManualLineSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=LineKind.choices)
    description_ar = serializers.CharField(max_length=200)
    description_en = serializers.CharField(max_length=200)
    unit_price = serializers.DecimalField(**AMOUNT)
    quantity = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=CENT, required=False, default=1)


class ManualInvoiceSerializer(serializers.Serializer):
    customer_user_id = serializers.IntegerField(min_value=1)
    branch_id = serializers.IntegerField(min_value=1)
    lines = ManualLineSerializer(many=True, max_length=50)
    due_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class VoidSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200)


class BranchPaymentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**AMOUNT, min_value=CENT)
    method = serializers.ChoiceField(choices=PaymentMethod.choices)
    reference = serializers.CharField(max_length=128, required=False, allow_blank=True, default="")


class RefundRequestSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**AMOUNT, min_value=CENT)
    reason = serializers.CharField(max_length=200)


class PaymentFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=PaymentStatus.choices, required=False)
    method = serializers.ChoiceField(choices=PaymentMethod.choices, required=False)
    since = serializers.DateField(required=False)
    until = serializers.DateField(required=False)


class CheckoutRequestSerializer(serializers.Serializer):
    return_path = serializers.CharField(max_length=300)
    amount = serializers.DecimalField(**AMOUNT, min_value=CENT, required=False, allow_null=True)


class InstallmentSerializer(serializers.ModelSerializer):
    invoice = InvoiceSummarySerializer(read_only=True)

    class Meta:
        model = Installment
        fields = ["number", "due_date", "amount", "late_fee_applied", "invoice"]


class PlanSerializer(serializers.ModelSerializer):
    installments = InstallmentSerializer(many=True, read_only=True)

    class Meta:
        model = InstallmentPlan
        fields = ["id", "customer_user_id", "branch_id", "source_type", "source_id", "price", "down_payment",
                  "financed", "months", "annual_rate_percent", "total_interest", "monthly_amount", "first_due_date",
                  "status", "down_payment_invoice_id", "installments", "created_at"]


class PlanPreviewRequestSerializer(serializers.Serializer):
    price = serializers.DecimalField(**AMOUNT, min_value=1)
    down_payment = serializers.DecimalField(**AMOUNT, min_value=0)
    months = serializers.IntegerField(min_value=1, max_value=120)
    annual_rate_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=50)
    first_due_date = serializers.DateField(required=False)


class ScheduleRowSerializer(serializers.Serializer):
    due_date = serializers.DateField()
    principal = serializers.DecimalField(**AMOUNT)
    interest = serializers.DecimalField(**AMOUNT)


class SchedulePreviewSerializer(serializers.Serializer):
    financed = serializers.DecimalField(**AMOUNT)
    total_interest = serializers.DecimalField(**AMOUNT)
    monthly_amount = serializers.DecimalField(**AMOUNT)
    installments = ScheduleRowSerializer(many=True)


class PayableSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payable
        fields = ["id", "kind", "payee_user_id", "branch_id", "source_type", "source_id", "amount", "currency",
                  "status", "method", "reference", "paid_at", "description", "created_at"]


class PayableFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=PayableStatus.choices, required=False)
    kind = serializers.ChoiceField(choices=PayableKind.choices, required=False)


class PayoutSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=PaymentMethod.choices)
    reference = serializers.CharField(max_length=128, required=False, allow_blank=True, default="")


class TrialBalanceRowSerializer(serializers.Serializer):
    code = serializers.CharField()
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    type = serializers.CharField()
    debit = serializers.DecimalField(**AMOUNT)
    credit = serializers.DecimalField(**AMOUNT)
    balance = serializers.DecimalField(**AMOUNT)


class LedgerFilterSerializer(serializers.Serializer):
    until = serializers.DateField(required=False)
    branch_id = serializers.IntegerField(min_value=1, required=False)


class DailyCashFilterSerializer(serializers.Serializer):
    day = serializers.DateField()


class DailyCashRowSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField(allow_null=True)
    method = serializers.CharField()
    received = serializers.DecimalField(**AMOUNT)
    refunded = serializers.DecimalField(**AMOUNT, allow_null=True)
    net = serializers.DecimalField(**AMOUNT)
