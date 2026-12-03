from django.db import models

from shared.models import TimeStampedModel


class Notification(TimeStampedModel):
    """A message in a person's in-app inbox, in both languages."""

    user_id = models.BigIntegerField(db_index=True)  # owned by identity
    kind = models.CharField(max_length=40)
    title_ar = models.CharField(max_length=200)
    title_en = models.CharField(max_length=200)
    body_ar = models.TextField()
    body_en = models.TextField()
    link = models.CharField(max_length=300, blank=True)  # a path in the web app
    read_at = models.DateTimeField(null=True, blank=True)
    # The same fact twice (a retried event) gives one notification.
    dedup_key = models.CharField(max_length=120, unique=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user_id", "read_at"], name="notifications_unread_idx")]


class Preference(TimeStampedModel):
    user_id = models.BigIntegerField(unique=True)
    email = models.BooleanField(default=True)
    whatsapp = models.BooleanField(default=True)


class Channel(models.TextChoices):
    EMAIL = "email"
    WHATSAPP = "whatsapp"


class MessageStatus(models.TextChoices):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class OutboundMessage(TimeStampedModel):
    """One email or WhatsApp message waiting to go out (retried with back-off)."""

    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="messages")
    channel = models.CharField(max_length=10, choices=Channel.choices)
    to = models.CharField(max_length=254)
    subject = models.CharField(max_length=200)
    body = models.TextField()
    status = models.CharField(max_length=8, choices=MessageStatus.choices, default=MessageStatus.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    available_at = models.DateTimeField(db_index=True)
    last_error = models.CharField(max_length=300, blank=True)
    provider_ref = models.CharField(max_length=120, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["status", "available_at"], name="notifications_due_idx")]
