from django.conf import settings
from rest_framework import serializers

from .. import vocabulary as v
from ..models import (
    CarModel,
    CheckItemResult,
    DoctorCheckReport,
    Feature,
    Make,
    PriceChange,
    Vehicle,
    VehiclePhoto,
    VehicleStatusChange,
    VehicleTransfer,
)
from ..services.vehicles import SPEC_FIELDS

PUBLIC_SPEC_FIELDS = [name for name in SPEC_FIELDS if name not in ("floor_price", "cost_price", "plate_number",
                                                                     "source", "acquired_on")]


class MakeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Make
        fields = ["id", "slug", "name_ar", "name_en", "country", "is_active"]


class CarModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = CarModel
        fields = ["id", "make_id", "slug", "name_ar", "name_en", "body_type", "is_active"]


class FeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feature
        fields = ["code", "name_ar", "name_en", "category"]


class MakeWriteSerializer(serializers.Serializer):
    slug = serializers.SlugField(max_length=60)
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    country = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")


class CarModelWriteSerializer(serializers.Serializer):
    slug = serializers.SlugField(max_length=80)
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    body_type = serializers.ChoiceField(choices=v.choices(v.BODY_TYPES), required=False, allow_blank=True, default="")


class FeatureWriteSerializer(serializers.Serializer):
    code = serializers.SlugField(max_length=60)
    name_ar = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    category = serializers.ChoiceField(choices=v.choices(v.FEATURE_CATEGORIES))


class PhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = VehiclePhoto
        fields = ["id", "url", "position", "is_cover", "caption"]

    def get_url(self, photo) -> str:
        return photo.image.url


class ExtraSpecSerializer(serializers.Serializer):
    label_ar = serializers.CharField(max_length=60)
    label_en = serializers.CharField(max_length=60)
    value = serializers.CharField(max_length=120)


class VehicleCardSerializer(serializers.ModelSerializer):
    """One car in a public list."""

    make = MakeSerializer(read_only=True)
    model = CarModelSerializer(read_only=True)
    cover_photo = serializers.SerializerMethodField()
    doctor_score = serializers.SerializerMethodField()
    doctor_grade = serializers.SerializerMethodField()
    currency = serializers.SerializerMethodField()

    class Meta:
        model = Vehicle
        fields = ["id", "stock_number", "make", "model", "trim", "year", "body_type", "condition", "fuel_type",
                  "transmission", "mileage_km", "exterior_color", "list_price", "currency", "status", "branch_id",
                  "is_featured", "cover_photo", "doctor_score", "doctor_grade"]

    def get_cover_photo(self, vehicle) -> str | None:
        photos = list(vehicle.photos.all())
        return photos[0].image.url if photos else None

    def get_currency(self, vehicle) -> str:
        return settings.CURRENCY

    def get_doctor_score(self, vehicle) -> int | None:
        return getattr(vehicle, "doctor_score", None)  # annotated by the showroom query

    def get_doctor_grade(self, vehicle) -> str | None:
        return getattr(vehicle, "doctor_grade", None)


class VehiclePublicSerializer(VehicleCardSerializer):
    photos = PhotoSerializer(many=True, read_only=True)
    features = FeatureSerializer(many=True, read_only=True)
    extra_specs = ExtraSpecSerializer(many=True, read_only=True)
    vin_tail = serializers.SerializerMethodField()

    class Meta(VehicleCardSerializer.Meta):
        fields = sorted(set(VehicleCardSerializer.Meta.fields) | set(PUBLIC_SPEC_FIELDS)
                        | {"photos", "features", "extra_specs", "vin_tail", "listed_at"})

    def get_vin_tail(self, vehicle) -> str:
        """The last 6 characters only: enough to match the papers, not enough to clone the car's identity."""
        return vehicle.vin[-6:]


