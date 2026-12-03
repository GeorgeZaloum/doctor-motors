"""Opening hours and holidays: when a branch can receive a customer."""
from datetime import date, datetime, time

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from shared.exceptions import NotFound, RuleViolation

from ..models import Branch, Holiday, OpeningHours


@transaction.atomic
def set_week(*, branch_id: int, days: list[dict]) -> list[OpeningHours]:
    """Replace the whole week. Each day: {weekday 0-6, opens, closes}; a missing weekday is closed."""
    if not Branch.objects.filter(pk=branch_id).exists():
        raise NotFound("Branch not found.")
    weekdays = [day["weekday"] for day in days]
    if len(weekdays) != len(set(weekdays)):
        raise RuleViolation("Each weekday may appear once.")
    if any(day["opens"] >= day["closes"] for day in days):
        raise RuleViolation("A branch must open before it closes.")
    OpeningHours.objects.filter(branch_id=branch_id).delete()
    return OpeningHours.objects.bulk_create([
        OpeningHours(branch_id=branch_id, weekday=d["weekday"], opens=d["opens"], closes=d["closes"]) for d in days
    ])


def holidays(*, branch_id: int | None = None, since: date | None = None) -> QuerySet[Holiday]:
    rows = Holiday.objects.all()
    if branch_id is not None:
        rows = rows.filter(Q(branch_id=branch_id) | Q(branch__isnull=True))
    return rows.filter(date__gte=since or timezone.localdate())


@transaction.atomic
def add_holiday(*, date: date, name_ar: str, name_en: str, branch_id: int | None = None) -> Holiday:
    if branch_id is not None and not Branch.objects.filter(pk=branch_id).exists():
        raise NotFound("Branch not found.")
    return Holiday.objects.create(branch_id=branch_id, date=date, name_ar=name_ar, name_en=name_en)


def remove_holiday(*, holiday_id: int) -> None:
    deleted, _ = Holiday.objects.filter(pk=holiday_id).delete()
    if not deleted:
        raise NotFound("Holiday not found.")


def window(*, branch_id: int, day: date) -> tuple[time, time] | None:
    """Opening and closing time on `day`, or None when the branch is closed that day."""
    if Holiday.objects.filter(Q(branch_id=branch_id) | Q(branch__isnull=True), date=day).exists():
        return None
    hours = OpeningHours.objects.filter(branch_id=branch_id, weekday=day.weekday()).first()
    return (hours.opens, hours.closes) if hours else None


def is_open_at(*, branch_id: int, at: datetime) -> bool:
    local = timezone.localtime(at) if timezone.is_aware(at) else at
    opening = window(branch_id=branch_id, day=local.date())
    return opening is not None and opening[0] <= local.time() < opening[1]
