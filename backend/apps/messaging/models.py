from django.db import models

from shared.models import TimeStampedModel


class OutboxMessage(TimeStampedModel):
    """An event that must reach its subscribers even if the process dies right after the commit.
    Written in the publisher's transaction; delivered afterwards, once per subscriber."""

    event_type = models.CharField(max_length=200, db_index=True)
    payload = models.JSONField()

    class Meta:
        ordering = ["id"]


class DeliveryStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    DONE = "done", "Done"
    DEAD = "dead", "Dead"  # gave up after MAX_ATTEMPTS; visible to the system admin


class OutboxDelivery(TimeStampedModel):
    """One subscriber's copy of a message. Retried with back-off until it succeeds."""

    message = models.ForeignKey(OutboxMessage, on_delete=models.CASCADE, related_name="deliveries")
    handler = models.CharField(max_length=255)
    status = models.CharField(max_length=8, choices=DeliveryStatus.choices, default=DeliveryStatus.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    available_at = models.DateTimeField(db_index=True)
    last_error = models.CharField(max_length=500, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["message", "handler"], name="messaging_unique_delivery"),
        ]
        indexes = [models.Index(fields=["status", "available_at"], name="messaging_due_idx")]
