from django.db import models

from shared.models import TimeStampedModel


class Purpose(models.TextChoices):
    SELL = "sell"  # the person wants money for the car
    TRADE_IN = "trade_in"  # the car pays part of a car they buy from us


class RequestStatus(models.TextChoices):
    SUBMITTED = "submitted"
    APPOINTMENT = "appointment"  # the car is expected at a branch for appraisal
    APPRAISED = "appraised"
    OFFERED = "offered"  # a binding offer is open
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"
    PURCHASED = "purchased"  # sell: the car is ours, the seller is owed the price
    CREDITED = "credited"  # trade-in: the credit was used on a purchase
    CANCELLED = "cancelled"


class SelfCondition(models.TextChoices):
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"


class SellRequest(TimeStampedModel):
    """A person offers us their car - the start of the sell-your-car and trade-in flows."""

    customer_user_id = models.BigIntegerField(db_index=True)  # owned by identity
    branch_id = models.BigIntegerField(db_index=True)  # owned by branches: where it is appraised
    purpose = models.CharField(max_length=8, choices=Purpose.choices)
    status = models.CharField(max_length=12, choices=RequestStatus.choices, default=RequestStatus.SUBMITTED,
                              db_index=True)
    make_id = models.BigIntegerField()  # owned by catalog
    model_id = models.BigIntegerField()  # owned by catalog
    trim = models.CharField(max_length=80, blank=True)
    year = models.PositiveSmallIntegerField()
    mileage_km = models.PositiveIntegerField()
    fuel_type = models.CharField(max_length=16)
    transmission = models.CharField(max_length=14)
    exterior_color = models.CharField(max_length=40, blank=True)
    self_condition = models.CharField(max_length=10, choices=SelfCondition.choices)
    accident_history = models.CharField(max_length=10, default="none")
    regional_spec = models.CharField(max_length=10, blank=True)
    asking_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    notes = models.CharField(max_length=1000, blank=True)
    estimate_low = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    estimate_high = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    estimate_basis = models.CharField(max_length=10, blank=True)  # market | table | none
    appointment_at = models.DateTimeField(null=True, blank=True)
    assigned_user_id = models.BigIntegerField(null=True, blank=True)
    vehicle_id = models.BigIntegerField(null=True, blank=True)  # owned by catalog, once the car is ours
    purchased_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class SellRequestPhoto(TimeStampedModel):
    request = models.ForeignKey(SellRequest, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="acquisitions/")

    class Meta:
        ordering = ["id"]


class Appraisal(TimeStampedModel):
    request = models.OneToOneField(SellRequest, on_delete=models.CASCADE, related_name="appraisal")
    appraiser_user_id = models.BigIntegerField()
    mileage_km = models.PositiveIntegerField()
    findings = models.TextField(blank=True)
    appraised_value = models.DecimalField(max_digits=12, decimal_places=2)


class OfferStatus(models.TextChoices):
    OPEN = "open"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXPIRED = "expired"
    WITHDRAWN = "withdrawn"


class PurchaseOffer(TimeStampedModel):
    """A binding price, valid until `expires_at`. Accepting it is the seller's signature on the terms."""

    request = models.ForeignKey(SellRequest, on_delete=models.CASCADE, related_name="offers")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    expires_at = models.DateTimeField()
    made_by_user_id = models.BigIntegerField()
    status = models.CharField(max_length=10, choices=OfferStatus.choices, default=OfferStatus.OPEN)
    responded_at = models.DateTimeField(null=True, blank=True)
    response_ip = models.CharField(max_length=64, blank=True)
    terms_sha256 = models.CharField(max_length=64)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["request"], condition=models.Q(status="open"),
                                               name="acquisitions_one_open_offer")]


class CreditStatus(models.TextChoices):
    AVAILABLE = "available"
    USED = "used"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class TradeInCredit(TimeStampedModel):
    """An accepted trade-in: money the customer can put toward a car they buy from us."""

    request = models.OneToOneField(SellRequest, on_delete=models.PROTECT, related_name="credit")
    customer_user_id = models.BigIntegerField(db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=CreditStatus.choices, default=CreditStatus.AVAILABLE)
    used_source_type = models.CharField(max_length=20, blank=True)
    used_source_id = models.BigIntegerField(null=True, blank=True)
    used_at = models.DateTimeField(null=True, blank=True)


class ValuationBase(TimeStampedModel):
    """A manager's reference retail value for a model and year, used when the stock gives no market price."""

    model_id = models.BigIntegerField()  # owned by catalog
    year = models.PositiveSmallIntegerField()
    retail_value = models.DecimalField(max_digits=12, decimal_places=2)
    set_by_user_id = models.BigIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["model_id", "year"], name="acquisitions_unique_base")]
