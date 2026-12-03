from django.db import models

from shared.models import TimeStampedModel

SLOT_COUNT = 6


class SlotKind(models.TextChoices):
    VEHICLE = "vehicle"  # a car from the showroom, optionally with the campaign that discounts it
    CAMPAIGN = "campaign"  # an offer on its own (e.g. a rental season), shown with its own image


class CallToAction(models.TextChoices):
    VIEW_CAR = "view_car"
    BOOK_TEST_DRIVE = "test_drive"
    RENT = "rent"
    OFFERS = "offers"
    SELL_YOUR_CAR = "sell_car"


class ShowcaseSlot(TimeStampedModel):
    """One of the six places on the home page the management fills with an offer and can swap at will."""

    position = models.PositiveSmallIntegerField()  # 1..SLOT_COUNT, 1 is the large featured card
    kind = models.CharField(max_length=8, choices=SlotKind.choices)
    vehicle_id = models.BigIntegerField(null=True, blank=True, db_index=True)  # owned by catalog
    campaign_id = models.BigIntegerField(null=True, blank=True, db_index=True)  # owned by promotions
    headline_ar = models.CharField(max_length=90, blank=True)
    headline_en = models.CharField(max_length=90, blank=True)
    subtitle_ar = models.CharField(max_length=180, blank=True)
    subtitle_en = models.CharField(max_length=180, blank=True)
    badge_ar = models.CharField(max_length=24, blank=True)
    badge_en = models.CharField(max_length=24, blank=True)
    cta = models.CharField(max_length=10, choices=CallToAction.choices, default=CallToAction.VIEW_CAR)
    image = models.ImageField(upload_to="storefront/", blank=True)
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    updated_by_user_id = models.BigIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [
            # checked at commit, so two places can be swapped inside one transaction
            models.UniqueConstraint(fields=["position"], name="storefront_unique_position",
                                    deferrable=models.Deferrable.DEFERRED),
            models.CheckConstraint(condition=models.Q(position__gte=1, position__lte=SLOT_COUNT),
                                   name="storefront_position_in_range"),
            models.CheckConstraint(condition=(models.Q(kind="vehicle", vehicle_id__isnull=False)
                                              | models.Q(kind="campaign", campaign_id__isnull=False)),
                                   name="storefront_slot_has_target"),
        ]
