from collections.abc import Iterable
from datetime import datetime
from typing import Literal

from ..services import branches, hours
from .dtos import BranchDTO


def _dto(branch) -> BranchDTO:
    return BranchDTO(
        id=branch.id, code=branch.code, name_ar=branch.name_ar, name_en=branch.name_en, city_ar=branch.city_ar,
        city_en=branch.city_en, is_active=branch.is_active, offers_sales=branch.offers_sales,
        offers_rentals=branch.offers_rentals,
    )


def get_branch(*, branch_id: int) -> BranchDTO:
    """Raises NotFound for an unknown id (inactive branches are returned, with is_active False)."""
    return _dto(branches.get(branch_id=branch_id))


def get_branch_ids_by_codes(*, codes: Iterable[str]) -> dict[str, int]:
    """Branch code (case-insensitive) -> id, for the codes that exist. One query for any number of codes."""
    return branches.ids_by_codes(codes=codes)


def ensure_branch_offers(*, branch_id: int, service: Literal["sales", "rentals"]) -> BranchDTO:
    """Raises NotFound, or RuleViolation when the branch is closed or does not offer the service."""
    return _dto(branches.ensure_offers(branch_id=branch_id, service=service))


def is_branch_open_at(*, branch_id: int, at: datetime) -> bool:
    """Whether the branch receives customers at that moment (opening hours and holidays)."""
    return hours.is_open_at(branch_id=branch_id, at=at)