class VehicleStaffSerializer(VehiclePublicSerializer):
    """Staff view. `floor_price` / `cost_price` are removed for roles that may not see them (see the view)."""

    class Meta(VehiclePublicSerializer.Meta):
        fields = sorted(set(VehiclePublicSerializer.Meta.fields)
                        | {"vin", "plate_number", "usage", "floor_price", "cost_price", "source", "acquired_on",
                           "created_at", "sold_at"})

    def __init__(self, *args, hide=(), **kwargs):
        super().__init__(*args, **kwargs)
        for name in hide:
            self.fields.pop(name, None)


class VehicleWriteSerializer(serializers.Serializer):
    usage = serializers.ChoiceField(choices=v.Usage.choices)
    branch_id = serializers.IntegerField(min_value=1)
    make_id = serializers.IntegerField(min_value=1)
    model_id = serializers.IntegerField(min_value=1)
    vin = serializers.CharField(max_length=17)
    plate_number = serializers.CharField(max_length=20, required=False, allow_blank=True)
    trim = serializers.CharField(max_length=80, required=False, allow_blank=True)
    year = serializers.IntegerField(min_value=1950, max_value=2100)
    body_type = serializers.ChoiceField(choices=v.choices(v.BODY_TYPES))
    condition = serializers.ChoiceField(choices=v.choices(v.CONDITIONS))
    regional_spec = serializers.ChoiceField(choices=v.choices(v.REGIONAL_SPECS), required=False, allow_blank=True)
    fuel_type = serializers.ChoiceField(choices=v.choices(v.FUEL_TYPES))
    transmission = serializers.ChoiceField(choices=v.choices(v.TRANSMISSIONS))
    gears = serializers.IntegerField(min_value=1, max_value=12, required=False, allow_null=True)
    drivetrain = serializers.ChoiceField(choices=v.choices(v.DRIVETRAINS))
    engine_capacity_cc = serializers.IntegerField(min_value=50, max_value=10000, required=False, allow_null=True)
    cylinders = serializers.IntegerField(min_value=1, max_value=16, required=False, allow_null=True)
    horsepower = serializers.IntegerField(min_value=1, max_value=2000, required=False, allow_null=True)
    torque_nm = serializers.IntegerField(min_value=1, max_value=3000, required=False, allow_null=True)
    battery_kwh = serializers.DecimalField(max_digits=5, decimal_places=1, min_value=0, required=False, allow_null=True)
    electric_range_km = serializers.IntegerField(min_value=1, max_value=2000, required=False, allow_null=True)
    fuel_consumption_l_100km = serializers.DecimalField(max_digits=4, decimal_places=1, min_value=0, required=False,
                                                        allow_null=True)
    energy_consumption_kwh_100km = serializers.DecimalField(max_digits=4, decimal_places=1, min_value=0,
                                                            required=False, allow_null=True)
    top_speed_kmh = serializers.IntegerField(min_value=1, max_value=500, required=False, allow_null=True)
    acceleration_0_100_s = serializers.DecimalField(max_digits=4, decimal_places=1, min_value=0, required=False,
                                                    allow_null=True)
    doors = serializers.IntegerField(min_value=1, max_value=6, required=False, default=4)
    seats = serializers.IntegerField(min_value=1, max_value=60, required=False, default=5)
    exterior_color = serializers.CharField(max_length=40)
    exterior_color_hex = serializers.RegexField(r"^#[0-9A-Fa-f]{6}$", required=False, allow_blank=True)
    interior_color = serializers.CharField(max_length=40, required=False, allow_blank=True)
    interior_material = serializers.ChoiceField(choices=v.choices(v.INTERIOR_MATERIALS), required=False,
                                                allow_blank=True)
    mileage_km = serializers.IntegerField(min_value=0, max_value=3_000_000, required=False, default=0)
    previous_owners = serializers.IntegerField(min_value=0, max_value=50, required=False, default=0)
    accident_history = serializers.ChoiceField(choices=v.choices(v.ACCIDENT_HISTORY), required=False, default="none")
    paint_condition = serializers.ChoiceField(choices=v.choices(v.PAINT_CONDITION), required=False, default="original")
    service_history = serializers.BooleanField(required=False, default=False)
    warranty_until = serializers.DateField(required=False, allow_null=True)
    warranty_km = serializers.IntegerField(min_value=0, required=False, allow_null=True)
    list_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, allow_null=True)
    floor_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, allow_null=True)
    cost_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, allow_null=True)
    description_ar = serializers.CharField(max_length=5000, required=False, allow_blank=True)
    description_en = serializers.CharField(max_length=5000, required=False, allow_blank=True)
    is_featured = serializers.BooleanField(required=False, default=False)
    source = serializers.ChoiceField(choices=v.choices(v.SOURCES), required=False, default="dealer_import")
    acquired_on = serializers.DateField(required=False, allow_null=True)
    features = serializers.ListField(child=serializers.SlugField(max_length=60), required=False, max_length=100)
    extra_specs = ExtraSpecSerializer(many=True, required=False)


