"""In-process publish/subscribe.

Handlers run after the current transaction commits (immediately when there is none). Each
handler is isolated: a failure is logged and neither stops the others nor reaches the
publisher. Use events only for follow-ups that may be lost (notifications, projections);
anything that must stay consistent is a direct call inside the transaction.
"""
import logging
from collections import defaultdict
from collections.abc import Callable

from django.db import transaction

logger = logging.getLogger(__name__)
_subscribers: dict[type, list[Callable]] = defaultdict(list)


def subscribe(event_type: type, handler: Callable) -> None:
    """Idempotent - AppConfig.ready() can run more than once."""
    if handler not in _subscribers[event_type]:
        _subscribers[event_type].append(handler)


def publish(event: object) -> None:
    for handler in list(_subscribers[type(event)]):
        transaction.on_commit(lambda h=handler: _run(h, event))


def _run(handler: Callable, event: object) -> None:
    try:
        handler(event)
    except Exception:
        logger.exception("event handler %s failed for %r", handler.__qualname__, event)


def clear_subscribers() -> None:
    """For tests only."""
    _subscribers.clear()
