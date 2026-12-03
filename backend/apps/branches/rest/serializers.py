from rest_framework import serializers

from ..models import Branch, Holiday, OpeningHours


class OpeningHoursSerializer(serializers.ModelSerializer):
    class Meta:
        model = OpeningHours
        fields = ["weekday", "opens", "closes"]


class BranchSerializer(serializers.ModelSerializer):
    hours = OpeningHoursSerializer(many=True, read_only=True)

    class Meta:
        model = Branch
        fields = ["id", "code", "name_ar", "name_en", "city_ar", "city_en", "address_ar", "address_en", "phone",
                  "email", "latitude", "longitude", "offers_sales", "offers_rentals", "is_active", "hours"]


class BranchFilterSerializer(serializers.Serializer):
    city = serializers.CharField(required=False, max_length=80)
    service = serializers.ChoiceField(choices=["sales", "rentals"], required=False)


class BranchWriteSerializer(serializers.Serializer):
    code = serializers.SlugField(max_length=40)
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    city_ar = serializers.CharField(max_length=80)
    city_en = serializers.CharField(max_length=80)
    address_ar = serializers.CharField(max_length=250)
    address_en = serializers.CharField(max_length=250)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    latitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True,
                                        min_value=-90, max_value=90)
    longitude = serializers.DecimalField(max_digits=9, decimal_places=6, required=False, allow_null=True,
                                         min_value=-180, max_value=180)
    offers_sales = serializers.BooleanField(required=False, default=True)
    offers_rentals = serializers.BooleanField(required=False, default=True)
    is_active = serializers.BooleanField(required=False, default=True)


class BranchUpdateSerializer(BranchWriteSerializer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs, partial=True)
        self.fields.pop("code")


class WeekSerializer(serializers.Serializer):
    days = OpeningHoursSerializer(many=True)


class HolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = ["id", "branch_id", "date", "name_ar", "name_en"]


class HolidayWriteSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    date = serializers.DateField()
    name_ar = serializers.CharField(max_length=120)
    name_en = serializers.CharField(max_length=120)
