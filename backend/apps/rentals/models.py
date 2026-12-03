from django.db import models

from shared.models import TimeStampedModel


class FuelPolicy(models.TextChoices):
    FULL_TO_FULL = "full_to_full"  # picked up full, returned full; missing fuel is charged
    PREPAID = "prepaid"  # a full tank is bought with the rental; return at any level, no refund


class Energy(models.TextChoices):
    """What a car runs on, for pricing: hybrids burn petrol, electric cars are charged per kWh."""

    PETROL = "petrol"
    DIESEL = "diesel"
    ELECTRICITY = "electricity"
    LPG = "lpg"
    CNG = "cng"


class RentalRate(TimeStampedModel):
    """The price card of one fleet car. Its row is also the lock that keeps two bookings of the car apart."""

    vehicle_id = models.BigIntegerField(unique=True)  # owned by catalog
    daily = models.DecimalField(max_digits=10, decimal_places=2)
    weekly_daily = models.DecimalField(max_digits=10, decimal_places=2)  # per day from 7 days
    monthly_daily = models.DecimalField(max_digits=10, decimal_places=2)  # per day from 30 days
    deposit = models.DecimalField(max_digits=10, decimal_places=2)
    km_per_day = models.PositiveIntegerField(default=250)
    extra_km_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    late_hour_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    min_days = models.PositiveSmallIntegerField(default=1)
    is_bookable = models.BooleanField(default=True)
    unlimited_km = models.BooleanField(default=False)  # no allowance, no extra-km charge
    fuel_policy = models.CharField(max_length=14, choices=FuelPolicy.choices, default=FuelPolicy.FULL_TO_FULL)
    tank_capacity = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)  # litres, or kWh


class FuelPrice(TimeStampedModel):
    """What a litre (or a kWh) costs the company today; refuelling charges and prepaid tanks are priced from it."""

    energy = models.CharField(max_length=12, choices=Energy.choices, unique=True)
    price = models.DecimalField(max_digits=8, decimal_places=3)


class Season(TimeStampedModel):
    """A period when every rate goes up (or down) by a percentage - Eid, summer."""

    name_ar = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    starts_on = models.DateField()
    ends_on = models.DateField()
    percent = models.DecimalField(max_digits=5, decimal_places=2)  # +20.00 or -10.00

    class Meta:
        ordering = ["starts_on"]


class ExtraKind(models.TextChoices):
    PER_DAY = "per_day"
    PER_BOOKING = "per_booking"


class Extra(TimeStampedModel):
    code = models.SlugField(max_length=40, unique=True)
    name_ar = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    kind = models.CharField(max_length=12, choices=ExtraKind.choices)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_insurance = models.BooleanField(default=False)
    max_quantity = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]


class BookingStatus(models.TextChoices):
    PENDING_PAYMENT = "pending_payment"
    CONFIRMED = "confirmed"
    ACTIVE = "active"  # the car is out
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"  # not paid in time
    NO_SHOW = "no_show"


class Booking(TimeStampedModel):
    vehicle_id = models.BigIntegerField(db_index=True)
    customer_user_id = models.BigIntegerField(db_index=True)
    pickup_branch_id = models.BigIntegerField(db_index=True)
    return_branch_id = models.BigIntegerField(db_index=True)
    pickup_at = models.DateTimeField()
    return_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=BookingStatus.choices, default=BookingStatus.PENDING_PAYMENT,
                              db_index=True)
    days = models.PositiveSmallIntegerField()
    daily_rate = models.DecimalField(max_digits=10, decimal_places=2)
    km_included = models.PositiveIntegerField()
    extra_km_fee = models.DecimalField(max_digits=8, decimal_places=2)
    late_hour_fee = models.DecimalField(max_digits=8, decimal_places=2)
    # driving terms copied from the rate card when booked (a later price change does not touch this booking)
    unlimited_km = models.BooleanField(default=False)
    fuel_policy = models.CharField(max_length=14, choices=FuelPolicy.choices, default=FuelPolicy.FULL_TO_FULL)
    fuel_fee_per_eighth = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    lines = models.JSONField(default=list)  # the priced breakdown shown to the customer
    rental_amount = models.DecimalField(max_digits=12, decimal_places=2)
    discount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    deposit = models.DecimalField(max_digits=10, decimal_places=2)
    coupon_code = models.CharField(max_length=32, blank=True)
    loyalty_points = models.PositiveIntegerField(default=0)
    invoice_id = models.BigIntegerField(null=True, blank=True)  # owned by billing
    deposit_invoice_id = models.BigIntegerField(null=True, blank=True)  # owned by billing
    charges_invoice_id = models.BigIntegerField(null=True, blank=True)  # owned by billing
    pay_by = models.DateTimeField()
    checked_out_at = models.DateTimeField(null=True, blank=True)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True)
    created_by_user_id = models.BigIntegerField()

    class Meta:
        ordering = ["-pickup_at", "-id"]
        indexes = [models.Index(fields=["vehicle_id", "pickup_at", "return_at"], name="rentals_booking_slot_idx")]


class Stage(models.TextChoices):
    CHECK_OUT = "check_out"
    CHECK_IN = "check_in"


class ConditionReport(TimeStampedModel):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="reports")
    stage = models.CharField(max_length=10, choices=Stage.choices)
    odometer_km = models.PositiveIntegerField()
    fuel_eighths = models.PositiveSmallIntegerField()  # 0 (empty) .. 8 (full)
    damage_notes = models.CharField(max_length=1000, blank=True)
    by_user_id = models.BigIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["booking", "stage"], name="rentals_one_report_per_stage"),
            models.CheckConstraint(condition=models.Q(fuel_eighths__lte=8), name="rentals_fuel_range"),
        ]


class ConditionPhoto(TimeStampedModel):
    report = models.ForeignKey(ConditionReport, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="rentals/condition/")
    caption = models.CharField(max_length=120, blank=True)


class ChargeKind(models.TextChoices):
    EXTRA_KM = "extra_km"
    LATE_RETURN = "late_return"
    FUEL = "fuel"
    DAMAGE = "damage"
    CLEANING = "cleaning"


class RentalCharge(TimeStampedModel):
    """What the return found, charged against the deposit (and invoiced beyond it)."""

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="charges")
    kind = models.CharField(max_length=12, choices=ChargeKind.choices)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.CharField(max_length=200)
