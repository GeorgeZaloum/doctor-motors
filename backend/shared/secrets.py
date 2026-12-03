"""Encryption at rest for secrets a module keeps in its tables (provider passwords, API tokens).

Fernet (AES-128-CBC + HMAC-SHA256). The key comes from `SETTINGS_ENCRYPTION_KEY` (a Fernet key,
recommended in production) or, when that is empty, is derived from `SECRET_KEY` - so changing
`SECRET_KEY` without setting `SETTINGS_ENCRYPTION_KEY` makes stored secrets unreadable and they must
be entered again. Generic: no module, no business rule.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


class SecretUnreadable(Exception):
    """A stored secret cannot be decrypted (the key changed); it has to be entered again."""


def _fernet() -> Fernet:
    key = getattr(settings, "SETTINGS_ENCRYPTION_KEY", "")
    if not key:
        digest = hashlib.sha256(f"settings-encryption:{settings.SECRET_KEY}".encode()).digest()
        key = base64.urlsafe_b64encode(digest).decode()
    return Fernet(key)


def encrypt(plain: str) -> str:
    """"" stays "" (nothing stored)."""
    return _fernet().encrypt(plain.encode()).decode() if plain else ""


def decrypt(token: str) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken as error:
        raise SecretUnreadable("A stored secret cannot be read with the current key.") from error
