"""Test drives: a slot in the branch's opening hours, never two at once for the same car, and confirmed only
once a staff member has checked the customer's driving license."""
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.branches.public import is_branch_open_at
from apps.identity.public import has_verified_license
from shared.context import RequestContext
from shared.events import publish
from shared.exceptions import Conflict, NotFound, RuleViolation

from ..models import TestDrive, TestDriveStatus as S
from ..public.events import TestDriveConfirmed
from . import access, stock

MAX_UPCOMING_PER_CUSTOMER = 2
LIVE = (S.REQUESTED, S.CONFIRMED)


@transaction.atomic
def request(*, customer_user_id: int, vehicle_id: int, starts_at: datetime) -> TestDrive:
    vehicle = stock.car_on_sale(vehicle_id)
    ends_at = starts_at + timedelta(minutes=settings.TEST_DRIVE_MINUTES)
    if starts_at <= timezone.now() + timedelta(hours=1):
        raise RuleViolation("Book at least an hour ahead.")
    if not (is_branch_open_at(branch_id=vehicle.branch_id, at=starts_at)
            and is_branch_open_at(branch_id=vehicle.branch_id, at=ends_at - timedelta(minutes=1))):
        raise RuleViolation("The branch is closed at that time.")
    upcoming = TestDrive.objects.filter(customer_user_id=customer_user_id, status__in=LIVE, ends_at__gt=timezone.now())
    if upcoming.count() >= MAX_UPCOMING_PER_CUSTOMER:
        raise RuleViolation("You already have test drives booked.")
    clash = TestDrive.objects.select_for_update().filter(vehicle_id=vehicle_id, status__in=LIVE,
                                                         starts_at__lt=ends_at, ends_at__gt=starts_at)
    if clash.exists():
        raise Conflict("This car is already booked at that time.")
    return TestDrive.objects.create(vehicle_id=vehicle_id, branch_id=vehicle.branch_id,
                                    customer_user_id=customer_user_id, starts_at=starts_at, ends_at=ends_at)


def mine(*, customer_user_id: int) -> QuerySet[TestDrive]:
    return TestDrive.objects.filter(customer_user_id=customer_user_id).order_by("-starts_at", "-id")


@transaction.atomic
def cancel_own(*, customer_user_id: int, drive_id: int) -> TestDrive:
    drive = TestDrive.objects.select_for_update().filter(pk=drive_id, customer_user_id=customer_user_id).first()
    if drive is None:
        raise NotFound("Test drive not found.")
    if drive.status not in LIVE:
        raise RuleViolation("This test drive is over.")
    drive.status = S.CANCELLED
    drive.save(update_fields=["status", "updated_at"])
    return drive


def listing(*, actor: RequestContext, status: str | None = None) -> QuerySet[TestDrive]:
    rows = access.scope(actor, TestDrive.objects.all())
    return rows.filter(status=status) if status else rows


MOVES = {S.REQUESTED: {S.CONFIRMED, S.CANCELLED}, S.CONFIRMED: {S.COMPLETED, S.NO_SHOW, S.CANCELLED}}


@transaction.atomic
def move(*, actor: RequestContext, drive_id: int, to_status: str, feedback: str = "") -> TestDrive:
    drive = access.scope(actor, TestDrive.objects.select_for_update()).filter(pk=drive_id).first()
    if drive is None:
        raise NotFound("Test drive not found.")
    if to_status not in MOVES.get(drive.status, set()):
        raise RuleViolation(f"A {drive.status} test drive cannot become {to_status}.")
    if to_status == S.CONFIRMED and not has_verified_license(user_id=drive.customer_user_id):
        raise RuleViolation("Check the customer's driving license first.")
    drive.status, drive.agent_user_id = to_status, actor.user_id
    drive.feedback = feedback[:500] or drive.feedback
    drive.save(update_fields=["status", "agent_user_id", "feedback", "updated_at"])
    if to_status == S.CONFIRMED:
        publish(TestDriveConfirmed(drive_id=drive.id, customer_user_id=drive.customer_user_id,
                                   vehicle_id=drive.vehicle_id, starts_at=drive.starts_at))
    return drive
