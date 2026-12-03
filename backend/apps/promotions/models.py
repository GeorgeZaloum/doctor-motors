from django.db import models

from shared.models import TimeStampedModel


class AppliesTo(models.TextChoices):
    SALE = "sale"
    RENTAL = "rental"
    BOTH = "both"


class PurchaseUsage(models.TextChoices):
    """What a price is for, as callers of the price engine say it."""

    SALE = "sale"
    RENTAL = "rental"


class DiscountKind(models.TextChoices):
    PERCENT = "percent"
    FIXED = "fixed"


class Campaign(TimeStampedModel):
    """An automatic offer: applies to every purchase or rental its rules match, while it runs."""

    name_ar = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    description_ar = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    # Stackable campaigns add to the best non-stackable one; non-stackable ones compete (best wins).
    stackable = models.BooleanField(default=False)
    created_by_user_id = models.BigIntegerField()

    class Meta:
        ordering = ["-starts_at", "-id"]


class DiscountRule(models.Model):
    """What a campaign gives and to which cars. Every target left empty matches anything."""

    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name="rules")
    applies_to = models.CharField(max_length=6, choices=AppliesTo.choices)
    kind = models.CharField(max_length=7, choices=DiscountKind.choices)
    value = models.DecimalField(max_digits=10, decimal_places=2)
    max_discount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    min_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    make_id = models.BigIntegerField(null=True, blank=True)  # owned by catalog
    model_id = models.BigIntegerField(null=True, blank=True)  # owned by catalog
    body_type = models.CharField(max_length=16, blank=True)
    fuel_type = models.CharField(max_length=16, blank=True)
    condition = models.CharField(max_length=10, blank=True)
    branch_id = models.BigIntegerField(null=True, blank=True)  # owned by branches
    min_year = models.PositiveSmallIntegerField(null=True, blank=True)
    max_year = models.PositiveSmallIntegerField(null=True, blank=True)
    min_rental_days = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["id"]


class Coupon(TimeStampedModel):
    """A code a customer types. Optionally personal (only its owner may use it)."""

    code = models.CharField(max_length=32, unique=True)
    description = models.CharField(max_length=200, blank=True)
    applies_to = models.CharField(max_length=6, choices=AppliesTo.choices)
    kind = models.CharField(max_length=7, choices=DiscountKind.choices)
    value = models.DecimalField(max_digits=10, decimal_places=2)
    max_discount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    min_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    max_redemptions = models.PositiveIntegerField(null=True, blank=True)
    per_customer_limit = models.PositiveSmallIntegerField(default=1)
    stacks_with_campaigns = models.BooleanField(default=False)
    owner_user_id = models.BigIntegerField(null=True, blank=True, db_index=True)  # owned by identity
    is_active = models.BooleanField(default=True)
    created_by_user_id = models.BigIntegerField()

    class Meta:
        ordering = ["-created_at", "-id"]


class CouponRedemption(TimeStampedModel):
    """A coupon used on one deal or booking. Released (kept, marked) if that deal is cancelled."""

    coupon = models.ForeignKey(Coupon, on_delete=models.PROTECT, related_name="redemptions")
    user_id = models.BigIntegerField(db_index=True)
    source_type = models.CharField(max_length=20)
    source_id = models.BigIntegerField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["coupon", "source_type", "source_id"],
                                               name="promotions_unique_redemption")]


class LoyaltyAccount(TimeStampedModel):
    user_id = models.BigIntegerField(unique=True)
    balance = models.IntegerField(default=0)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(balance__gte=0), name="promotions_balance_not_negative")]


class LoyaltyReason(models.TextChoices):
    EARNED = "earned"
    SPENT = "spent"
    REFUNDED = "refunded"  # points given back when the deal they paid for was cancelled
    REVERSED = "reversed"  # points taken back when the purchase that earned them was cancelled
    REFERRAL_BONUS = "referral_bonus"
    WELCOME = "welcome"
    ADJUSTMENT = "adjustment"


class LoyaltyEntry(models.Model):
    account = models.ForeignKey(LoyaltyAccount, on_delete=models.CASCADE, related_name="entries")
    points = models.IntegerField()
    reason = models.CharField(max_length=16, choices=LoyaltyReason.choices)
    source_type = models.CharField(max_length=20, blank=True)
    source_id = models.BigIntegerField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)
    by_user_id = models.BigIntegerField(null=True, blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-at", "-id"]
        constraints = [
            # every automatic movement happens once per deal or booking, however often it is retried
            models.UniqueConstraint(fields=["account", "reason", "source_type", "source_id"],
                                    condition=~models.Q(reason="adjustment"), name="promotions_once_per_source"),
        ]


class Referral(TimeStampedModel):
    """A person's invite code, and who joined with it."""

    referrer_user_id = models.BigIntegerField(unique=True)
    code = models.CharField(max_length=12, unique=True)


class ReferralClaim(TimeStampedModel):
    referral = models.ForeignKey(Referral, on_delete=models.PROTECT, related_name="claims")
    referred_user_id = models.BigIntegerField(unique=True)  # a person can be referred once
    rewarded_at = models.DateTimeField(null=True, blank=True)
    rewarded_source_type = models.CharField(max_length=20, blank=True)
    rewarded_source_id = models.BigIntegerField(null=True, blank=True)
