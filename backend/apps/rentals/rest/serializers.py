from decimal import Decimal

from rest_framework import serializers

from ..models import (Booking, BookingStatus, ConditionReport, Extra, ExtraKind, FuelPolicy, FuelPrice, RentalCharge,
                      RentalRate, Season, Stage)

MONEY = {"max_digits": 10, "decimal_places": 2}
POSITIVE = Decimal("0.01")


class RateSerializer(serializers.ModelSerializer):
    class Meta:
        model = RentalRate
        fields = ["vehicle_id", "daily", "weekly_daily", "monthly_daily", "deposit", "km_per_day", "extra_km_fee",
                  "late_hour_fee", "min_days", "is_bookable", "unlimited_km", "fuel_policy", "tank_capacity"]


class RateWriteSerializer(serializers.Serializer):
    daily = serializers.DecimalField(**MONEY, min_value=POSITIVE)
    weekly_daily = serializers.DecimalField(**MONEY, min_value=POSITIVE)
    monthly_daily = serializers.DecimalField(**MONEY, min_value=POSITIVE)
    deposit = serializers.DecimalField(**MONEY, min_value=Decimal(0))
    km_per_day = serializers.IntegerField(min_value=0, max_value=5000, required=False, default=250)
    extra_km_fee = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal(0), required=False,
                                            default=Decimal(0))
    late_hour_fee = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal(0), required=False,
                                             default=Decimal(0))
    min_days = serializers.IntegerField(min_value=1, max_value=90, required=False, default=1)
    is_bookable = serializers.BooleanField(required=False, default=True)
    unlimited_km = serializers.BooleanField(required=False, default=False)
    fuel_policy = serializers.ChoiceField(choices=FuelPolicy.choices, required=False, default=FuelPolicy.FULL_TO_FULL)
    tank_capacity = serializers.DecimalField(max_digits=6, decimal_places=1, min_value=Decimal("1"), max_value=Decimal("300"),
                                             required=False, allow_null=True)


class DrivingTermsSerializer(serializers.Serializer):
    unlimited_km = serializers.BooleanField()
    km_per_day = serializers.IntegerField()
    extra_km_fee = serializers.DecimalField(**MONEY)
    fuel_policy = serializers.CharField()
    energy = serializers.CharField(allow_null=True)
    tank_capacity = serializers.DecimalField(max_digits=6, decimal_places=1, allow_null=True)
    unit_price = serializers.DecimalField(max_digits=8, decimal_places=3, allow_null=True)
    fee_per_eighth = serializers.DecimalField(**MONEY, allow_null=True)
    prepaid_price = serializers.DecimalField(**MONEY, allow_null=True)
    cost_per_100km = serializers.DecimalField(**MONEY, allow_null=True)


class FuelPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = FuelPrice
        fields = ["energy", "price", "updated_at"]


class FuelPriceWriteSerializer(serializers.Serializer):
    price = serializers.DecimalField(max_digits=8, decimal_places=3, min_value=Decimal("0.001"))


class FleetCarSerializer(serializers.Serializer):
    vehicle_id = serializers.IntegerField(source="vehicle.id")
    title_ar = serializers.CharField(source="vehicle.title_ar")
    title_en = serializers.CharField(source="vehicle.title_en")
    branch_id = serializers.IntegerField(source="vehicle.branch_id")
    body_type = serializers.CharField(source="vehicle.body_type")
    fuel_type = serializers.CharField(source="vehicle.fuel_type")
    year = serializers.IntegerField(source="vehicle.year")
    daily = serializers.DecimalField(**MONEY, source="rate.daily")
    weekly_daily = serializers.DecimalField(**MONEY, source="rate.weekly_daily")
    monthly_daily = serializers.DecimalField(**MONEY, source="rate.monthly_daily")
    deposit = serializers.DecimalField(**MONEY, source="rate.deposit")
    km_per_day = serializers.IntegerField(source="rate.km_per_day")
    trim = serializers.CharField(source="card.trim", default="")
    transmission = serializers.CharField(source="card.transmission", default="")
    seats = serializers.IntegerField(source="card.seats", default=None)
    doors = serializers.IntegerField(source="card.doors", default=None)
    exterior_color = serializers.CharField(source="card.exterior_color", default="")
    photos = serializers.ListField(child=serializers.CharField(), source="card.photos", default=list)
    available = serializers.BooleanField(allow_null=True)
    driving = DrivingTermsSerializer()


class FleetFilterSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField(min_value=1, required=False)
    since = serializers.DateTimeField(required=False)
    until = serializers.DateTimeField(required=False)


