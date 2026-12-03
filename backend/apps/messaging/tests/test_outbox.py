from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pytest
from django.db import transaction
from django.utils import timezone

from apps.messaging.models import DeliveryStatus, OutboxDelivery
from apps.messaging.public import publish_durable, subscribe_durable
from apps.messaging.services import outbox, registry

pytestmark = pytest.mark.django_db


@dataclass(frozen=True)
class SomethingPaid:
    invoice_id: int
    amount: Decimal
    paid_on: date
    note: str | None = None


received: list = []
attempts: list = []


def remember(event):
    received.append(event)


def flaky(event):
    attempts.append(event)
    if len(attempts) < 3:
        raise RuntimeError("temporary failure")


@pytest.fixture(autouse=True)
def clean_registry():
    """Only this file's subscribers, and the real ones back afterwards."""
    handlers = {name: dict(found) for name, found in registry._handlers.items()}
    types = dict(registry._event_types)
    registry.clear()
    received.clear()
    attempts.clear()
    yield
    registry.clear()
    registry._handlers.update(handlers)
    registry._event_types.update(types)


def test_event_reaches_subscriber_with_its_types(run_on_commit):
    subscribe_durable(event_type=SomethingPaid, handler=remember)
    with run_on_commit():
        publish_durable(event=SomethingPaid(invoice_id=7, amount=Decimal("1250.50"), paid_on=date(2026, 11, 24)))
    assert received == [SomethingPaid(invoice_id=7, amount=Decimal("1250.50"), paid_on=date(2026, 11, 24))]
    assert OutboxDelivery.objects.get().status == DeliveryStatus.DONE


def test_nothing_is_written_when_the_publisher_rolls_back(run_on_commit):
    subscribe_durable(event_type=SomethingPaid, handler=remember)
    with run_on_commit():
        with pytest.raises(RuntimeError), transaction.atomic():
            publish_durable(event=SomethingPaid(invoice_id=1, amount=Decimal("1"), paid_on=date.today()))
            raise RuntimeError("the payment failed")
    assert received == [] and not OutboxDelivery.objects.exists()


def test_failed_delivery_is_retried_until_it_succeeds(run_on_commit):
    subscribe_durable(event_type=SomethingPaid, handler=flaky)
    with run_on_commit():
        publish_durable(event=SomethingPaid(invoice_id=2, amount=Decimal("5"), paid_on=date.today()))
    delivery = OutboxDelivery.objects.get()
    assert delivery.status == DeliveryStatus.PENDING and delivery.attempts == 1
    for _ in range(2):
        OutboxDelivery.objects.update(available_at=timezone.now())
        outbox.deliver_due()
    delivery.refresh_from_db()
    assert delivery.status == DeliveryStatus.DONE and len(attempts) == 3


def test_gives_up_after_max_attempts(run_on_commit):
    def always_fails(event):
        raise ValueError("broken")

    subscribe_durable(event_type=SomethingPaid, handler=always_fails)
    with run_on_commit():
        publish_durable(event=SomethingPaid(invoice_id=3, amount=Decimal("5"), paid_on=date.today()))
    for _ in range(outbox.MAX_ATTEMPTS):
        OutboxDelivery.objects.update(available_at=timezone.now())
        outbox.deliver_due()
    assert OutboxDelivery.objects.get().status == DeliveryStatus.DEAD
    assert outbox.dead_count() == 1
