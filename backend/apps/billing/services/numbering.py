"""Yearly, gap-free document numbers (INV-2026-000001, RCP-2026-000001)."""
from django.db import transaction
from django.utils import timezone

from ..models import NumberSequence


@transaction.atomic
def next_number(prefix: str) -> str:
    year = timezone.localdate().year
    NumberSequence.objects.get_or_create(name=prefix, year=year)
    sequence = NumberSequence.objects.select_for_update().get(name=prefix, year=year)
    sequence.last += 1
    sequence.save(update_fields=["last"])
    return f"{prefix}-{year}-{sequence.last:06d}"