class ExtraSerializer(serializers.ModelSerializer):
    class Meta:
        model = Extra
        fields = ["code", "name_ar", "name_en", "kind", "price", "is_insurance", "max_quantity"]


class ExtraWriteSerializer(serializers.Serializer):
    code = serializers.SlugField(max_length=40)
    name_ar = serializers.CharField(max_length=100)
    name_en = serializers.CharField(max_length=100)
    kind = serializers.ChoiceField(choices=ExtraKind.choices)
    price = serializers.DecimalField(**MONEY, min_value=Decimal(0))
    is_insurance = serializers.BooleanField(required=False, default=False)
    max_quantity = serializers.IntegerField(min_value=1, max_value=10, required=False, default=1)


class SeasonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Season
        fields = ["id", "name_ar", "name_en", "starts_on", "ends_on", "percent"]


class SeasonWriteSerializer(serializers.Serializer):
    name_ar = serializers.CharField(max_length=100)
    name_en = serializers.CharField(max_length=100)
    starts_on = serializers.DateField()
    ends_on = serializers.DateField()
    percent = serializers.DecimalField(max_digits=5, decimal_places=2)


class TripSerializer(serializers.Serializer):
    vehicle_id = serializers.IntegerField(min_value=1)
    pickup_branch_id = serializers.IntegerField(min_value=1)
    return_branch_id = serializers.IntegerField(min_value=1)
    pickup_at = serializers.DateTimeField()
    return_at = serializers.DateTimeField()
    extras = serializers.DictField(child=serializers.IntegerField(min_value=1, max_value=10), required=False,
                                   default=dict)
    coupon_code = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
    loyalty_points = serializers.IntegerField(min_value=0, required=False, default=0)


class StaffTripSerializer(TripSerializer):
    customer_user_id = serializers.IntegerField(min_value=1)


class RentalLineSerializer(serializers.Serializer):
    kind = serializers.CharField()
    label_ar = serializers.CharField()
    label_en = serializers.CharField()
    quantity = serializers.IntegerField()
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=2)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)


class RentalQuoteSerializer(serializers.Serializer):
    days = serializers.IntegerField()
    daily_rate = serializers.DecimalField(**MONEY)
    lines = RentalLineSerializer(many=True)
    rental_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    discount = serializers.DecimalField(max_digits=12, decimal_places=2, source="offers.total_discount")
    coupon_error = serializers.CharField(source="offers.coupon_error", allow_null=True)
    total = serializers.DecimalField(max_digits=12, decimal_places=2)
    deposit = serializers.DecimalField(**MONEY)
    driving = DrivingTermsSerializer(allow_null=True)


class ChargeSerializer(serializers.ModelSerializer):
    class Meta:
        model = RentalCharge
        fields = ["kind", "amount", "description"]


class BookingSerializer(serializers.ModelSerializer):
    charges = ChargeSerializer(many=True, read_only=True)

    class Meta:
        model = Booking
        fields = ["id", "vehicle_id", "customer_user_id", "pickup_branch_id", "return_branch_id", "pickup_at",
                  "return_at", "status", "days", "daily_rate", "km_included", "unlimited_km", "extra_km_fee",
                  "fuel_policy", "fuel_fee_per_eighth", "lines", "rental_amount",
                  "discount_total", "total", "deposit", "invoice_id", "deposit_invoice_id", "charges_invoice_id",
                  "pay_by", "checked_out_at", "checked_in_at", "cancelled_at", "cancel_reason", "charges", "created_at"]


class BookingFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=BookingStatus.choices, required=False)
    day = serializers.DateField(required=False)


class BookingCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200)


class CheckOutSerializer(serializers.Serializer):
    odometer_km = serializers.IntegerField(min_value=0, max_value=3_000_000)
    fuel_eighths = serializers.IntegerField(min_value=0, max_value=8)
    damage_notes = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class CheckInSerializer(CheckOutSerializer):
    damage_amount = serializers.DecimalField(**MONEY, min_value=Decimal(0), required=False, default=Decimal(0))


class ConditionPhotoSerializer(serializers.Serializer):
    stage = serializers.ChoiceField(choices=Stage.choices)
    image = serializers.ImageField()
    caption = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")


class CalendarRequestSerializer(serializers.Serializer):
    since = serializers.DateTimeField()
    until = serializers.DateTimeField()


class PeriodSerializer(serializers.Serializer):
    pickup_at = serializers.DateTimeField()
    return_at = serializers.DateTimeField()


class ConditionReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConditionReport
        fields = ["stage", "odometer_km", "fuel_eighths", "damage_notes", "by_user_id", "created_at"]
