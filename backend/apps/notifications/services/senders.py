"""The sending port and its adapters. Email goes through Django's configured backend; WhatsApp through Twilio
when its account is set, otherwise the text is only written to the log (development)."""
import logging
import uuid
from dataclasses import dataclass
from typing import Protocol

import requests
from django.conf import settings
from django.core.mail import EmailMessage

logger = logging.getLogger(__name__)
TWILIO_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
TIMEOUT_SECONDS = 15


class DeliveryError(Exception):
    def __init__(self, message: str, *, permanent: bool = False) -> None:
        super().__init__(message)
        self.permanent = permanent


@dataclass(frozen=True)
class Outgoing:
    to: str
    subject: str
    body: str


class Sender(Protocol):
    def send(self, message: Outgoing) -> str:
        """Deliver, or raise DeliveryError. Returns the provider's reference."""


class EmailSender:
    def send(self, message: Outgoing) -> str:
        try:
            EmailMessage(message.subject, message.body, settings.DEFAULT_FROM_EMAIL, [message.to]).send()
        except Exception as error:  # noqa: BLE001 - details go to the log only
            logger.warning("email to %s failed: %s", message.to, type(error).__name__)
            raise DeliveryError("The mail server did not accept the message.") from error
        return f"email_{uuid.uuid4().hex}"


class WhatsAppSender:
    def send(self, message: Outgoing) -> str:
        if not settings.TWILIO_ACCOUNT_SID:
            logger.info("WhatsApp (not sent, no Twilio account) to %s: %s", message.to, message.body)
            return f"log_{uuid.uuid4().hex}"
        try:
            response = requests.post(
                TWILIO_URL.format(sid=settings.TWILIO_ACCOUNT_SID), timeout=TIMEOUT_SECONDS,
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                data={"From": settings.TWILIO_WHATSAPP_FROM, "To": f"whatsapp:{message.to}", "Body": message.body})
        except requests.RequestException as error:
            raise DeliveryError("Twilio did not answer.") from error
        if response.status_code in (400, 401, 403, 404):
            raise DeliveryError(f"Twilio refused the message ({response.status_code}).", permanent=True)
        if response.status_code >= 300:
            raise DeliveryError(f"Twilio answered {response.status_code}.")
        return response.json().get("sid", "")


SENDERS: dict[str, Sender] = {"email": EmailSender(), "whatsapp": WhatsAppSender()}
