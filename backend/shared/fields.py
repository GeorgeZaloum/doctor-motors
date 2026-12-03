"""Model fields that keep personal identifiers encrypted at rest. Generic: no module, no business rule.

`EncryptedTextField` stores a Fernet token (see `shared.secrets`) and reads back as plain text, so services
and serializers work with the real value while a database dump or backup shows only ciphertext. Each write
gets a fresh token, so the column cannot be searched or filtered by value - use it only for fields that are
shown and edited, never looked up.
"""
from django.db import models

from .secrets import decrypt, encrypt


class EncryptedTextField(models.TextField):
    def from_db_value(self, value, expression, connection):
        return decrypt(value) if value else value

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return encrypt(value) if value else value
