from rest_framework import serializers

from ..models import SLOT_COUNT, CallToAction, ShowcaseSlot, SlotKind


class SlotWriteSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=SlotKind.choices)
    vehicle_id = serializers.IntegerField(min_value=1, required=False, allow_null=True, default=None)
    campaign_id = serializers.IntegerField(min_value=1, required=False, allow_null=True, default=None)
    cta = serializers.ChoiceField(choices=CallToAction.choices, required=False, default=CallToAction.VIEW_CAR)
    headline_ar = serializers.CharField(max_length=90, required=False, allow_blank=True, default="")
    headline_en = serializers.CharField(max_length=90, required=False, allow_blank=True, default="")
    subtitle_ar = serializers.CharField(max_length=180, required=False, allow_blank=True, default="")
    subtitle_en = serializers.CharField(max_length=180, required=False, allow_blank=True, default="")
    badge_ar = serializers.CharField(max_length=24, required=False, allow_blank=True, default="")
    badge_en = serializers.CharField(max_length=24, required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(required=False, default=True)
    starts_at = serializers.DateTimeField(required=False, allow_null=True, default=None)
    ends_at = serializers.DateTimeField(required=False, allow_null=True, default=None)


class SwapSerializer(serializers.Serializer):
    first = serializers.IntegerField(min_value=1, max_value=SLOT_COUNT)
    second = serializers.IntegerField(min_value=1, max_value=SLOT_COUNT)


class ActiveSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class ImageSerializer(serializers.Serializer):
    image = serializers.ImageField()


class SlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShowcaseSlot
        fields = ["position", "kind", "vehicle_id", "campaign_id", "cta", "headline_ar", "headline_en", "subtitle_ar",
                  "subtitle_en", "badge_ar", "badge_en", "image", "is_active", "starts_at", "ends_at", "updated_at"]


class ShowcaseVehicleSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title_ar = serializers.CharField()
    title_en = serializers.CharField()
    make_ar = serializers.CharField()
    make_en = serializers.CharField()
    model_ar = serializers.CharField()
    model_en = serializers.CharField()
    trim = serializers.CharField()
    year = serializers.IntegerField()
    body_type = serializers.CharField()
    fuel_type = serializers.CharField()
    transmission = serializers.CharField()
    condition = serializers.CharField()
    mileage_km = serializers.IntegerField()
    exterior_color = serializers.CharField()
    status = serializers.CharField()
    branch_id = serializers.IntegerField()
    doctor_score = serializers.IntegerField(allow_null=True)
    doctor_grade = serializers.CharField(allow_null=True)


class ShowcaseCampaignSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name_ar = serializers.CharField()
    name_en = serializers.CharField()
    description_ar = serializers.CharField()
    description_en = serializers.CharField()
    ends_at = serializers.DateTimeField()
    applies_to = serializers.ListField(child=serializers.CharField())
    headline_kind = serializers.CharField(allow_null=True)
    headline_value = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)


class ShowcasePriceSerializer(serializers.Serializer):
    list_price = serializers.DecimalField(max_digits=12, decimal_places=2)
    final_price = serializers.DecimalField(max_digits=12, decimal_places=2)
    discount = serializers.DecimalField(max_digits=12, decimal_places=2)
    currency = serializers.CharField()


class ShowcaseEntrySerializer(serializers.Serializer):
    """One offer on the home page. `image` (a media path) is the slot's own picture, else the car's cover photo."""

    position = serializers.IntegerField()
    kind = serializers.CharField()
    cta = serializers.CharField()
    headline_ar = serializers.CharField()
    headline_en = serializers.CharField()
    subtitle_ar = serializers.CharField()
    subtitle_en = serializers.CharField()
    badge_ar = serializers.CharField()
    badge_en = serializers.CharField()
    image = serializers.CharField(allow_null=True)
    vehicle = ShowcaseVehicleSerializer(allow_null=True)
    campaign = ShowcaseCampaignSerializer(allow_null=True)
    price = ShowcasePriceSerializer(allow_null=True)
    offer_ends_at = serializers.DateTimeField(allow_null=True)


class BoardEntrySerializer(ShowcaseEntrySerializer):
    """A place on the management page: live or not, and why."""

    status = serializers.CharField()
    is_active = serializers.BooleanField(required=False)
    starts_at = serializers.DateTimeField(required=False, allow_null=True)
    ends_at = serializers.DateTimeField(required=False, allow_null=True)
    vehicle_id = serializers.IntegerField(required=False, allow_null=True)
    campaign_id = serializers.IntegerField(required=False, allow_null=True)

    def to_representation(self, entry):
        if entry["status"] == "empty":
            return {"position": entry["position"], "status": "empty"}
        return super().to_representation(entry)
