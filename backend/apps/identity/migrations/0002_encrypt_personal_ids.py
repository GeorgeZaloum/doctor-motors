# National id and driving-licence number: encrypted at rest (shared.fields.EncryptedTextField).
# Three steps so the rows already stored are encrypted too: widen the columns to text, encrypt what is there,
# then switch to the encrypted field (no schema change - both are text). Reversible: decrypts back.

import shared.fields
from django.db import migrations, models

FIELDS = ("national_id", "driving_license_number")


def _convert(apps, convert) -> None:
    Profile = apps.get_model("identity", "CustomerProfile")
    for row in Profile.objects.only("id", *FIELDS).iterator(chunk_size=500):
        values = {name: convert(getattr(row, name)) for name in FIELDS if getattr(row, name)}
        if values:
            Profile.objects.filter(pk=row.pk).update(**values)


def encrypt_rows(apps, schema_editor) -> None:
    from shared.secrets import encrypt

    _convert(apps, encrypt)


def decrypt_rows(apps, schema_editor) -> None:
    from shared.secrets import decrypt

    _convert(apps, decrypt)


class Migration(migrations.Migration):

    dependencies = [
        ('identity', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(model_name='customerprofile', name='national_id', field=models.TextField(blank=True)),
        migrations.AlterField(model_name='customerprofile', name='driving_license_number',
                              field=models.TextField(blank=True)),
        migrations.RunPython(encrypt_rows, decrypt_rows),
        migrations.AlterField(
            model_name='customerprofile',
            name='driving_license_number',
            field=shared.fields.EncryptedTextField(blank=True),
        ),
        migrations.AlterField(
            model_name='customerprofile',
            name='national_id',
            field=shared.fields.EncryptedTextField(blank=True),
        ),
    ]
