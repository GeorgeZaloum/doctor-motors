"""Sell requests: the owner describes the car, gets an instant estimate, and brings it in for appraisal."""
from datetime import datetime
from decimal import Decimal

from django.db import transaction
from django.db.models import QuerySet

from apps.branches.public import ensure_branch_offers, is_branch_open_at
from apps.catalog.public import ensure_make_and_model, is_known_option
from shared.context import RequestContext
from shared.exceptions import AccessDenied, NotFound, RuleViolation
from shared.roles import Role
from shared.uploads import clean_image

from ..models import Appraisal, RequestStatus as S, SellRequest, SellRequestPhoto
from . import valuation

MAX_PHOTOS = 10
MAX_OPEN_PER_CUSTOMER = 5
OPEN = (S.SUBMITTED, S.APPOINTMENT, S.APPRAISED, S.OFFERED)
STAFF = {Role.SYSTEM_ADMIN, Role.SALES_MANAGER, Role.SALES_AGENT}


def _check_vocabulary(fields: dict) -> None:
    for kind, name in (("fuel_types", "fuel_type"), ("transmissions", "transmission"),
                       ("accident_history", "accident_history"), ("regional_specs", "regional_spec")):
        if fields.get(name) and not is_known_option(kind=kind, value=fields[name]):
            raise RuleViolation(f"Unknown {name}.", details={"field": name})


@transaction.atomic
def submit(*, customer_user_id: int, branch_id: int, purpose: str, make_id: int, model_id: int, **fields) -> SellRequest:
    ensure_make_and_model(make_id=make_id, model_id=model_id)
    ensure_branch_offers(branch_id=branch_id, service="sales")
    _check_vocabulary(fields)
    if SellRequest.objects.filter(customer_user_id=customer_user_id, status__in=OPEN).count() >= MAX_OPEN_PER_CUSTOMER:
        raise RuleViolation("You already have several requests open. Finish or cancel one first.")
    guess = valuation.estimate(model_id=model_id, year=fields["year"], mileage_km=fields["mileage_km"],
                               self_condition=fields["self_condition"],
                               accident_history=fields.get("accident_history", "none"))
    return SellRequest.objects.create(customer_user_id=customer_user_id, branch_id=branch_id, purpose=purpose,
                                      make_id=make_id, model_id=model_id, estimate_low=guess.low,
                                      estimate_high=guess.high, estimate_basis=guess.basis, **fields)


def own(*, customer_user_id: int, request_id: int, for_update: bool = False) -> SellRequest:
    rows = SellRequest.objects.select_for_update() if for_update else SellRequest.objects.prefetch_related("photos", "offers")
    found = rows.filter(pk=request_id, customer_user_id=customer_user_id).first()
    if found is None:
        raise NotFound("Request not found.")
    return found


def mine(*, customer_user_id: int) -> QuerySet[SellRequest]:
    return SellRequest.objects.filter(customer_user_id=customer_user_id).prefetch_related("photos", "offers")


@transaction.atomic
def add_photo(*, customer_user_id: int, request_id: int, upload) -> SellRequestPhoto:
    found = own(customer_user_id=customer_user_id, request_id=request_id, for_update=True)
    if found.status not in OPEN:
        raise RuleViolation("This request is closed.")
    if found.photos.count() >= MAX_PHOTOS:
        raise RuleViolation(f"At most {MAX_PHOTOS} photos.")
    return SellRequestPhoto.objects.create(request=found, image=clean_image(upload))


@transaction.atomic
def cancel(*, customer_user_id: int, request_id: int) -> SellRequest:
    found = own(customer_user_id=customer_user_id, request_id=request_id, for_update=True)
    if found.status not in OPEN:
        raise RuleViolation("This request can no longer be cancelled.")
    found.offers.filter(status="open").update(status="withdrawn")
    found.status = S.CANCELLED
    found.save(update_fields=["status", "updated_at"])
    return found


def _ensure_staff(actor: RequestContext) -> None:
    if actor.role not in STAFF:
        raise AccessDenied("Only the sales team handles cars offered to us.")


def staff_get(*, actor: RequestContext, request_id: int, for_update: bool = False) -> SellRequest:
    _ensure_staff(actor)
    rows = SellRequest.objects.select_for_update() if for_update else SellRequest.objects.prefetch_related("photos", "offers")
    found = rows.filter(pk=request_id).first()
    if found is None or (actor.branch_id is not None and found.branch_id != actor.branch_id):
        raise NotFound("Request not found.")
    return found


def staff_list(*, actor: RequestContext, status: str | None = None, purpose: str | None = None) -> QuerySet[SellRequest]:
    _ensure_staff(actor)
    rows = SellRequest.objects.prefetch_related("photos", "offers")
    if actor.branch_id is not None:
        rows = rows.filter(branch_id=actor.branch_id)
    if status:
        rows = rows.filter(status=status)
    if purpose:
        rows = rows.filter(purpose=purpose)
    return rows


@transaction.atomic
def schedule(*, actor: RequestContext, request_id: int, at: datetime) -> SellRequest:
    found = staff_get(actor=actor, request_id=request_id, for_update=True)
    if found.status not in (S.SUBMITTED, S.APPOINTMENT):
        raise RuleViolation("An appointment is made before the appraisal.")
    if not is_branch_open_at(branch_id=found.branch_id, at=at):
        raise RuleViolation("The branch is closed at that time.")
    found.status, found.appointment_at, found.assigned_user_id = S.APPOINTMENT, at, actor.user_id
    found.save(update_fields=["status", "appointment_at", "assigned_user_id", "updated_at"])
    return found


@transaction.atomic
def appraise(*, actor: RequestContext, request_id: int, mileage_km: int, appraised_value: Decimal,
             findings: str = "") -> Appraisal:
    found = staff_get(actor=actor, request_id=request_id, for_update=True)
    if found.status not in (S.SUBMITTED, S.APPOINTMENT, S.APPRAISED):
        raise RuleViolation("This request is past the appraisal.")
    if appraised_value <= 0:
        raise RuleViolation("The appraised value must be above zero.")
    appraisal, _ = Appraisal.objects.update_or_create(request=found, defaults={
        "appraiser_user_id": actor.user_id, "mileage_km": mileage_km, "findings": findings,
        "appraised_value": appraised_value})
    found.status, found.mileage_km = S.APPRAISED, mileage_km
    found.save(update_fields=["status", "mileage_km", "updated_at"])
    return appraisal
