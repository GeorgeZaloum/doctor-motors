from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from shared.models import BilingualNameModel, TimeStampedModel

from . import vocabulary as v

ACTIVE_STOCK = ("draft", "available", "reserved", "rented", "maintenance", "in_transit")


class Make(BilingualNameModel, TimeStampedModel):
    slug = models.SlugField(max_length=60, unique=True)
    country = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name_en"]


class CarModel(BilingualNameModel, TimeStampedModel):
    make = models.ForeignKey(Make, on_delete=models.PROTECT, related_name="models")
    slug = models.SlugField(max_length=80)
    body_type = models.CharField(max_length=16, choices=v.choices(v.BODY_TYPES), blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name_en"]
        constraints = [models.UniqueConstraint(fields=["make", "slug"], name="catalog_unique_model_slug")]


class Feature(BilingualNameModel):
    code = models.SlugField(max_length=60, unique=True)
    category = models.CharField(max_length=16, choices=v.choices(v.FEATURE_CATEGORIES))

    class Meta:
        ordering = ["category", "name_en"]


class Vehicle(TimeStampedModel):
    """One physical car the company owns - for sale or in the rental fleet."""

    stock_number = models.CharField(max_length=16, unique=True)
    vin = models.CharField(max_length=17, unique=True)
    plate_number = models.CharField(max_length=20, blank=True)
    usage = models.CharField(max_length=8, choices=v.Usage.choices)
    status = models.CharField(max_length=12, choices=v.VehicleStatus.choices, default=v.VehicleStatus.DRAFT,
                              db_index=True)
    branch_id = models.BigIntegerField(db_index=True)  # owned by branches
    # identity of the model
    make = models.ForeignKey(Make, on_delete=models.PROTECT, related_name="vehicles")
    model = models.ForeignKey(CarModel, on_delete=models.PROTECT, related_name="vehicles")
    trim = models.CharField(max_length=80, blank=True)
    year = models.PositiveSmallIntegerField(validators=[MinValueValidator(1950), MaxValueValidator(2100)])
    body_type = models.CharField(max_length=16, choices=v.choices(v.BODY_TYPES))
    condition = models.CharField(max_length=10, choices=v.choices(v.CONDITIONS))
    regional_spec = models.CharField(max_length=10, choices=v.choices(v.REGIONAL_SPECS), blank=True)
    # powertrain
    fuel_type = models.CharField(max_length=16, choices=v.choices(v.FUEL_TYPES))
    transmission = models.CharField(max_length=14, choices=v.choices(v.TRANSMISSIONS))
    gears = models.PositiveSmallIntegerField(null=True, blank=True)
    drivetrain = models.CharField(max_length=4, choices=v.choices(v.DRIVETRAINS))
    engine_capacity_cc = models.PositiveIntegerField(null=True, blank=True)
    cylinders = models.PositiveSmallIntegerField(null=True, blank=True)
    horsepower = models.PositiveSmallIntegerField(null=True, blank=True)
    torque_nm = models.PositiveSmallIntegerField(null=True, blank=True)
    battery_kwh = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    electric_range_km = models.PositiveSmallIntegerField(null=True, blank=True)
    fuel_consumption_l_100km = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    energy_consumption_kwh_100km = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    top_speed_kmh = models.PositiveSmallIntegerField(null=True, blank=True)
    acceleration_0_100_s = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    # body and cabin
    doors = models.PositiveSmallIntegerField(default=4)
    seats = models.PositiveSmallIntegerField(default=5)
    exterior_color = models.CharField(max_length=40)
    exterior_color_hex = models.CharField(max_length=7, blank=True)
    interior_color = models.CharField(max_length=40, blank=True)
    interior_material = models.CharField(max_length=12, choices=v.choices(v.INTERIOR_MATERIALS), blank=True)
    # history
    mileage_km = models.PositiveIntegerField(default=0)
    previous_owners = models.PositiveSmallIntegerField(default=0)
    accident_history = models.CharField(max_length=10, choices=v.choices(v.ACCIDENT_HISTORY), default="none")
    paint_condition = models.CharField(max_length=18, choices=v.choices(v.PAINT_CONDITION), default="original")
    service_history = models.BooleanField(default=False)
    warranty_until = models.DateField(null=True, blank=True)
    warranty_km = models.PositiveIntegerField(null=True, blank=True)
    # money (staff only)
    list_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    floor_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    cost_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    # listing
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    extra_specs = models.JSONField(default=list, blank=True)
    features = models.ManyToManyField(Feature, blank=True, related_name="vehicles")
    is_featured = models.BooleanField(default=False)
    source = models.CharField(max_length=24, choices=v.choices(v.SOURCES), default="dealer_import")
    acquired_on = models.DateField(null=True, blank=True)
    listed_at = models.DateTimeField(null=True, blank=True)
    sold_at = models.DateTimeField(null=True, blank=True)
    created_by_user_id = models.BigIntegerField(null=True, blank=True)
    # Who holds the car while it is reserved, sold or rented (e.g. "sale_deal:12"): only that holder moves it on.
    hold_key = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["-listed_at", "-id"]
        indexes = [
            models.Index(fields=["usage", "status", "branch_id"], name="catalog_vehicle_stock_idx"),
            models.Index(fields=["list_price"], name="catalog_vehicle_price_idx"),
            models.Index(fields=["year"], name="catalog_vehicle_year_idx"),
        ]


class VehiclePhoto(TimeStampedModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="vehicles/")
    position = models.PositiveSmallIntegerField(default=0)
    is_cover = models.BooleanField(default=False)
    caption = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-is_cover", "position", "id"]


class VehicleStatusChange(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="status_changes")
    from_status = models.CharField(max_length=12)
    to_status = models.CharField(max_length=12)
    at = models.DateTimeField(auto_now_add=True)
    by_user_id = models.BigIntegerField(null=True, blank=True)
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-at", "-id"]


class PriceChange(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="price_changes")
    old_price = models.DecimalField(max_digits=12, decimal_places=2, null=True)
    new_price = models.DecimalField(max_digits=12, decimal_places=2)
    at = models.DateTimeField(auto_now_add=True)
    by_user_id = models.BigIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-at", "-id"]


class TransferStatus(models.TextChoices):
    IN_TRANSIT = "in_transit"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class VehicleTransfer(TimeStampedModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="transfers")
    from_branch_id = models.BigIntegerField(db_index=True)
    to_branch_id = models.BigIntegerField(db_index=True)
    status = models.CharField(max_length=12, choices=TransferStatus.choices, default=TransferStatus.IN_TRANSIT)
    previous_status = models.CharField(max_length=12)
    requested_by_user_id = models.BigIntegerField()
    completed_by_user_id = models.BigIntegerField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class InspectionStatus(models.TextChoices):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class DoctorCheckReport(TimeStampedModel):
    """One inspection of a car. Completed reports are frozen and can be verified publicly by their code."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="inspections")
    inspector_user_id = models.BigIntegerField(db_index=True)
    status = models.CharField(max_length=12, choices=InspectionStatus.choices, default=InspectionStatus.IN_PROGRESS)
    odometer_km = models.PositiveIntegerField()
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    grade = models.CharField(max_length=1, blank=True)
    certified = models.BooleanField(default=False)
    critical_failures = models.JSONField(default=list, blank=True)
    summary_ar = models.TextField(blank=True)
    summary_en = models.TextField(blank=True)
    verify_code = models.CharField(max_length=16, unique=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-completed_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["vehicle"], condition=models.Q(status="in_progress"),
                                    name="catalog_one_open_inspection"),
        ]


class CheckResult(models.TextChoices):
    PASS = "pass"
    ATTENTION = "attention"
    FAIL = "fail"
    NOT_APPLICABLE = "na"


class CheckItemResult(TimeStampedModel):
    report = models.ForeignKey(DoctorCheckReport, on_delete=models.CASCADE, related_name="items")
    code = models.CharField(max_length=40)
    result = models.CharField(max_length=10, choices=CheckResult.choices)
    note = models.CharField(max_length=300, blank=True)
    photo = models.ImageField(upload_to="inspections/", blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["report", "code"], name="catalog_unique_check_item")]