class VehicleUpdateSerializer(VehicleWriteSerializer):
    """Everything optional; the car's fleet, branch, make and VIN never change by edit (transfers move branches)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, partial=True, **kwargs)
        for name in ("usage", "branch_id", "make_id", "vin"):
            self.fields.pop(name)


class MoveSerializer(serializers.Serializer):
    to_status = serializers.ChoiceField(choices=["draft", "available", "maintenance", "retired"])
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class StaffVehicleFilterSerializer(serializers.Serializer):
    usage = serializers.ChoiceField(choices=v.Usage.choices, required=False)
    status = serializers.ChoiceField(choices=v.VehicleStatus.choices, required=False)
    branch_id = serializers.IntegerField(min_value=1, required=False)
    search = serializers.CharField(max_length=60, required=False)


class ShowroomFilterSerializer(serializers.Serializer):
    search = serializers.CharField(max_length=60, required=False)
    sort = serializers.ChoiceField(choices=["newest", "price_asc", "price_desc", "year_desc", "mileage_asc",
                                            "score_desc"], required=False, default="newest")
    make_id = serializers.IntegerField(min_value=1, required=False)
    model_id = serializers.IntegerField(min_value=1, required=False)
    branch_id = serializers.IntegerField(min_value=1, required=False)
    body_type = serializers.ChoiceField(choices=v.choices(v.BODY_TYPES), required=False)
    fuel_type = serializers.ChoiceField(choices=v.choices(v.FUEL_TYPES), required=False)
    transmission = serializers.ChoiceField(choices=v.choices(v.TRANSMISSIONS), required=False)
    drivetrain = serializers.ChoiceField(choices=v.choices(v.DRIVETRAINS), required=False)
    condition = serializers.ChoiceField(choices=v.choices(v.CONDITIONS), required=False)
    regional_spec = serializers.ChoiceField(choices=v.choices(v.REGIONAL_SPECS), required=False)
    color = serializers.CharField(max_length=40, required=False)
    price_min = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    price_max = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    year_min = serializers.IntegerField(required=False)
    year_max = serializers.IntegerField(required=False)
    mileage_max = serializers.IntegerField(required=False)
    horsepower_min = serializers.IntegerField(required=False)
    seats_min = serializers.IntegerField(required=False)
    score_min = serializers.IntegerField(min_value=0, max_value=100, required=False)
    features = serializers.ListField(child=serializers.SlugField(max_length=60), required=False, max_length=10)


class PhotoUploadSerializer(serializers.Serializer):
    image = serializers.ImageField()
    caption = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    is_cover = serializers.BooleanField(required=False, default=False)


class PhotoOrderSerializer(serializers.Serializer):
    photo_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), max_length=30)


class StatusChangeSerializer(serializers.ModelSerializer):
    class Meta:
        model = VehicleStatusChange
        fields = ["from_status", "to_status", "at", "by_user_id", "reason"]


class PriceChangeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PriceChange
        fields = ["old_price", "new_price", "at", "by_user_id"]


class HistorySerializer(serializers.Serializer):
    statuses = StatusChangeSerializer(many=True)
    prices = PriceChangeSerializer(many=True)


class TransferSerializer(serializers.ModelSerializer):
    stock_number = serializers.CharField(source="vehicle.stock_number", read_only=True)

    class Meta:
        model = VehicleTransfer
        fields = ["id", "vehicle_id", "stock_number", "from_branch_id", "to_branch_id", "status", "note",
                  "requested_by_user_id", "completed_by_user_id", "created_at", "updated_at"]


class TransferStartSerializer(serializers.Serializer):
    vehicle_id = serializers.IntegerField(min_value=1)
    to_branch_id = serializers.IntegerField(min_value=1)
    note = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")


class TransferFilterSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField(min_value=1, required=False)
    status = serializers.ChoiceField(choices=["in_transit", "completed", "cancelled"], required=False)


class CheckItemSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = CheckItemResult
        fields = ["code", "result", "note", "photo_url"]

    def get_photo_url(self, item) -> str | None:
        return item.photo.url if item.photo else None


class ReportSerializer(serializers.ModelSerializer):
    items = CheckItemSerializer(many=True, read_only=True)

    class Meta:
        model = DoctorCheckReport
        fields = ["id", "vehicle_id", "inspector_user_id", "status", "odometer_km", "score", "grade", "certified",
                  "critical_failures", "summary_ar", "summary_en", "verify_code", "completed_at", "created_at",
                  "items"]


class PublicReportSerializer(serializers.ModelSerializer):
    """What anyone holding the report's code may see: the car and the findings, never staff or prices."""

    items = CheckItemSerializer(many=True, read_only=True)
    make = serializers.CharField(source="vehicle.make.name_en")
    make_ar = serializers.CharField(source="vehicle.make.name_ar")
    model = serializers.CharField(source="vehicle.model.name_en")
    model_ar = serializers.CharField(source="vehicle.model.name_ar")
    year = serializers.IntegerField(source="vehicle.year")
    vin_tail = serializers.SerializerMethodField()

    class Meta:
        model = DoctorCheckReport
        fields = ["make", "make_ar", "model", "model_ar", "year", "vin_tail", "odometer_km", "score", "grade",
                  "certified", "critical_failures", "summary_ar", "summary_en", "completed_at", "items"]

    def get_vin_tail(self, report) -> str:
        return report.vehicle.vin[-6:]


