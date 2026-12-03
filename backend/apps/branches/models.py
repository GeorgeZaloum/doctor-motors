from django.db import models

from shared.models import BilingualNameModel, TimeStampedModel


class Branch(BilingualNameModel, TimeStampedModel):
    """One of the company's identical branches."""

    code = models.SlugField(max_length=40, unique=True)
    city_ar = models.CharField(max_length=80)
    city_en = models.CharField(max_length=80)
    address_ar = models.CharField(max_length=250)
    address_en = models.CharField(max_length=250)
    phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    offers_sales = models.BooleanField(default=True)
    offers_rentals = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name_en", "id"]


class OpeningHours(models.Model):
    """When a branch is open on a weekday (0 = Monday). A weekday without a row is a closed day."""

    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name="hours")
    weekday = models.PositiveSmallIntegerField()
    opens = models.TimeField()
    closes = models.TimeField()

    class Meta:
        ordering = ["weekday"]
        constraints = [
            models.UniqueConstraint(fields=["branch", "weekday"], name="branches_unique_weekday"),
            models.CheckConstraint(condition=models.Q(weekday__lte=6), name="branches_weekday_range"),
            models.CheckConstraint(condition=models.Q(opens__lt=models.F("closes")), name="branches_opens_before_closes"),
        ]


class Holiday(TimeStampedModel):
    """A day a branch (or, with no branch, every branch) is closed."""

    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, null=True, blank=True, related_name="holidays")
    date = models.DateField(db_index=True)
    name_ar = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)

    class Meta:
        ordering = ["date"]
