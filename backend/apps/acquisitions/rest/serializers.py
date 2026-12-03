from decimal import Decimal

from rest_framework import serializers

from ..models import Appraisal, Purpose, PurchaseOffer, RequestStatus, SelfCondition, SellRequest, TradeInCredit, ValuationBase

AMOUNT = {"max_digits": 12, "decimal_places": 2}
POSITIVE = Decimal("0.01")


class OfferSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseOffer
        fields = ["id", "amount", "expires_at", "status", "responded_at", "terms_sha256", "created_at"]


class AppraisalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appraisal
        fields = ["mileage_km", "findings", "appraised_value", "appraiser_user_id", "created_at"]


class SellRequestSerializer(serializers.ModelSerializer):
    photos = serializers.SerializerMethodField()
    offers = OfferSerializer(many=True, read_only=True)

    class Meta:
        model = SellRequest
        fields = ["id", "purpose", "status", "branch_id", "make_id", "model_id", "trim", "year", "mileage_km",
                  "fuel_type", "transmission", "exterior_color", "self_condition", "accident_history",
                  "regional_spec", "asking_price", "notes", "estimate_low", "estimate_high", "estimate_basis",
                  "appointment_at", "vehicle_id", "purchased_at", "created_at", "photos", "offers"]

    def get_photos(self, sell_request) -> list[str]:
        return [photo.image.url for photo in sell_request.photos.all()]


class StaffSellRequestSerializer(SellRequestSerializer):
    appraisal = serializers.SerializerMethodField()

    class Meta(SellRequestSerializer.Meta):
        fields = [*SellRequestSerializer.Meta.fields, "customer_user_id", "assigned_user_id", "appraisal"]

    def get_appraisal(self, sell_request) -> dict | None:
        appraisal = getattr(sell_request, "appraisal", None)
        return AppraisalSerializer(appraisal).data if appraisal else None


class SubmitSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField(min_value=1)
    purpose = serializers.ChoiceField(choices=Purpose.choices)
    make_id = serializers.IntegerField(min_value=1)
    model_id = serializers.IntegerField(min_value=1)
    trim = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    year = serializers.IntegerField(min_value=1950, max_value=2100)
    mileage_km = serializers.IntegerField(min_value=0, max_value=3_000_000)
    fuel_type = serializers.CharField(max_length=16)
    transmission = serializers.CharField(max_length=14)
    exterior_color = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    self_condition = serializers.ChoiceField(choices=SelfCondition.choices)
    accident_history = serializers.CharField(max_length=10, required=False, default="none")
    regional_spec = serializers.CharField(max_length=10, required=False, allow_blank=True, default="")
    asking_price = serializers.DecimalField(**AMOUNT, min_value=POSITIVE, required=False, allow_null=True)
    notes = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class EstimateRequestSerializer(serializers.Serializer):
    make_id = serializers.IntegerField(min_value=1)
    model_id = serializers.IntegerField(min_value=1)
    year = serializers.IntegerField(min_value=1950, max_value=2100)
    mileage_km = serializers.IntegerField(min_value=0, max_value=3_000_000)
    self_condition = serializers.ChoiceField(choices=SelfCondition.choices)
    accident_history = serializers.CharField(max_length=10, required=False, default="none")


class EstimateSerializer(serializers.Serializer):
    low = serializers.DecimalField(**AMOUNT, allow_null=True)
    high = serializers.DecimalField(**AMOUNT, allow_null=True)
    basis = serializers.CharField()


class CarPhotoUploadSerializer(serializers.Serializer):
    image = serializers.ImageField()


class AnswerSerializer(serializers.Serializer):
    accept = serializers.BooleanField()


class StaffFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=RequestStatus.choices, required=False)
    purpose = serializers.ChoiceField(choices=Purpose.choices, required=False)


class ScheduleSerializer(serializers.Serializer):
    at = serializers.DateTimeField()


class AppraiseSerializer(serializers.Serializer):
    mileage_km = serializers.IntegerField(min_value=0, max_value=3_000_000)
    appraised_value = serializers.DecimalField(**AMOUNT, min_value=POSITIVE)
    findings = serializers.CharField(max_length=3000, required=False, allow_blank=True, default="")


class MakeOfferSerializer(serializers.Serializer):
    amount = serializers.DecimalField(**AMOUNT, min_value=POSITIVE)


class CompleteSerializer(serializers.Serializer):
    vin = serializers.CharField(max_length=17)
    body_type = serializers.CharField(max_length=16)
    drivetrain = serializers.CharField(max_length=4)
    exterior_color = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    engine_capacity_cc = serializers.IntegerField(min_value=50, max_value=10000, required=False, allow_null=True)
    battery_kwh = serializers.DecimalField(max_digits=5, decimal_places=1, min_value=Decimal(0), required=False,
                                           allow_null=True)


class CreditSerializer(serializers.ModelSerializer):
    class Meta:
        model = TradeInCredit
        fields = ["id", "request_id", "amount", "expires_at", "status", "used_source_type", "used_source_id", "used_at"]


class BaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = ValuationBase
        fields = ["id", "model_id", "year", "retail_value", "updated_at"]


class BaseWriteSerializer(serializers.Serializer):
    make_id = serializers.IntegerField(min_value=1)
    model_id = serializers.IntegerField(min_value=1)
    year = serializers.IntegerField(min_value=1950, max_value=2100)
    retail_value = serializers.DecimalField(**AMOUNT, min_value=POSITIVE)
