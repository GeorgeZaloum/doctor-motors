"""Turning a fact into a notification: one inbox item (both languages), plus an email and a WhatsApp message
in the person's language when they allow them. Sending happens later, in `send_due`, with back-off."""
import logging
import re
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.identity.public import get_users_by_ids
from shared.exceptions import NotFound

from ..models import Channel, MessageStatus, Notification, OutboundMessage, Preference
from .senders import SENDERS, DeliveryError, Outgoing
from .templates import TEMPLATES

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 6
PHONE = re.compile(r"^\+[1-9][0-9]{7,14}$")


def _fill(text: str, values: dict) -> str:
    return text.format(currency=settings.CURRENCY, **values)


@transaction.atomic
def notify(*, user_ids: list[int], kind: str, values: dict, dedup: str) -> int:
    """Returns how many people got a new notification (repeats of the same fact are ignored).
    A fixed number of queries whatever the audience: one read of who already has it, one insert of the
    notifications, one insert of the messages."""
    template = TEMPLATES[kind]
    people = {uid: p for uid, p in get_users_by_ids(user_ids=user_ids).items() if p.is_active}
    prefs = {p.user_id: p for p in Preference.objects.filter(user_id__in=user_ids)}
    texts = {name: _fill(template[name], values) for name in ("title_ar", "title_en", "body_ar", "body_en")}
    link = _fill(template["link"], values)
    keys = {user_id: f"{kind}:{dedup}:{user_id}"[:120] for user_id in people}
    notes = _insert_new(kind=kind, link=link, texts=texts, keys=keys)
    now = timezone.now()
    messages = []
    for note in notes:
        person, pref = people[note.user_id], prefs.get(note.user_id)
        lang = "en" if person.preferred_language == "en" else "ar"
        subject, body = texts[f"title_{lang}"], texts[f"body_{lang}"]
        if (pref is None or pref.email) and person.email:
            messages.append(OutboundMessage(notification=note, channel=Channel.EMAIL, to=person.email,
                                            subject=f"{subject} | Doctor Motors", body=body, available_at=now))
        if (pref is None or pref.whatsapp) and PHONE.match(person.phone or ""):
            messages.append(OutboundMessage(notification=note, channel=Channel.WHATSAPP, to=person.phone,
                                            subject=subject, body=f"{subject}\n{body}", available_at=now))
    OutboundMessage.objects.bulk_create(messages)
    return len(notes)


def _insert_new(*, kind: str, link: str, texts: dict, keys: dict[int, str]) -> list[Notification]:
    """Insert the notifications nobody has yet and return them (with ids). If another worker inserts one of the
    same facts at the same moment, the unique dedup key rejects the batch; read again and insert the rest."""
    for _attempt in range(3):
        taken = set(Notification.objects.filter(dedup_key__in=keys.values()).values_list("dedup_key", flat=True))
        fresh = [Notification(user_id=user_id, kind=kind, link=link, dedup_key=key, **texts)
                 for user_id, key in keys.items() if key not in taken]
        try:
            with transaction.atomic():
                return Notification.objects.bulk_create(fresh)
        except IntegrityError:
            continue
    logger.warning("notification %s: dedup keys kept colliding; skipped", kind)
    return []


def _send(message: OutboundMessage) -> bool:
    message.attempts += 1
    try:
        message.provider_ref = SENDERS[message.channel].send(Outgoing(message.to, message.subject, message.body))
    except DeliveryError as error:
        message.last_error = str(error)[:300]
        give_up = error.permanent or message.attempts >= MAX_ATTEMPTS
        message.status = MessageStatus.FAILED if give_up else MessageStatus.PENDING
        message.available_at = timezone.now() + timedelta(minutes=2 ** message.attempts)
        message.save(update_fields=["attempts", "last_error", "status", "available_at", "updated_at"])
        return False
    message.status, message.sent_at = MessageStatus.SENT, timezone.now()
    message.save(update_fields=["attempts", "provider_ref", "status", "sent_at", "updated_at"])
    return True


def send_due(*, limit: int = 200) -> tuple[int, int]:
    due = (OutboundMessage.objects.filter(status=MessageStatus.PENDING, available_at__lte=timezone.now())
           .order_by("available_at", "id").values_list("id", flat=True)[:limit])
    sent = failed = 0
    for message_id in list(due):
        with transaction.atomic():
            message = (OutboundMessage.objects.select_for_update(skip_locked=True)
                       .filter(pk=message_id, status=MessageStatus.PENDING).first())
            if message is None:
                continue
            if _send(message):
                sent += 1
            else:
                failed += 1
    return sent, failed


def inbox(*, user_id: int, unread_only: bool = False) -> QuerySet[Notification]:
    rows = Notification.objects.filter(user_id=user_id)
    return rows.filter(read_at__isnull=True) if unread_only else rows


def unread_count(*, user_id: int) -> int:
    return inbox(user_id=user_id, unread_only=True).count()


def mark_read(*, user_id: int, notification_id: int) -> Notification:
    note = Notification.objects.filter(pk=notification_id, user_id=user_id).first()
    if note is None:
        raise NotFound("Notification not found.")
    if note.read_at is None:
        note.read_at = timezone.now()
        note.save(update_fields=["read_at", "updated_at"])
    return note


def mark_all_read(*, user_id: int) -> int:
    return inbox(user_id=user_id, unread_only=True).update(read_at=timezone.now())


def preference(*, user_id: int) -> Preference:
    return Preference.objects.get_or_create(user_id=user_id)[0]


def set_preference(*, user_id: int, email: bool | None = None, whatsapp: bool | None = None) -> Preference:
    pref = preference(user_id=user_id)
    for name, value in (("email", email), ("whatsapp", whatsapp)):
        if value is not None:
            setattr(pref, name, value)
    pref.save()
    return pref
