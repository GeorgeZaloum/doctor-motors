"""The branch network: opening, editing and closing branches."""
from collections.abc import Iterable

from django.db import transaction
from django.db.models import QuerySet

from shared.exceptions import Conflict, NotFound, RuleViolation

from ..models import Branch

EDITABLE = ("name_ar", "name_en", "city_ar", "city_en", "address_ar", "address_en", "phone", "email",
            "latitude", "longitude", "offers_sales", "offers_rentals", "is_active")
SERVICES = {"sales": "offers_sales", "rentals": "offers_rentals"}


def listing(*, include_inactive: bool = False, city: str | None = None, service: str | None = None) -> QuerySet[Branch]:
    rows = Branch.objects.prefetch_related("hours")
    if not include_inactive:
        rows = rows.filter(is_active=True)
    if city:
        rows = rows.filter(city_en__iexact=city) | rows.filter(city_ar=city)
    if service in SERVICES:
        rows = rows.filter(**{SERVICES[service]: True})
    return rows


def get(*, branch_id: int, include_inactive: bool = True) -> Branch:
    branch = Branch.objects.prefetch_related("hours").filter(pk=branch_id).first()
    if branch is None or (not include_inactive and not branch.is_active):
        raise NotFound("Branch not found.")
    return branch


def get_many(*, branch_ids: Iterable[int]) -> list[Branch]:
    return list(Branch.objects.filter(pk__in=set(branch_ids)))


@transaction.atomic
def create(*, code: str, **fields) -> Branch:
    if Branch.objects.filter(code=code).exists():
        raise Conflict("A branch with this code already exists.")
    return Branch.objects.create(code=code, **{k: v for k, v in fields.items() if k in EDITABLE})


@transaction.atomic
def update(*, branch_id: int, **fields) -> Branch:
    branch = Branch.objects.select_for_update().filter(pk=branch_id).first()
    if branch is None:
        raise NotFound("Branch not found.")
    changed = [name for name in fields if name in EDITABLE]
    for name in changed:
        setattr(branch, name, fields[name])
    if changed:
        branch.save(update_fields=[*changed, "updated_at"])
    return branch


def ensure_offers(*, branch_id: int, service: str) -> Branch:
    branch = get(branch_id=branch_id)
    if not branch.is_active:
        raise RuleViolation("This branch is closed.")
    if not getattr(branch, SERVICES[service]):
        raise RuleViolation(f"This branch does not offer {service}.")
    return branch


def ids_by_codes(*, codes) -> dict[str, int]:
    wanted = {str(code).strip().lower() for code in codes if str(code).strip()}
    return {code.lower(): pk for code, pk in Branch.objects.filter(code__in=wanted).values_list("code", "id")}
