from dataclasses import dataclass


@dataclass(frozen=True)
class BranchDTO:
    id: int
    code: str
    name_ar: str
    name_en: str
    city_ar: str
    city_en: str
    is_active: bool
    offers_sales: bool
    offers_rentals: bool
