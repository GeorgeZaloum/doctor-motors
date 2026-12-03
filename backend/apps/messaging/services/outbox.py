"""The transactional outbox: at-least-once delivery of events that must not be lost.

`enqueue` writes the event in the caller's transaction, with one delivery row per subscriber. After the
commit it tries to deliver at once; anything that fails (or a crash before it ran) is picked up by the
`deliver_outbox` job, with back-off, until it succeeds or is marked dead. Handlers must be idempotent.
"""
import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from ..models import DeliveryStatus, OutboxDelivery, OutboxMessage
from . import registry

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 8


def enqueue(*, event: object) -> int:
    name = registry.type_name(type(event))
    message = OutboxMessage.objects.create(event_type=name, payload=registry.to_payload(event))
    now = timezone.now()
    OutboxDelivery.objects.bulk_create([
        OutboxDelivery(message=message, handler=handler, available_at=now)
        for handler in registry.handlers_for(name)
    ])
    transaction.on_commit(lambda: deliver_message(message_id=message.id))
    return message.id


def _backoff(attempts: int) -> timedelta:
    return timedelta(seconds=min(3600, 30 * 2 ** max(0, attempts - 1)))


def _deliver(delivery: OutboxDelivery) -> bool:
    message = delivery.message
    target = registry.handler(message.event_type, delivery.handler)
    delivery.attempts += 1
    try:
        if target is None:
            raise LookupError(f"handler {delivery.handler} is no longer subscribed")
        with transaction.atomic():
            target(registry.from_payload(message.event_type, message.payload))
    except Exception as exc:  # noqa: BLE001 - one failing subscriber must not stop the others
        logger.exception("outbox delivery %s (%s) failed", delivery.id, delivery.handler)
        delivery.last_error = f"{type(exc).__name__}: {exc}"[:500]
        dead = delivery.attempts >= MAX_ATTEMPTS
        delivery.status = DeliveryStatus.DEAD if dead else DeliveryStatus.PENDING
        delivery.available_at = timezone.now() + _backoff(delivery.attempts)
        delivery.save(update_fields=["attempts", "last_error", "status", "available_at", "updated_at"])
        return False
    delivery.status = DeliveryStatus.DONE
    delivery.delivered_at = timezone.now()
    delivery.last_error = ""
    delivery.save(update_fields=["attempts", "status", "delivered_at", "last_error", "updated_at"])
    return True


def _deliver_locked(delivery_id: int) -> bool | None:
    """Deliver one row while holding its lock, so two workers never run the same delivery.
    None when another worker has it or it is no longer pending."""
    with transaction.atomic():
        delivery = (OutboxDelivery.objects.select_for_update(skip_locked=True).select_related("message")
                    .filter(pk=delivery_id, status=DeliveryStatus.PENDING).first())
        return None if delivery is None else _deliver(delivery)


def deliver_message(*, message_id: int) -> None:
    ids = OutboxDelivery.objects.filter(message_id=message_id, status=DeliveryStatus.PENDING).values_list("id", flat=True)
    for delivery_id in list(ids):
        _deliver_locked(delivery_id)


def deliver_due(*, limit: int = 200) -> tuple[int, int]:
    """(delivered, failed) for the deliveries whose time has come."""
    due = (OutboxDelivery.objects.filter(status=DeliveryStatus.PENDING, available_at__lte=timezone.now())
           .order_by("available_at", "id").values_list("id", flat=True)[:limit])
    results = [_deliver_locked(delivery_id) for delivery_id in list(due)]
    return results.count(True), results.count(False)


def dead_count() -> int:
    return OutboxDelivery.objects.filter(status=DeliveryStatus.DEAD).count()
