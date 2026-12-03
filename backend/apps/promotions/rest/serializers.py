from rest_framework import serializers

from ..models import (
    AppliesTo,
    Campaign,
    Coupon,
    CouponRedemption,
    DiscountKind,
    DiscountRule,
    LoyaltyEntry,
    PurchaseUsage,
)

AMOUNT = {"max_digits": 12, "decimal_places": 2}


class RuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiscountRule
        fields = ["id", "applies_to", "kind", "value", "max_discount", "min_amount", "make_id", "model_id",
                  "body_type", "fuel_type", "condition", "branch_id", "min_year", "max_year", "min_rental_days"]


class RuleWriteSerializer(serializers.Serializer):
    applies_to = serializers.ChoiceField(choices=AppliesTo.choices)
    kind = serializers.ChoiceField(choices=DiscountKind.choices)
    value = serializers.DecimalField(max_digits=10, decimal_places=2)
    max_discount = serializers.DecimalField(**AMOUNT, required=False, allow_null=True, min_value=0)
    min_amount = serializers.DecimalField(**AMOUNT, required=False, allow_null=True, min_value=0)
    make_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    model_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    body_type = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    fuel_type = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    condition = serializers.CharField(max_length=10, required=False, allow_blank=True, default="")
    branch_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    min_year = serializers.IntegerField(required=False, allow_null=True, min_value=1950, max_value=2100)
    max_year = serializers.IntegerField(required=False, allow_null=True, min_value=1950, max_value=2100)
    min_rental_days = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=365)


class CampaignSerializer(serializers.ModelSerializer):
    rules = RuleSerializer(many=True, read_only=True)

    class Meta:
        model = Campaign
        fields = ["id", "name_ar", "name_en", "description_ar", "description_en", "starts_at", "ends_at",
                  "is_active", "stackable", "rules"]


class CampaignWriteSerializer(serializers.Serializer):
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    description_ar = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    description_en = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    is_active = serializers.BooleanField(required=False, default=True)
    stackable = serializers.BooleanField(required=False, default=False)
    rules = RuleWriteSerializer(many=True, max_length=50)


class CampaignUpdateSerializer(serializers.Serializer):
    name_ar = serializers.CharField(max_length=150, required=False)
    name_en = serializers.CharField(max_length=150, required=False)
    description_ar = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    description_en = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    starts_at = serializers.DateTimeField(required=False)
    ends_at = serializers.DateTimeField(required=False)
    is_active = serializers.BooleanField(required=False)
    stackable = serializers.BooleanField(required=False)


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = ["id", "code", "description", "applies_to", "kind", "value", "max_discount", "min_amount",
                  "starts_at", "ends_at", "max_redemptions", "per_customer_limit", "stacks_with_campaigns",
                  "owner_user_id", "is_active", "created_at"]


class CouponWriteSerializer(serializers.Serializer):
    code = serializers.RegexField(r"^[A-Za-z0-9-]{4,32}$", required=False, allow_blank=True, default="")
    description = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    applies_to = serializers.ChoiceField(choices=AppliesTo.choices)
    kind = serializers.ChoiceField(choices=DiscountKind.choices)
    value = serializers.DecimalField(max_digits=10, decimal_places=2)
    max_discount = serializers.DecimalField(**AMOUNT, required=False, allow_null=True, min_value=0)
    min_amount = serializers.DecimalField(**AMOUNT, required=False, allow_null=True, min_value=0)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    max_redemptions = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    per_customer_limit = serializers.IntegerField(required=False, default=1, min_value=1, max_value=100)
    stacks_with_campaigns = serializers.BooleanField(required=False, default=False)
    owner_user_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class CouponBatchSerializer(CouponWriteSerializer):
    count = serializers.IntegerField(min_value=1, max_value=500)
    prefix = serializers.RegexField(r"^[A-Za-z0-9]{0,8}$", required=False, allow_blank=True, default="")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("code", "max_redemptions", "per_customer_limit", "owner_user_id"):
            self.fields.pop(name)


class ActiveSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class RedemptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CouponRedemption
        fields = ["id", "user_id", "source_type", "source_id", "amount", "created_at", "released_at"]


class CouponCheckSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)
    usage = serializers.ChoiceField(choices=PurchaseUsage.choices)


class CouponCheckResultSerializer(serializers.Serializer):
    valid = serializers.BooleanField()
    reason = serializers.CharField(allow_null=True)
    description = serializers.CharField(allow_blank=True)
    kind = serializers.CharField(allow_null=True)
    value = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)


class LoyaltyEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = LoyaltyEntry
        fields = ["points", "reason", "source_type", "source_id", "note", "at"]


class LoyaltySerializer(serializers.Serializer):
    balance = serializers.IntegerField()
    point_value = serializers.DecimalField(max_digits=6, decimal_places=2)
    entries = LoyaltyEntrySerializer(many=True)


class AdjustSerializer(serializers.Serializer):
    points = serializers.IntegerField(min_value=-1_000_000, max_value=1_000_000)
    note = serializers.CharField(max_length=200)


class ReferralSerializer(serializers.Serializer):
    code = serializers.CharField()
    friends_joined = serializers.IntegerField()
    friends_rewarded = serializers.IntegerField()


class ClaimSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=12)


class QuoteRequestSerializer(serializers.Serializer):
    usage = serializers.ChoiceField(choices=PurchaseUsage.choices)
    amount = serializers.DecimalField(**AMOUNT, min_value=0)
    customer_user_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    make_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    model_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    body_type = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    fuel_type = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    condition = serializers.CharField(max_length=10, required=False, allow_blank=True, default="")
    branch_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    year = serializers.IntegerField(required=False, allow_null=True)
    rental_days = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    floor_amount = serializers.DecimalField(**AMOUNT, required=False, allow_null=True, min_value=0)
    coupon_code = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    loyalty_points = serializers.IntegerField(required=False, default=0, min_value=0)


class QuoteLineSerializer(serializers.Serializer):
    kind = serializers.CharField()
    ref_id = serializers.IntegerField(allow_null=True)
    label_ar = serializers.CharField()
    label_en = serializers.CharField()
    amount = serializers.DecimalField(**AMOUNT)


class QuoteSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**AMOUNT)
    lines = QuoteLineSerializer(many=True)
    total_discount = serializers.DecimalField(**AMOUNT)
    final_amount = serializers.DecimalField(**AMOUNT)
    coupon_error = serializers.CharField(allow_null=True)
    points_used = serializers.IntegerField()
    notes = serializers.ListField(child=serializers.CharField())
