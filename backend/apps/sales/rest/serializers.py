from decimal import Decimal

from rest_framework import serializers

from ..models import (
    Deal,
    DealStatus,
    Lead,
    LeadSource,
    LeadStatus,
    PaymentType,
    Reservation,
    ReservationStatus,
    SavedSearch,
    TestDrive,
    TestDriveStatus,
    WishlistItem,
)

AMOUNT = {"max_digits": 12, "decimal_places": 2}


class LeadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lead
        fields = ["id", "branch_id", "customer_user_id", "vehicle_id", "full_name", "phone", "email", "message",
                  "source", "status", "assigned_user_id", "notes", "lost_reason", "created_at"]


class PublicLeadSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField(min_value=1)
    full_name = serializers.CharField(max_length=150)
    phone = serializers.RegexField(r"^\+?[0-9 ()-]{6,24}$")
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    message = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
    vehicle_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class StaffLeadSerializer(PublicLeadSerializer):
    source = serializers.ChoiceField(choices=LeadSource.choices)
    customer_user_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class LeadUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=LeadStatus.choices, required=False)
    notes = serializers.CharField(max_length=5000, required=False, allow_blank=True)
    assigned_user_id = serializers.IntegerField(min_value=1, required=False)
    lost_reason = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class StatusFilterSerializer(serializers.Serializer):
    status = serializers.CharField(max_length=20, required=False)
    mine = serializers.BooleanField(required=False, default=False)


class TestDriveSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestDrive
        fields = ["id", "vehicle_id", "branch_id", "customer_user_id", "starts_at", "ends_at", "status",
                  "agent_user_id", "feedback", "created_at"]


class TestDriveRequestSerializer(serializers.Serializer):
    vehicle_id = serializers.IntegerField(min_value=1)
    starts_at = serializers.DateTimeField()


class TestDriveMoveSerializer(serializers.Serializer):
    to_status = serializers.ChoiceField(choices=TestDriveStatus.choices)
    feedback = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class ReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reservation
        fields = ["id", "vehicle_id", "branch_id", "customer_user_id", "deposit", "invoice_id", "status",
                  "expires_at", "paid_at", "closed_reason", "created_at"]


class ReserveSerializer(serializers.Serializer):
    vehicle_id = serializers.IntegerField(min_value=1)


class DealSerializer(serializers.ModelSerializer):
    class Meta:
        model = Deal
        fields = ["id", "customer_user_id", "vehicle_id", "branch_id", "agent_user_id", "status", "payment_type",
                  "list_price", "agreed_price", "coupon_code", "loyalty_points", "discount_total", "discount_lines",
                  "deposit_credit", "trade_in_credit_id", "trade_in_amount", "final_amount", "down_payment", "months",
                  "annual_rate_percent", "plan_id", "invoice_id", "approved_by_user_id", "approval_note",
                  "contract_ar", "contract_en", "contract_sha256", "signed_at", "paid_at", "delivered_at",
                  "commission_amount", "cancelled_at", "cancel_reason", "created_at"]


class StaffDealSerializer(DealSerializer):
    class Meta(DealSerializer.Meta):
        fields = [*DealSerializer.Meta.fields, "floor_price", "trade_in_car", "delivery_checklist"]


class CustomerDealSerializer(DealSerializer):
    class Meta(DealSerializer.Meta):
        fields = [f for f in DealSerializer.Meta.fields if f not in ("commission_amount", "approved_by_user_id",
                                                                     "approval_note")]


class OpenDealSerializer(serializers.Serializer):
    customer_user_id = serializers.IntegerField(min_value=1)
    vehicle_id = serializers.IntegerField(min_value=1)
    reservation_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)


class TradeInCarSerializer(serializers.Serializer):
    vin = serializers.CharField(max_length=17)
    body_type = serializers.CharField(max_length=16)
    drivetrain = serializers.CharField(max_length=4)
    engine_capacity_cc = serializers.IntegerField(min_value=50, max_value=10000, required=False, allow_null=True)


class TermsSerializer(serializers.Serializer):
    agreed_price = serializers.DecimalField(**AMOUNT, min_value=Decimal("0.01"), required=False)
    coupon_code = serializers.CharField(max_length=32, required=False, allow_blank=True)
    loyalty_points = serializers.IntegerField(min_value=0, required=False)
    payment_type = serializers.ChoiceField(choices=PaymentType.choices, required=False)
    down_payment = serializers.DecimalField(**AMOUNT, min_value=Decimal(0), required=False)
    months = serializers.IntegerField(min_value=1, max_value=120, required=False)
    annual_rate_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal(0),
                                                   max_value=Decimal(50), required=False)
    trade_in_credit_id = serializers.IntegerField(min_value=1, required=False)
    trade_in_car = TradeInCarSerializer(required=False)


class QuoteResultSerializer(serializers.Serializer):
    coupon_error = serializers.CharField(allow_null=True)
    points_used = serializers.IntegerField()


class TermsResultSerializer(serializers.Serializer):
    deal = StaffDealSerializer()
    quote = QuoteResultSerializer()


class DecisionSerializer(serializers.Serializer):
    approve = serializers.BooleanField()
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class SignSerializer(serializers.Serializer):
    contract_sha256 = serializers.RegexField(r"^[0-9a-f]{64}$")


class DeliverSerializer(serializers.Serializer):
    checklist = serializers.DictField(child=serializers.BooleanField())


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200)


class DealFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=DealStatus.choices, required=False)


class ReservationFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ReservationStatus.choices, required=False)


class WishlistItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = WishlistItem
        fields = ["vehicle_id", "created_at"]


class WishSerializer(serializers.Serializer):
    vehicle_id = serializers.IntegerField(min_value=1)


class SavedSearchSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedSearch
        fields = ["id", "name", "filters", "notify", "created_at"]


class SavedSearchWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)
    filters = serializers.DictField()
    notify = serializers.BooleanField(required=False, default=True)