class InspectionStartSerializer(serializers.Serializer):
    odometer_km = serializers.IntegerField(min_value=0, max_value=3_000_000)


class ItemResultSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=40)
    result = serializers.ChoiceField(choices=["pass", "attention", "fail", "na"])
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class RecordItemsSerializer(serializers.Serializer):
    items = ItemResultSerializer(many=True, max_length=200)


class ItemPhotoSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=40)
    image = serializers.ImageField()


class CompleteInspectionSerializer(serializers.Serializer):
    summary_ar = serializers.CharField(max_length=3000, required=False, allow_blank=True, default="")
    summary_en = serializers.CharField(max_length=3000, required=False, allow_blank=True, default="")


class AgingCarSerializer(serializers.Serializer):
    vehicle = VehicleCardSerializer()
    days_listed = serializers.IntegerField()
    suggested_discount_percent = serializers.IntegerField()
    suggested_price = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)


class ImportRequestSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=[("models", "Makes and models"), ("vehicles", "Cars")])
    file = serializers.FileField(max_length=200)
    commit = serializers.BooleanField(required=False, default=False)


class ImportLineSerializer(serializers.Serializer):
    row = serializers.IntegerField()
    label = serializers.CharField(required=False)
    message = serializers.CharField(required=False)


class ImportReportSerializer(serializers.Serializer):
    kind = serializers.CharField()
    rows = serializers.IntegerField()
    committed = serializers.BooleanField()
    created_count = serializers.IntegerField()
    existing_count = serializers.IntegerField()
    error_count = serializers.IntegerField()
    created = ImportLineSerializer(many=True)
    existing = ImportLineSerializer(many=True)
    errors = ImportLineSerializer(many=True)


class ImportTemplateRequestSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=[("models", "Makes and models"), ("vehicles", "Cars")])
    file_type = serializers.ChoiceField(choices=[("xlsx", "Excel"), ("csv", "CSV"), ("xml", "XML")], default="xlsx")
