from django.db import models

from shared.models import TimeStampedModel


class LeadStatus(models.TextChoices):
    NEW = "new"
    CONTACTED = "contacted"
    TEST_DRIVE = "test_drive"
    NEGOTIATING = "negotiating"
    WON = "won"
    LOST = "lost"


class LeadSource(models.TextChoices):
    WEBSITE = "website"
    WALK_IN = "walk_in"
    PHONE = "phone"
    WHATSAPP = "whatsapp"
    REFERRAL = "referral"
    SOCIAL = "social"


class Lead(TimeStampedModel):
    """Someone interested in buying - from the website form, a call or a visit."""

    branch_id = models.BigIntegerField(db_index=True)
    customer_user_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    vehicle_id = models.BigIntegerField(null=True, blank=True)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    message = models.CharField(max_length=1000, blank=True)
    source = models.CharField(max_length=10, choices=LeadSource.choices)
    status = models.CharField(max_length=12, choices=LeadStatus.choices, default=LeadStatus.NEW)
    assigned_user_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    notes = models.TextField(blank=True)
    lost_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class TestDriveStatus(models.TextChoices):
    REQUESTED = "requested"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    NO_SHOW = "no_show"
    CANCELLED = "cancelled"


class TestDrive(TimeStampedModel):
    vehicle_id = models.BigIntegerField(db_index=True)
    branch_id = models.BigIntegerField(db_index=True)
    customer_user_id = models.BigIntegerField(db_index=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=TestDriveStatus.choices, default=TestDriveStatus.REQUESTED)
    agent_user_id = models.BigIntegerField(null=True, blank=True)
    feedback = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["starts_at", "id"]


class ReservationStatus(models.TextChoices):
    PENDING_PAYMENT = "pending_payment"
    ACTIVE = "active"
    CONVERTED = "converted"  # became a deal
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class Reservation(TimeStampedModel):
    """A refundable deposit holds a car for a customer for a while."""

    vehicle_id = models.BigIntegerField(db_index=True)
    branch_id = models.BigIntegerField(db_index=True)
    customer_user_id = models.BigIntegerField(db_index=True)
    deposit = models.DecimalField(max_digits=12, decimal_places=2)
    invoice_id = models.BigIntegerField(null=True, blank=True)  # owned by billing
    status = models.CharField(max_length=16, choices=ReservationStatus.choices,
                              default=ReservationStatus.PENDING_PAYMENT, db_index=True)
    expires_at = models.DateTimeField()
    paid_at = models.DateTimeField(null=True, blank=True)
    closed_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class DealStatus(models.TextChoices):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"  # price under the floor: a manager decides
    AWAITING_SIGNATURE = "awaiting_signature"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class PaymentType(models.TextChoices):
    FULL = "full"
    INSTALLMENTS = "installments"


class Deal(TimeStampedModel):
    """Selling one car to one customer, from the first price to the handover."""

    customer_user_id = models.BigIntegerField(db_index=True)
    vehicle_id = models.BigIntegerField(db_index=True)
    branch_id = models.BigIntegerField(db_index=True)
    agent_user_id = models.BigIntegerField(db_index=True)
    status = models.CharField(max_length=20, choices=DealStatus.choices, default=DealStatus.DRAFT, db_index=True)
    payment_type = models.CharField(max_length=12, choices=PaymentType.choices, default=PaymentType.FULL)
    # price
    list_price = models.DecimalField(max_digits=12, decimal_places=2)
    floor_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    agreed_price = models.DecimalField(max_digits=12, decimal_places=2)
    coupon_code = models.CharField(max_length=32, blank=True)
    loyalty_points = models.PositiveIntegerField(default=0)
    discount_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_lines = models.JSONField(default=list, blank=True)
    reservation = models.OneToOneField(Reservation, on_delete=models.PROTECT, null=True, blank=True,
                                       related_name="deal")
    deposit_credit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    trade_in_credit_id = models.BigIntegerField(null=True, blank=True)  # owned by acquisitions
    trade_in_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    trade_in_car = models.JSONField(default=dict, blank=True)  # vin, body_type, drivetrain, engine_capacity_cc
    final_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    # installments
    down_payment = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    months = models.PositiveSmallIntegerField(null=True, blank=True)
    annual_rate_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    plan_id = models.BigIntegerField(null=True, blank=True)  # owned by billing
    invoice_id = models.BigIntegerField(null=True, blank=True)  # owned by billing: the sale or down-payment invoice
    # approvals, signature, handover
    approved_by_user_id = models.BigIntegerField(null=True, blank=True)
    approval_note = models.CharField(max_length=200, blank=True)
    contract_ar = models.TextField(blank=True)
    contract_en = models.TextField(blank=True)
    contract_sha256 = models.CharField(max_length=64, blank=True)
    signed_at = models.DateTimeField(null=True, blank=True)
    sign_ip = models.CharField(max_length=64, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    delivery_checklist = models.JSONField(default=dict, blank=True)
    commission_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            # one live deal per car
            models.UniqueConstraint(fields=["vehicle_id"], condition=~models.Q(status__in=["cancelled"]),
                                    name="sales_one_live_deal_per_vehicle"),
        ]


class WishlistItem(TimeStampedModel):
    customer_user_id = models.BigIntegerField(db_index=True)
    vehicle_id = models.BigIntegerField()

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["customer_user_id", "vehicle_id"], name="sales_unique_wish")]


class SavedSearch(TimeStampedModel):
    customer_user_id = models.BigIntegerField(db_index=True)
    name = models.CharField(max_length=80)
    filters = models.JSONField(default=dict)
    notify = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
