"""Durable in-process events. Use `publish_durable` for facts other modules must not miss (a payment
was received); use `shared.events.publish` for follow-ups that may be lost."""
from collections.abc import Callable

from ..services import outbox, registry


def publish_durable(*, event: object) -> int:
    """Call inside the transaction that made the change. Returns the outbox message id."""
    return outbox.enqueue(event=event)


def subscribe_durable(*, event_type: type, handler: Callable[[object], None]) -> None:
    """Call from AppConfig.ready(). The handler runs at least once per event; it must be idempotent."""
    registry.subscribe(event_type, handler)
